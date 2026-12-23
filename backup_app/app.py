"""
Apex Backup Manager
-------------------------
Flask web application for creating, scheduling and running backup jobs:
  * File / folder / network-share (UNC) backups
  * Table-level backups from SQL Server, MySQL and PostgreSQL

Run:  python app.py      ->  http://localhost:8002
"""
import csv
import datetime as dt
import decimal
import json
import os
import re
import glob
import hashlib
import io
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
import shutil
import socket
import sqlite3
import string
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import zipfile

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger
from cryptography.fernet import Fernet, InvalidToken
from flask import Flask, g, jsonify, redirect, request, send_file, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

FROZEN = getattr(sys, "frozen", False)  # running as the packaged .exe
# read-only resources (static files) live next to app.py, or inside the PyInstaller bundle
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
# writable data: the user's AppData when installed, ./data when run from source
DATA_DIR = os.environ.get("APEX_DATA_DIR") or (
    os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Apex Backup Manager", "data")
    if FROZEN else os.path.join(BASE_DIR, "data"))
DB_PATH = os.path.join(DATA_DIR, "backup_manager.db")
KEY_PATH = os.path.join(DATA_DIR, "secret.key")
PORT = int(os.environ.get("BACKUP_APP_PORT", 8002))
HOST = os.environ.get("BACKUP_APP_HOST", "127.0.0.1")

os.makedirs(DATA_DIR, exist_ok=True)

app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "static"), static_url_path="/static")
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0


def _session_secret():
    path = os.path.join(DATA_DIR, "session.key")
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(os.urandom(32))
    with open(path, "rb") as f:
        return f.read()


app.secret_key = _session_secret()
app.config.update(
    SESSION_COOKIE_NAME="vg_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=dt.timedelta(days=7),
)

DEFAULT_ADMIN_USER = "admin"
DEFAULT_ADMIN_PASS = "Admin@123"
# Paths reachable without signing in
PUBLIC_PATHS = {"/login", "/reset", "/api/auth/login", "/api/auth/forgot", "/api/auth/reset", "/api/auth/reset/check",
                "/api/auth/register", "/api/auth/options", "/api/version", "/download/setup",
                "/static/login.css", "/static/login.js", "/static/reset.js"}
ADMIN_PREFIXES = ("/api/users", "/api/settings")
ROLES = {"admin": "Administrator", "operator": "Operator"}
RESET_TTL_MINUTES = 30
login_failures = {}          # ip -> [count, locked_until_ts]
login_lock = threading.Lock()
MAX_FAILURES, LOCK_SECONDS = 5, 60


@app.before_request
def require_login():
    if request.path in PUBLIC_PATHS:
        return None
    uid = session.get("uid")
    user = None
    if uid:
        with db() as c:
            user = c.execute("SELECT id, role, session_ver FROM users WHERE id=?", (uid,)).fetchone()
        # signed out everywhere when the account is deleted or its password is changed / reset
        if not user or (user["session_ver"] or 0) != session.get("ver", 0):
            session.clear()
            user = None
    if user:
        g.uid, g.admin = user["id"], user["role"] == "admin"
        if request.path.startswith(ADMIN_PREFIXES) and user["role"] != "admin":
            return jsonify({"error": "Only administrators can do this."}), 403
        return None
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not signed in", "auth": False}), 401
    return redirect("/login")


@app.after_request
def no_cache(resp):
    resp.headers["Cache-Control"] = "no-cache, must-revalidate"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp
scheduler = BackgroundScheduler(job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 300})
running_jobs = set()
running_lock = threading.Lock()
stop_requests = {}  # job_id -> {"event": Event, "by": username, "cancel": [callables]}
_run_ctx = threading.local()  # the stop request of the backup running on this thread


class BackupStopped(Exception):
    """A user pressed Stop; the run ends as 'stopped' and its partial files are removed."""


def stop_point():
    """Raise BackupStopped if Stop was pressed for the backup running on this thread."""
    req = getattr(_run_ctx, "req", None)
    if req and req["event"].is_set():
        raise BackupStopped()


def stopping():
    req = getattr(_run_ctx, "req", None)
    return bool(req and req["event"].is_set())


class on_stop:
    """`with on_stop(fn):` calls fn() if Stop is pressed while the block runs (kill a tool, cancel SQL)."""

    def __init__(self, fn):
        self.fn, self.req = fn, getattr(_run_ctx, "req", None)

    def __enter__(self):
        if self.req:
            self.req["cancel"].append(self.fn)
            if self.req["event"].is_set():
                self.fn()
        return self

    def __exit__(self, *exc):
        if self.req and self.fn in self.req["cancel"]:
            self.req["cancel"].remove(self.fn)
        return False


def request_stop(job_id, by):
    """Ask a running backup to stop. Returns False if it is not running."""
    with running_lock:
        req = stop_requests.get(job_id)
        if not req:
            return False
        if not req["event"].is_set():
            req["by"] = by
            req["event"].set()
        cancels = list(req["cancel"])
    for fn in cancels:
        try:
            fn()
        except Exception:  # noqa: BLE001
            pass
    return True


def run_tool(cmd, env):
    """subprocess.run that Stop can kill."""
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    with on_stop(p.kill):
        out, errtxt = p.communicate()
    stop_point()
    return subprocess.CompletedProcess(cmd, p.returncode, out, errtxt)


def copy_file_stoppable(src, dst, *_args, **_kw):
    """shutil.copyfile in 8 MB pieces, checking Stop between pieces."""
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        while True:
            stop_point()
            chunk = fi.read(8 * 1048576)
            if not chunk:
                break
            fo.write(chunk)
    try:
        shutil.copystat(src, dst)
    except OSError:
        pass
    return dst

DEFAULT_PORTS = {"mssql": 1433, "mysql": 3306, "postgres": 5432}
SYSTEM_DBS = {
    "mssql": {"master", "tempdb", "model", "msdb"},
    "mysql": {"information_schema", "mysql", "performance_schema", "sys"},
    "postgres": set(),
}


# --------------------------------------------------------------------------- #
#  Secrets (passwords are encrypted at rest with a local key)
# --------------------------------------------------------------------------- #
def _load_key():
    if not os.path.exists(KEY_PATH):
        with open(KEY_PATH, "wb") as f:
            f.write(Fernet.generate_key())
    with open(KEY_PATH, "rb") as f:
        return Fernet(f.read())


FERNET = _load_key()


def encrypt(value):
    return FERNET.encrypt(value.encode()).decode() if value else ""


def decrypt(value):
    if not value:
        return ""
    try:
        return FERNET.decrypt(value.encode()).decode()
    except InvalidToken:
        return ""


# --------------------------------------------------------------------------- #
#  Storage
# --------------------------------------------------------------------------- #
def db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                job_type TEXT NOT NULL,              -- files | database
                source_path TEXT DEFAULT '',
                source_user TEXT DEFAULT '',
                source_pass TEXT DEFAULT '',
                dest_path TEXT NOT NULL,
                dest_user TEXT DEFAULT '',
                dest_pass TEXT DEFAULT '',
                db_type TEXT DEFAULT '',              -- mssql | mysql | postgres
                db_host TEXT DEFAULT '',
                db_port INTEGER,
                db_user TEXT DEFAULT '',
                db_pass TEXT DEFAULT '',
                db_auth TEXT DEFAULT 'sql',           -- sql | windows (SQL Server only)
                db_name TEXT DEFAULT '',
                db_tables TEXT DEFAULT '[]',
                export_format TEXT DEFAULT 'csv',     -- csv | sql
                compress INTEGER DEFAULT 1,
                retention INTEGER DEFAULT 0,
                schedule TEXT DEFAULT '{"type":"manual"}',
                enabled INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT,
                last_run_at TEXT,
                last_status TEXT
            );
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER,
                job_name TEXT,
                trigger TEXT,
                started_at TEXT,
                finished_at TEXT,
                status TEXT,
                message TEXT,
                size_bytes INTEGER DEFAULT 0,
                output_path TEXT
            );
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT DEFAULT 'admin',
                created_at TEXT,
                last_login_at TEXT
            );
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            CREATE TABLE IF NOT EXISTS password_resets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                used_at TEXT,
                created_at TEXT
            );
            """
        )
        ucols = {r[1] for r in c.execute("PRAGMA table_info(users)")}
        for col, ddl in (("email", "TEXT DEFAULT ''"), ("session_ver", "INTEGER DEFAULT 0"),
                         ("source", "TEXT DEFAULT 'admin'"),  # admin = added by an admin, signup = self-made
                         ("alert_on", "TEXT DEFAULT 'all'"), ("alert_email", "TEXT DEFAULT ''"),
                         ("alert_scope", "TEXT DEFAULT 'mine'")):  # alerts: all | fail | off; scope mine | all (admins)
            if col not in ucols:
                c.execute(f"ALTER TABLE users ADD COLUMN {col} {ddl}")
        if not c.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            c.execute("INSERT INTO users (username, password_hash, role, created_at) VALUES (?,?,?,?)",
                      (DEFAULT_ADMIN_USER, generate_password_hash(DEFAULT_ADMIN_PASS), "admin", now_iso()))
            print(f"  Created default admin account: {DEFAULT_ADMIN_USER}")
        # Any run left "running" from a previous process is stale
        c.execute("UPDATE runs SET status='failed', message='Interrupted (application restarted)' WHERE status='running'")
        cols = {r[1] for r in c.execute("PRAGMA table_info(jobs)")}
        for col, ddl in (("db_auth", "TEXT DEFAULT 'sql'"), ("db_names", "TEXT DEFAULT '[]'"),
                         ("server_path", "TEXT DEFAULT ''"),
                         ("files_mode", "TEXT DEFAULT 'full'"),  # folder jobs: full | update | chain
                         ("agent_jobs", "INTEGER DEFAULT 0"),  # also script SQL Agent jobs / MySQL events
                         ("owner_id", "INTEGER")):  # NULL = made by an administrator (before owners existed)
            if col not in cols:
                c.execute(f"ALTER TABLE jobs ADD COLUMN {col} {ddl}")
        if "data_bytes" not in {r[1] for r in c.execute("PRAGMA table_info(runs)")}:
            c.execute("ALTER TABLE runs ADD COLUMN data_bytes INTEGER DEFAULT 0")  # size before ZIP
        if "owner_id" not in {r[1] for r in c.execute("PRAGMA table_info(runs)")}:
            c.execute("ALTER TABLE runs ADD COLUMN owner_id INTEGER")
            c.execute("UPDATE runs SET owner_id=(SELECT owner_id FROM jobs WHERE jobs.id=runs.job_id)")


def now_iso():
    return dt.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def job_to_dict(row, include_secrets=False):
    d = dict(row)
    d["db_tables"] = json.loads(d.get("db_tables") or "[]")
    d["db_names"] = json.loads(d.get("db_names") or "[]")
    if not d["db_names"] and d.get("db_name"):
        d["db_names"] = [d["db_name"]]
    d["schedule"] = json.loads(d.get("schedule") or '{"type":"manual"}')
    for k in ("source_pass", "dest_pass", "db_pass"):
        if include_secrets:
            d[k] = decrypt(d[k])
        else:
            d["has_" + k] = bool(d[k])
            d[k] = ""
    sj = scheduler.get_job(f"job-{d['id']}")
    nrt = getattr(sj, "next_run_time", None) if sj else None
    d["next_run"] = nrt.strftime("%Y-%m-%d %H:%M:%S") if nrt else None
    with running_lock:
        d["running"] = d["id"] in running_jobs
        req = stop_requests.get(d["id"])
        d["stopping"] = bool(req and req["event"].is_set())
    return d


def get_job(job_id, include_secrets=False):
    with db() as c:
        row = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    return job_to_dict(row, include_secrets) if row else None


# ---- who sees what: administrators see every job and backup; operators only their own
def can_see(job):
    return bool(job) and (getattr(g, "admin", False) or job.get("owner_id") == getattr(g, "uid", -1))


def my_job(job_id, include_secrets=False):
    """The job, if the signed-in user may see it; otherwise None (reported as "not found")."""
    j = get_job(job_id, include_secrets)
    return j if can_see(j) else None


def owner_filter(col="owner_id"):
    """SQL condition + params limiting rows to the signed-in operator (nothing for admins)."""
    return ("1=1", []) if g.admin else (f"{col}=?", [g.uid])


# --------------------------------------------------------------------------- #
#  Network shares
# --------------------------------------------------------------------------- #
def unc_root(path):
    m = re.match(r"^(\\\\[^\\]+\\[^\\]+)", path or "")
    return m.group(1) if m else None


def connect_share(path, user, password):
    """Authenticate to \\\\server\\share using 'net use' when credentials are supplied."""
    root = unc_root(path)
    if not root or not user or os.name != "nt":
        return
    cmd = ["net", "use", root, password or "", f"/user:{user}", "/persistent:no"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 and "1219" not in (res.stderr + res.stdout):
        raise RuntimeError(f"Could not connect to {root}: {(res.stderr or res.stdout).strip()}")


# --------------------------------------------------------------------------- #
#  Database connectivity
# --------------------------------------------------------------------------- #
def mssql_driver():
    import pyodbc

    drivers = pyodbc.drivers()
    for pref in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server"):
        if pref in drivers:
            return pref
    raise RuntimeError("No SQL Server ODBC driver found. Install 'ODBC Driver 18 for SQL Server'.")


def connect_database(db_type, host, port, user, password, database=None, auth="sql"):
    port = int(port or DEFAULT_PORTS.get(db_type, 0))
    if db_type == "mssql":
        import pyodbc

        driver = mssql_driver()
        parts = [f"DRIVER={{{driver}}}", f"SERVER={host},{port}"]
        if database:
            parts.append(f"DATABASE={{{database}}}")
        if auth == "windows":
            parts.append("Trusted_Connection=yes")
        else:
            if not user:
                raise ValueError("Enter the SQL Server login name (for example 'sa') and its password.")
            parts += [f"UID={{{user}}}", f"PWD={{{password}}}"]
        if "ODBC Driver" in driver:
            parts += ["Encrypt=optional", "TrustServerCertificate=yes"]
        return pyodbc.connect(";".join(parts), timeout=10)
    if db_type == "mysql":
        import pymysql

        return pymysql.connect(host=host, port=port, user=user, password=password,
                               database=database or None, connect_timeout=10, charset="utf8mb4")
    if db_type == "postgres":
        import psycopg2

        if database:
            return psycopg2.connect(host=host, port=port, user=user, password=password,
                                    dbname=database, connect_timeout=10)
        # Listing databases needs *a* database to connect to. "postgres" is the usual one, but some
        # servers have dropped it, so also try template1 and a database named after the login.
        first = None
        for name in dict.fromkeys(["postgres", "template1", user or "postgres"]):
            try:
                return psycopg2.connect(host=host, port=port, user=user, password=password,
                                        dbname=name, connect_timeout=10)
            except psycopg2.OperationalError as e:
                if "does not exist" not in str(e):
                    raise  # wrong password, pg_hba.conf, unreachable...: trying others won't help
                first = first or e
        raise first
    raise ValueError(f"Unsupported database type: {db_type}")


def friendly_db_error(exc, host="", port=""):
    raw = str(exc)
    low = raw.lower()
    where = f"{host}:{port}" if host else "the server"
    if "sspi" in low or "domain controller" in low:
        msg = ("Windows Authentication failed - this PC cannot reach a domain controller to log in with your "
               "Windows account. Choose 'SQL Server Authentication' and enter a SQL login (e.g. sa) and password.")
    elif "18456" in raw or "login failed" in low or "access denied for user" in low or "password authentication failed" in low:
        msg = "Login failed - the username or password is wrong, or this login is not allowed on the server."
    elif "pg_hba.conf" in low:
        msg = (f"The PostgreSQL server at {where} does not allow this login from this PC. On the database server, add a "
               "line to pg_hba.conf such as  host all <user> <this PC's IP>/32 scram-sha-256  and reload PostgreSQL.")
    elif "database" in low and "does not exist" in low:
        msg = ("That database does not exist on this server (it may have been renamed or dropped). To list databases, "
               "Apex connects to postgres, template1 or one named after the login; if none exist, ask the DBA which "
               "database this login may connect to.")
    elif "mixed mode" in low or "18452" in raw:
        msg = "The server only allows Windows logins. Enable 'SQL Server and Windows Authentication mode' on the server."
    elif any(k in low for k in ("tcp provider", "timeout", "timed out", "could not open a connection",
                                 "actively refused", "can't connect", "connection refused", "network-related")):
        msg = (f"Cannot reach the database at {where}. Check the IP address and port, that the database service is "
               "running, that it accepts remote TCP/IP connections, and that the firewall allows the port.")
    else:
        return raw
    return f"{msg}  [Details: {raw[:300]}]"


def list_databases(conn, db_type, include_system=False):
    """Return [{name, size_mb}] for every database the login can see."""
    cur = conn.cursor()
    if db_type == "mssql":
        cur.execute("""
            SELECT d.name, CAST(SUM(CAST(mf.size AS bigint)) * 8 / 1024.0 AS float)
            FROM sys.databases d LEFT JOIN sys.master_files mf ON mf.database_id = d.database_id
            WHERE d.state_desc = 'ONLINE' AND d.name <> 'tempdb'
            GROUP BY d.name ORDER BY d.name""")
    elif db_type == "mysql":
        cur.execute("""
            SELECT s.SCHEMA_NAME, COALESCE(SUM(t.DATA_LENGTH + t.INDEX_LENGTH), 0) / 1048576
            FROM information_schema.SCHEMATA s
            LEFT JOIN information_schema.TABLES t ON t.TABLE_SCHEMA = s.SCHEMA_NAME
            GROUP BY s.SCHEMA_NAME ORDER BY s.SCHEMA_NAME""")
    else:
        cur.execute("""
            SELECT datname, CASE WHEN has_database_privilege(datname, 'CONNECT')
                                 THEN pg_database_size(datname) / 1048576.0 END
            FROM pg_database WHERE datistemplate = false AND datallowconn ORDER BY datname""")
    rows = [{"name": r[0], "size_mb": round(float(r[1]), 1) if r[1] is not None else None} for r in cur.fetchall()]
    if not include_system:
        rows = [r for r in rows if r["name"] not in SYSTEM_DBS[db_type]]
    return rows


def fetch_scalar(cur):
    """Return the first value of the last result set produced by a batch."""
    val = None
    while True:
        if cur.description:
            row = cur.fetchone()
            if row:
                val = row[0]
        if not cur.nextset():
            break
    return val


def mssql_server_info(conn):
    cur = conn.cursor()
    info = {"backup_path": None, "edition": "", "express": False, "version": ""}
    try:
        cur.execute("SELECT CAST(SERVERPROPERTY('Edition') AS nvarchar(200)), "
                    "CAST(SERVERPROPERTY('EngineEdition') AS int), CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(50))")
        ed, eng, ver = cur.fetchone()
        info.update(edition=ed or "", express=(eng == 4), version=ver or "")
    except Exception:  # noqa: BLE001
        pass
    try:
        cur.execute("SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))")
        info["backup_path"] = cur.fetchone()[0]
    except Exception:  # noqa: BLE001
        pass
    if not info["backup_path"]:
        try:
            cur.execute("""SET NOCOUNT ON; DECLARE @p nvarchar(4000);
                EXEC master.dbo.xp_instance_regread N'HKEY_LOCAL_MACHINE',
                     N'Software\\Microsoft\\MSSQLServer\\MSSQLServer', N'BackupDirectory', @p OUTPUT;
                SELECT @p""")
            info["backup_path"] = fetch_scalar(cur)
        except Exception:  # noqa: BLE001
            pass
    return info


def list_tables(conn, db_type):
    cur = conn.cursor()
    if db_type == "mssql":
        cur.execute("""
            SELECT t.TABLE_SCHEMA, t.TABLE_NAME,
                   (SELECT SUM(p.rows) FROM sys.partitions p
                     WHERE p.object_id = OBJECT_ID(QUOTENAME(t.TABLE_SCHEMA)+'.'+QUOTENAME(t.TABLE_NAME))
                       AND p.index_id IN (0,1)) AS row_count
            FROM INFORMATION_SCHEMA.TABLES t
            WHERE t.TABLE_TYPE='BASE TABLE' ORDER BY 1,2""")
        return [{"name": f"{s}.{t}", "rows": int(r or 0)} for s, t, r in cur.fetchall()]
    if db_type == "mysql":
        cur.execute("""SELECT TABLE_NAME, TABLE_ROWS FROM information_schema.TABLES
                       WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE='BASE TABLE' ORDER BY TABLE_NAME""")
        return [{"name": t, "rows": int(r or 0)} for t, r in cur.fetchall()]
    cur.execute("""
        SELECT n.nspname, c.relname, GREATEST(c.reltuples, 0)::bigint
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind IN ('r','p') AND n.nspname NOT IN ('pg_catalog','information_schema')
          AND n.nspname NOT LIKE 'pg_toast%%'
        ORDER BY 1,2""")
    return [{"name": f"{s}.{t}", "rows": int(r or 0)} for s, t, r in cur.fetchall()]


def quote_table(db_type, name):
    if db_type == "mysql":
        return "`" + name.replace("`", "``") + "`"
    schema, _, table = name.partition(".") if "." in name else ("", "", name)
    if db_type == "mssql":
        q = lambda x: "[" + x.replace("]", "]]") + "]"
    else:
        q = lambda x: '"' + x.replace('"', '""') + '"'
    return f"{q(schema)}.{q(table)}" if schema else q(table)


def sql_literal(value, db_type):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return ("TRUE" if value else "FALSE") if db_type == "postgres" else ("1" if value else "0")
    if isinstance(value, (int, float, decimal.Decimal)):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        hx = bytes(value).hex()
        return f"'\\x{hx}'::bytea" if db_type == "postgres" else f"0x{hx}"
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return "'" + value.isoformat(sep=" ") + "'" if isinstance(value, dt.datetime) else "'" + value.isoformat() + "'"
    s = str(value).replace("'", "''")
    if db_type == "mysql":
        s = s.replace("\\", "\\\\")
    return ("N'" if db_type == "mssql" else "'") + s + "'"


def csv_value(value):
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "0x" + bytes(value).hex()
    return value


def export_table(conn, db_type, table, out_dir, fmt):
    qname = quote_table(db_type, table)
    safe = re.sub(r"[^\w.-]", "_", table)
    cur = conn.cursor()
    cur.execute(f"SELECT * FROM {qname}")
    cols = [d[0] for d in cur.description]
    count = 0
    if fmt == "sql":
        path = os.path.join(out_dir, f"{safe}.sql")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"-- Backup of {table} ({db_type}) taken {now_iso()}\n")
            if db_type == "mysql":
                c2 = conn.cursor()
                c2.execute(f"SHOW CREATE TABLE {qname}")
                f.write(f"DROP TABLE IF EXISTS {qname};\n{c2.fetchone()[1]};\n\n")
            col_list = ", ".join(quote_table(db_type, c) for c in cols)
            while True:
                stop_point()
                rows = cur.fetchmany(2000)
                if not rows:
                    break
                for r in rows:
                    vals = ", ".join(sql_literal(v, db_type) for v in r)
                    f.write(f"INSERT INTO {qname} ({col_list}) VALUES ({vals});\n")
                    count += 1
    else:
        path = os.path.join(out_dir, f"{safe}.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            while True:
                rows = cur.fetchmany(5000)
                if not rows:
                    break
                for r in rows:
                    w.writerow([csv_value(v) for v in r])
                    count += 1
    return count


# --------------------------------------------------------------------------- #
#  Full database backups
# --------------------------------------------------------------------------- #
STREAM_CHUNK = 32 * 1024 * 1024


def is_local_host(host):
    h = (host or "").strip().lower().split("\\")[0].split(",")[0]
    if h in {"127.0.0.1", "localhost", "::1", ".", "(local)", ""}:
        return True
    try:
        if h in {socket.gethostname().lower(), socket.getfqdn().lower()}:
            return True
        return h in {ai[4][0] for ai in socket.getaddrinfo(socket.gethostname(), None)}
    except OSError:
        return False


def fmt_size(n):
    n = n or 0
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            if unit == "B":
                return f"{int(n)} B"
            return f"{n:.2f} {unit}" if n < 10 else f"{n:.1f} {unit}" if n < 100 else f"{n:.0f} {unit}"
        n /= 1024


def data_size(output):
    """Size of the backup itself: for a ZIP, the total of the files inside it (before compression)."""
    if not output or not os.path.exists(output):
        return 0
    if os.path.isfile(output) and output.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(output) as z:
                return sum(i.file_size for i in z.infolist())
        except (OSError, zipfile.BadZipFile):
            pass
    return dir_size(output)


def mssql_stream_file(cur, server_file, local_file):
    """Copy a file from the SQL Server machine through the SQL connection (OPENROWSET BULK, max 2 GB)."""
    q = server_file.replace("'", "''")
    offset = 1
    with open(local_file, "wb") as f:
        while True:
            stop_point()
            cur.execute(f"SELECT SUBSTRING(BulkColumn, ?, ?) FROM OPENROWSET(BULK N'{q}', SINGLE_BLOB) AS b",
                        offset, STREAM_CHUNK)
            chunk = cur.fetchone()[0]
            if not chunk:
                break
            f.write(chunk)
            offset += len(chunk)
            if len(chunk) < STREAM_CHUNK:
                break


def mssql_full_backups(job, names, work, stamp):
    """BACKUP DATABASE ... TO DISK on the server, then bring each .bak into `work`."""
    host = job["db_host"]
    conn = connect_database("mssql", host, job["db_port"], job["db_user"], job["db_pass"], "master",
                            job.get("db_auth") or "sql")
    conn.autocommit = True  # BACKUP cannot run inside a transaction
    results, failures = [], []
    share_ok = True
    # optional login for the SQL Server's backup folder (admin share or UNC); stored in the job's
    # source_user / source_pass, which database jobs don't otherwise use
    share_user, share_pass = (job.get("source_user") or "").strip(), job.get("source_pass") or ""
    share_note = ""
    try:
        info = mssql_server_info(conn)
        server_dir = (job.get("server_path") or "").strip() or (info["backup_path"] or "")
        if not server_dir:
            raise RuntimeError("Could not find the SQL Server backup folder. Enter one under 'Server backup folder'.")
        sep = "/" if ("/" in server_dir and "\\" not in server_dir) else "\\"
        cur = conn.cursor()
        for name in names:
            stop_point()
            try:
                server_file = server_dir.rstrip("\\/") + sep + f"{safe_name(name)}_{stamp}.bak"
                qdb = "[" + name.replace("]", "]]") + "]"
                qpath = server_file.replace("'", "''")
                base_sql = f"BACKUP DATABASE {qdb} TO DISK = N'{qpath}' WITH COPY_ONLY, INIT, FORMAT, CHECKSUM, STATS = 10"
                # Full-size .bak: NO_COMPRESSION overrides a server-wide "backup compression default" of ON
                compressed = False
                try:
                    with on_stop(cur.cancel):  # Stop cancels the BACKUP on the SQL Server
                        cur.execute(base_sql + ", NO_COMPRESSION")
                        while cur.nextset():
                            pass
                except Exception as e:  # noqa: BLE001
                    stop_point()
                    if "NO_COMPRESSION" in str(e):  # "'NO_COMPRESSION' is not a recognized BACKUP option"
                        # SQL Server 2005 does not know the option (and never compresses): plain BACKUP
                        with on_stop(cur.cancel):
                            cur.execute(base_sql)
                            while cur.nextset():
                                pass
                    else:
                        raise
                stop_point()

                local_file = os.path.join(work, f"{safe_name(name)}.bak")
                candidates = []
                if server_file.startswith("\\\\") or is_local_host(host):
                    candidates.append(server_file)
                elif share_ok and re.match(r"^[A-Za-z]:\\", server_file):
                    h = host.split("\\")[0].split(",")[0]
                    candidates.append(f"\\\\{h}\\{server_file[0]}$\\{server_file[3:]}")
                method = None
                for cand in candidates:
                    try:
                        if share_user and cand.startswith("\\\\"):
                            connect_share(cand, share_user, share_pass)
                        if os.path.exists(cand):
                            t0 = time.time()
                            copy_file_stoppable(cand, local_file)
                            os.remove(cand)
                            mbps = os.path.getsize(local_file) / 1048576 / max(time.time() - t0, 0.001)
                            method = f"copied from server over the network ({mbps:,.0f} MB/s)"
                            break
                        share_note = f"could not open {cand}"
                    except BackupStopped:
                        raise
                    except (OSError, RuntimeError) as e:
                        share_note = str(e).strip().splitlines()[0][:200]
                if not method:
                    if candidates and not server_file.startswith("\\\\") and not is_local_host(host):
                        share_ok = False  # admin share unreachable; don't retry for other databases
                    try:
                        mssql_stream_file(cur, server_file, local_file)
                    except BackupStopped:
                        try:  # don't leave the finished .bak behind on the SQL Server
                            cur.execute("EXEC master.sys.xp_delete_file 0, ?", server_file)
                        except Exception:  # noqa: BLE001
                            pass
                        raise
                    except Exception as e:  # noqa: BLE001
                        raise RuntimeError(
                            f"Backup was created on the server at {server_file} but could not be copied here "
                            f"({e}). For backups over 2 GB, set 'Server backup folder' to a network share "
                            f"(\\\\server\\share) that both machines can reach.") from e
                    method = ("transferred over the SQL connection (slow" +
                              (f": {share_note}" if share_note else "") +
                              ("" if share_user else ". Fill in 'Network login for the SQL Server backup folder' "
                                                     "in the job to copy at network speed") + ")")
                    try:
                        cur.execute("EXEC master.sys.xp_delete_file 0, ?", server_file)
                        while cur.nextset():
                            pass
                    except Exception:  # noqa: BLE001
                        method += f"; server copy left at {server_file}"
                size = os.path.getsize(local_file)
                results.append(f"{name}.bak {fmt_size(size)}{' (compressed)' if compressed else ''}, {method}")
            except BackupStopped:
                raise
            except Exception as e:  # noqa: BLE001
                stop_point()
                failures.append(f"{name}: {friendly_db_error(e, host, job['db_port'])}")
    finally:
        conn.close()
    return results, failures


def find_tool(name):
    found = shutil.which(name)
    if found:
        return found
    patterns = {
        "pg_dump": [r"C:\Program Files\PostgreSQL\*\bin\pg_dump.exe"],
        "mysqldump": [r"C:\Program Files\MySQL\*\bin\mysqldump.exe",
                      r"C:\Program Files\MariaDB*\bin\mysqldump.exe"],
    }
    hits = [h for pat in patterns.get(name, []) for h in glob.glob(pat)]
    hits.sort(key=lambda x: [int(n) for n in re.findall(r"\d+", x)], reverse=True)
    return hits[0] if hits else None


# --------------------------------------------------------------------------- #
#  pg_dump must be the same major version as the PostgreSQL server, or newer.
#  Apex uses the newest pg_dump on this PC and, if the server is newer still,
#  downloads that version's command-line tools (only the bin folder, ~30 MB).
# --------------------------------------------------------------------------- #
PG_TOOLS_DIR = os.path.join(DATA_DIR, "tools")
PG_ZIP_URL = "https://get.enterprisedb.com/postgresql/postgresql-{v}-windows-x64-binaries.zip"
_pg_tools_lock = threading.Lock()
_tool_versions = {}


class ToolError(RuntimeError):
    """A message for the run log as it is (not reworded by friendly_db_error)."""


def tool_version(path):
    """(major, minor) of a pg_dump / mysqldump from its --version output, or (0, 0)."""
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        return (0, 0)
    if key not in _tool_versions:
        ver = (0, 0)
        try:
            out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=20,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            m = re.search(r"(\d+)(?:\.(\d+))?", out.split(")", 1)[-1] if ")" in out else out)
            if m:
                ver = (int(m[1]), int(m[2] or 0))
        except (OSError, subprocess.SubprocessError):
            pass
        _tool_versions[key] = ver
    return _tool_versions[key]


def find_pg_dump():
    """The newest pg_dump on this PC: PATH, every PostgreSQL install, and tools Apex downloaded."""
    cands = [shutil.which("pg_dump")]
    cands += glob.glob(r"C:\Program Files\PostgreSQL\*\bin\pg_dump.exe")
    cands += glob.glob(os.path.join(PG_TOOLS_DIR, "postgresql-*", "bin", "pg_dump.exe"))
    cands = [c for c in dict.fromkeys(cands) if c and os.path.isfile(c)]
    return max(cands, key=tool_version, default=None)


class HttpRangeFile(io.RawIOBase):
    """A read-only, seekable view of a file on a web server (HTTP Range requests), so zipfile can
    pull a few files out of a big ZIP without downloading all of it."""

    def __init__(self, url, block=4 << 20):
        self.url, self.block, self.pos, self.buf, self.start = url, block, 0, b"", 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as r:
            self.size = int(r.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0:
            return b""
        if not (self.start <= self.pos and self.pos + n <= self.start + len(self.buf)):
            stop_point()
            end = min(self.size, self.pos + max(n, self.block)) - 1
            req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                if r.status != 206:
                    raise OSError("the download server does not support partial downloads")
                self.buf, self.start = r.read(), self.pos
        off = self.pos - self.start
        data = self.buf[off:off + n]
        self.pos += len(data)
        return data


def pg_zip_url(major, minor):
    """URL of the PostgreSQL <major> Windows binaries ZIP (closest release at or below major.minor)."""
    for mi in range(minor, -1, -1):
        for build in (1, 2, 3):
            url = PG_ZIP_URL.format(v=f"{major}.{mi}-{build}")
            try:
                with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
                    if r.status == 200:
                        return url
            except urllib.error.HTTPError:
                continue
    raise OSError(f"no PostgreSQL {major} Windows download found")


def download_pg_tools(major, minor=0):
    """Download the PostgreSQL <major> command-line tools into the data folder; return pg_dump.exe."""
    dest = os.path.join(PG_TOOLS_DIR, f"postgresql-{major}")
    exe = os.path.join(dest, "bin", "pg_dump.exe")
    with _pg_tools_lock:
        if os.path.isfile(exe):
            return exe
        if os.name != "nt":
            raise OSError("automatic download works on Windows only")
        part = dest + ".part"
        shutil.rmtree(part, ignore_errors=True)
        with zipfile.ZipFile(HttpRangeFile(pg_zip_url(major, minor))) as z:
            for info in z.infolist():
                name = info.filename
                if (not name.startswith("pgsql/bin/") or info.is_dir()
                        or os.path.basename(name).lower().startswith("wx")):  # pgAdmin's GUI libraries
                    continue
                stop_point()
                target = os.path.join(part, "bin", os.path.basename(name))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(info) as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 20)
        if not os.path.isfile(os.path.join(part, "bin", "pg_dump.exe")):
            raise OSError("pg_dump.exe was not in the download")
        shutil.rmtree(dest, ignore_errors=True)
        os.replace(part, dest)
        return exe


def pg_dump_for_server(old_tool, stderr):
    """pg_dump refused a newer server: get that server's version of pg_dump. Returns (path, note)."""
    m = re.search(r"server version:\s*(\d+)(?:\.(\d+))?", stderr)
    if not m:
        return None, ""
    major, minor = int(m[1]), int(m[2] or 0)
    mine = re.search(r"pg_dump version:\s*(\d+)", stderr)
    have = int(mine[1]) if mine else tool_version(old_tool)[0] if old_tool else 0
    try:
        exe = download_pg_tools(major, minor)
    except BackupStopped:
        raise
    except Exception as e:  # noqa: BLE001
        raise ToolError(
            f"The PostgreSQL server is version {major}, but the newest pg_dump on this PC is version {have}, and "
            f"pg_dump must be version {major} or newer. Apex tried to download the PostgreSQL {major} tools and "
            f"could not ({e}). Fix: on this PC install PostgreSQL {major} from "
            f"https://www.enterprisedb.com/downloads/postgres-postgresql-downloads and tick only "
            f"'Command Line Tools'.") from e
    return exe, f"downloaded PostgreSQL {major} tools to match the server"


def dump_full_backups(job, names, work):
    """MySQL / PostgreSQL full backup via mysqldump / pg_dump (built-in SQL export as fallback)."""
    db_type, host = job["db_type"], job["db_host"]
    port = str(job["db_port"] or DEFAULT_PORTS[db_type])
    tool = find_pg_dump() if db_type == "postgres" else find_tool("mysqldump")
    results, failures = [], []
    for name in names:
        stop_point()
        try:
            if tool and db_type == "postgres":
                plain = job.get("export_format") == "plain"
                out = os.path.join(work, f"{safe_name(name)}.{'sql' if plain else 'backup'}")
                env = {**os.environ, "PGPASSWORD": job["db_pass"]}
                cmd = [tool, "-h", host, "-p", port, "-U", job["db_user"], "-F", "p" if plain else "c", "-f", out, name]
            elif tool:
                out = os.path.join(work, f"{safe_name(name)}.sql")
                env = {**os.environ, "MYSQL_PWD": job["db_pass"]}
                cmd = [tool, "-h", host, "-P", port, "-u", job["db_user"], "--single-transaction",
                       "--routines", "--triggers", "--databases", name, "-r", out]
            if tool:
                res = run_tool(cmd, env)
                note = ""
                if res.returncode != 0 and db_type == "postgres" and "version mismatch" in res.stderr:
                    newer, note = pg_dump_for_server(tool, res.stderr)
                    if newer:
                        tool = cmd[0] = newer
                        res = run_tool(cmd, env)
                if res.returncode != 0:
                    raise RuntimeError(res.stderr.strip() or f"{os.path.basename(tool)} failed")
                label = os.path.basename(tool)
                if db_type == "postgres" and tool_version(tool)[0]:
                    label = "pg_dump %d.%d" % tool_version(tool)
                results.append(f"{name}: {os.path.basename(out)} {fmt_size(os.path.getsize(out))} ({label}"
                               f"{'; ' + note if note else ''})")
                continue
            # Fallback: export every table as SQL INSERT statements
            folder = os.path.join(work, safe_name(name))
            os.makedirs(folder, exist_ok=True)
            conn = connect_database(db_type, host, job["db_port"], job["db_user"], job["db_pass"], name)
            try:
                tables = list_tables(conn, db_type)
                rows = sum(export_table(conn, db_type, t["name"], folder, "sql") for t in tables)
            finally:
                conn.close()
            results.append(f"{name}: {len(tables)} tables, {rows:,} rows (built-in SQL export; "
                           f"install {'pg_dump' if db_type == 'postgres' else 'mysqldump'} for a native dump)")
        except BackupStopped:
            raise
        except Exception as e:  # noqa: BLE001
            stop_point()
            failures.append(f"{name}: {e if isinstance(e, ToolError) else friendly_db_error(e, host, port)}")
    return results, failures


# --------------------------------------------------------------------------- #
#  Scheduled jobs on the database server (SQL Server Agent jobs, MySQL events)
# --------------------------------------------------------------------------- #
JOBS_FOLDER = {"mssql": "SQL_Agent_Jobs", "mysql": "MySQL_Events"}
JOBS_LABEL = {"mssql": "SQL Agent jobs", "mysql": "MySQL scheduled events"}


def tsql_str(v):
    return "NULL" if v is None else "N'" + str(v).replace("'", "''") + "'"


def _rows(cur, sql, *args):
    cur.execute(sql, *args)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def mssql_job_scripts(conn):
    """Every SQL Server Agent job as a T-SQL script that re-creates it (like SSMS 'Script Job as CREATE')."""
    cur = conn.cursor()
    jobs = _rows(cur, """
        SELECT j.job_id, j.name, j.enabled, j.description, j.start_step_id,
               j.notify_level_eventlog, j.notify_level_email, j.notify_level_netsend, j.notify_level_page,
               j.delete_level, c.name AS category, SUSER_SNAME(j.owner_sid) AS owner,
               oe.name AS op_email, op.name AS op_page, ons.name AS op_netsend
        FROM msdb.dbo.sysjobs j
        LEFT JOIN msdb.dbo.syscategories c ON c.category_id = j.category_id
        LEFT JOIN msdb.dbo.sysoperators oe ON oe.id = j.notify_email_operator_id
        LEFT JOIN msdb.dbo.sysoperators op ON op.id = j.notify_page_operator_id
        LEFT JOIN msdb.dbo.sysoperators ons ON ons.id = j.notify_netsend_operator_id
        ORDER BY j.name""")
    steps = _rows(cur, """
        SELECT s.job_id, s.step_id, s.step_name, s.subsystem, s.command, s.additional_parameters,
               s.cmdexec_success_code, s.on_success_action, s.on_success_step_id, s.on_fail_action,
               s.on_fail_step_id, s.server, s.database_name, s.database_user_name, s.retry_attempts,
               s.retry_interval, s.os_run_priority, s.output_file_name, s.flags, p.name AS proxy
        FROM msdb.dbo.sysjobsteps s LEFT JOIN msdb.dbo.sysproxies p ON p.proxy_id = s.proxy_id
        ORDER BY s.job_id, s.step_id""")
    scheds = _rows(cur, """
        SELECT js.job_id, sc.name, sc.enabled, sc.freq_type, sc.freq_interval, sc.freq_subday_type,
               sc.freq_subday_interval, sc.freq_relative_interval, sc.freq_recurrence_factor,
               sc.active_start_date, sc.active_end_date, sc.active_start_time, sc.active_end_time
        FROM msdb.dbo.sysjobschedules js JOIN msdb.dbo.sysschedules sc ON sc.schedule_id = js.schedule_id
        ORDER BY js.job_id, sc.name""")
    servers = _rows(cur, """
        SELECT js.job_id, CASE WHEN js.server_id = 0 THEN N'(local)' ELSE s.srvname END AS server_name
        FROM msdb.dbo.sysjobservers js LEFT JOIN master.dbo.sysservers s ON s.srvid = js.server_id""")
    by = lambda rows: {k: [r for r in rows if r["job_id"] == k] for k in {r["job_id"] for r in rows}}  # noqa: E731
    steps, scheds, servers = by(steps), by(scheds), by(servers)
    cur.execute("SELECT @@SERVERNAME")
    server = cur.fetchone()[0]

    def params(pairs):
        return ", \n\t\t".join(f"@{k}={v}" for k, v in pairs if v is not None)

    out = []
    for j in jobs:
        jid, name = j["job_id"], j["name"]
        cat = j["category"] or "[Uncategorized (Local)]"
        lines = [
            f"/* SQL Server Agent job: {name}",
            f"   Server: {server} - scripted by Apex Backup Manager on {dt.datetime.now():%Y-%m-%d %H:%M}",
            "   To restore: open in SSMS connected to the server and run (F5).",
            "   If a job with this name already exists, delete it first (or rename it). */",
            "USE [msdb]",
            "GO",
            "BEGIN TRANSACTION",
            "DECLARE @ReturnCode INT",
            "SELECT @ReturnCode = 0",
            f"IF NOT EXISTS (SELECT name FROM msdb.dbo.syscategories WHERE name={tsql_str(cat)} AND category_class=1)",
            "BEGIN",
            f"EXEC @ReturnCode = msdb.dbo.sp_add_category @class=N'JOB', @type=N'LOCAL', @name={tsql_str(cat)}",
            "IF (@@ERROR <> 0 OR @ReturnCode <> 0) GOTO QuitWithRollback",
            "END",
            "",
            "DECLARE @jobId BINARY(16)",
            "EXEC @ReturnCode = msdb.dbo.sp_add_job " + params([
                ("job_name", tsql_str(name)), ("enabled", int(j["enabled"])),
                ("notify_level_eventlog", j["notify_level_eventlog"]), ("notify_level_email", j["notify_level_email"]),
                ("notify_level_netsend", j["notify_level_netsend"]), ("notify_level_page", j["notify_level_page"]),
                ("delete_level", j["delete_level"]), ("description", tsql_str(j["description"] or "")),
                ("category_name", tsql_str(cat)), ("owner_login_name", tsql_str(j["owner"]) if j["owner"] else None),
                ("notify_email_operator_name", tsql_str(j["op_email"]) if j["op_email"] else None),
                ("notify_page_operator_name", tsql_str(j["op_page"]) if j["op_page"] else None),
                ("notify_netsend_operator_name", tsql_str(j["op_netsend"]) if j["op_netsend"] else None),
                ("job_id", "@jobId OUTPUT")]),
            "IF (@@ERROR <> 0 OR @ReturnCode <> 0) GOTO QuitWithRollback",
        ]
        for st in steps.get(jid, []):
            lines += [
                f"/* Step [{st['step_name']}] */",
                "EXEC @ReturnCode = msdb.dbo.sp_add_jobstep @job_id=@jobId, " + params([
                    ("step_name", tsql_str(st["step_name"])), ("step_id", st["step_id"]),
                    ("cmdexec_success_code", st["cmdexec_success_code"]),
                    ("on_success_action", st["on_success_action"]), ("on_success_step_id", st["on_success_step_id"]),
                    ("on_fail_action", st["on_fail_action"]), ("on_fail_step_id", st["on_fail_step_id"]),
                    ("retry_attempts", st["retry_attempts"]), ("retry_interval", st["retry_interval"]),
                    ("os_run_priority", st["os_run_priority"]), ("subsystem", tsql_str(st["subsystem"])),
                    ("command", tsql_str(st["command"] or "")),
                    ("additional_parameters", tsql_str(st["additional_parameters"]) if st["additional_parameters"] else None),
                    ("server", tsql_str(st["server"]) if st["server"] else None),
                    ("database_name", tsql_str(st["database_name"]) if st["database_name"] else None),
                    ("database_user_name", tsql_str(st["database_user_name"]) if st["database_user_name"] else None),
                    ("output_file_name", tsql_str(st["output_file_name"]) if st["output_file_name"] else None),
                    ("flags", st["flags"]), ("proxy_name", tsql_str(st["proxy"]) if st["proxy"] else None)]),
                "IF (@@ERROR <> 0 OR @ReturnCode <> 0) GOTO QuitWithRollback",
            ]
        lines += [f"EXEC @ReturnCode = msdb.dbo.sp_update_job @job_id = @jobId, @start_step_id = {j['start_step_id']}",
                  "IF (@@ERROR <> 0 OR @ReturnCode <> 0) GOTO QuitWithRollback"]
        for sc in scheds.get(jid, []):
            lines += [
                "EXEC @ReturnCode = msdb.dbo.sp_add_jobschedule @job_id=@jobId, " + params([
                    ("name", tsql_str(sc["name"])), ("enabled", int(sc["enabled"])),
                    ("freq_type", sc["freq_type"]), ("freq_interval", sc["freq_interval"]),
                    ("freq_subday_type", sc["freq_subday_type"]), ("freq_subday_interval", sc["freq_subday_interval"]),
                    ("freq_relative_interval", sc["freq_relative_interval"]),
                    ("freq_recurrence_factor", sc["freq_recurrence_factor"]),
                    ("active_start_date", sc["active_start_date"]), ("active_end_date", sc["active_end_date"]),
                    ("active_start_time", sc["active_start_time"]), ("active_end_time", sc["active_end_time"])]),
                "IF (@@ERROR <> 0 OR @ReturnCode <> 0) GOTO QuitWithRollback",
            ]
        for sv in servers.get(jid, []) or [{"server_name": "(local)"}]:
            lines += [f"EXEC @ReturnCode = msdb.dbo.sp_add_jobserver @job_id = @jobId, @server_name = {tsql_str(sv['server_name'] or '(local)')}",
                      "IF (@@ERROR <> 0 OR @ReturnCode <> 0) GOTO QuitWithRollback"]
        lines += ["COMMIT TRANSACTION", "GOTO EndSave", "QuitWithRollback:",
                  "    IF (@@TRANCOUNT > 0) ROLLBACK TRANSACTION", "EndSave:", "GO", ""]
        out.append((name, "\r\n".join(lines)))
    return out


def mysql_event_scripts(conn):
    """Every scheduled EVENT on the MySQL server, as re-runnable SQL (drop + create)."""
    cur = conn.cursor()
    cur.execute("SELECT EVENT_SCHEMA, EVENT_NAME FROM information_schema.EVENTS ORDER BY EVENT_SCHEMA, EVENT_NAME")
    events = list(cur.fetchall())
    cur.execute("SELECT @@event_scheduler, @@hostname")
    sched_on, server = cur.fetchone()
    out = []
    for schema, name in events:
        q = lambda x: "`" + str(x).replace("`", "``") + "`"  # noqa: E731
        cur.execute(f"SHOW CREATE EVENT {q(schema)}.{q(name)}")
        row = cur.fetchone()
        sql_mode, tz, create = row[1], row[2], row[3]
        text = "\n".join([
            f"-- MySQL scheduled event: {schema}.{name}",
            f"-- Server: {server} (event_scheduler is {sched_on}) - scripted by Apex Backup Manager on {dt.datetime.now():%Y-%m-%d %H:%M}",
            "-- To restore: run this file with the mysql client or MySQL Workbench.",
            f"USE {q(schema)};",
            f"SET @saved_sql_mode = @@sql_mode, @saved_time_zone = @@time_zone;",
            f"SET sql_mode = '{sql_mode}', time_zone = '{tz}';",
            "DELIMITER ;;",
            f"DROP EVENT IF EXISTS {q(name)};;",
            f"{create};;",
            "DELIMITER ;",
            "SET sql_mode = @saved_sql_mode, time_zone = @saved_time_zone;",
            ""])
        out.append((f"{schema}.{name}", text))
    return out


def backup_server_jobs(job, work):
    """Script every scheduled job on the database server into <work>/<folder>/, one file per job plus
    one file with all of them. New jobs on the server are picked up automatically on the next run."""
    db_type = job["db_type"]
    conn = connect_database(db_type, job["db_host"], job["db_port"], job["db_user"], job["db_pass"],
                            None, job.get("db_auth") or "sql")
    try:
        scripts = mssql_job_scripts(conn) if db_type == "mssql" else mysql_event_scripts(conn)
    finally:
        conn.close()
    folder = os.path.join(work, JOBS_FOLDER[db_type])
    os.makedirs(folder, exist_ok=True)
    ext_sep = "\r\n" if db_type == "mssql" else "\n"
    used = set()
    for name, text in scripts:
        fn = safe_name(name)
        while fn.lower() in used:
            fn += "_"
        used.add(fn.lower())
        with open(os.path.join(folder, fn + ".sql"), "w", encoding="utf-8-sig", newline="") as f:
            f.write(text)
    with open(os.path.join(folder, "_ALL_" + JOBS_FOLDER[db_type].upper() + ".sql"), "w",
              encoding="utf-8-sig", newline="") as f:
        f.write(ext_sep.join(t for _, t in scripts))
    names = [n for n, _ in scripts]
    key = f"server_jobs_{job['id']}"  # remember the list to report jobs added / removed since last time
    try:
        before = json.loads(get_setting(key, "null"))
    except ValueError:
        before = None
    set_setting(key, json.dumps(names))
    label = JOBS_LABEL[db_type]
    if not names:
        return (f"{label}: none on this server" +
                (" (SQL Server Express has no SQL Agent)" if db_type == "mssql" else ""), names)
    msg = f"{label}: {len(names)} scripted to {JOBS_FOLDER[db_type]}\\"
    if before is not None:
        new = [n for n in names if n not in before]
        gone = [n for n in before if n not in names]
        if new:
            msg += f"\n  new since last backup: {', '.join(new)}"
        if gone:
            msg += f"\n  no longer on the server: {', '.join(gone)}"
    return msg, names


# --------------------------------------------------------------------------- #
#  Backup execution
# --------------------------------------------------------------------------- #
def safe_name(name):
    return re.sub(r"[^\w-]+", "_", name).strip("_") or "backup"


def dir_size(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    total = 0
    for root, _, files in os.walk(path):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(root, fn))
            except OSError:
                pass
    return total


def zip_dir(src, zip_path, arc_root, compress=True):
    """compress=False only bundles the files (ZIP_STORED): the ZIP is the same size as what's inside."""
    skipped = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED,
                         allowZip64=True) as z:
        if os.path.isfile(src):
            z.write(src, os.path.join(arc_root, os.path.basename(src)))
            return 0
        for root, dirs, files in os.walk(src):
            rel = os.path.relpath(root, src)
            if not files and not dirs:
                z.writestr(os.path.join(arc_root, rel) + "/", "")
            for fn in files:
                stop_point()
                full = os.path.join(root, fn)
                try:
                    z.write(full, os.path.normpath(os.path.join(arc_root, rel, fn)))
                except (OSError, PermissionError):
                    skipped += 1
    return skipped


def apply_retention(dest, base, keep):
    if not keep or keep <= 0:
        return
    pat = re.compile(rf"^{re.escape(base)}_\d{{8}}_\d{{6}}(\.zip)?$")
    items = [os.path.join(dest, n) for n in os.listdir(dest) if pat.match(n)]
    items.sort(key=os.path.getmtime, reverse=True)
    for old in items[keep:]:
        shutil.rmtree(old, ignore_errors=True) if os.path.isdir(old) else os.remove(old)


# ---- folder backup types
FILES_MODES = ("full", "update", "chain")
MTIME_SLACK = 2.0  # FAT/SMB timestamps are only accurate to 2 seconds


def list_source(src):
    """{relative path: (size, mtime)} of every file under src (or src itself if it is a file),
    plus the list of empty folders. Unreadable entries are skipped."""
    files, empty = {}, []
    if os.path.isfile(src):
        st = os.stat(src)
        return {os.path.basename(src): (st.st_size, st.st_mtime)}, []
    for root, dirs, names in os.walk(src):
        stop_point()
        rel_root = os.path.relpath(root, src)
        if not dirs and not names and rel_root != ".":
            empty.append(rel_root)
        for fn in names:
            full = os.path.join(root, fn)
            try:
                st = os.stat(full)
            except OSError:
                continue
            files[os.path.normpath(os.path.join(rel_root, fn))] = (st.st_size, st.st_mtime)
    return files, empty


def src_file(src, rel):
    return src if os.path.isfile(src) else os.path.join(src, rel)


def changed(a, b):
    """True when (size, mtime) a and b describe different file contents."""
    return b is None or a[0] != b[0] or abs(a[1] - b[1]) > MTIME_SLACK


def copy_into(src, dst):
    """Copy one file; a stopped or failed copy leaves nothing half-written at dst."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    part = dst + ".apexpart"
    try:
        copy_file_stoppable(src, part)
        os.replace(part, dst)
    except BaseException:
        try:
            os.remove(part)
        except OSError:
            pass
        raise


def files_update(src, out_root):
    """Keep one copy at out_root, copying only new or modified files. Returns (copied, total, skipped)."""
    files, empty = list_source(src)
    copied = skipped = 0
    for rel, meta in files.items():
        stop_point()
        dst = os.path.join(out_root, rel)
        try:
            st = os.stat(dst)
            have = (st.st_size, st.st_mtime)
        except OSError:
            have = None
        if not changed(meta, have):
            continue
        try:
            copy_into(src_file(src, rel), dst)
            copied += 1
        except BackupStopped:
            raise
        except OSError:
            skipped += 1
    for rel in empty:
        os.makedirs(os.path.join(out_root, rel), exist_ok=True)
    return copied, len(files), skipped


def write_set(src, rels, out, arc_root, compress, note=""):
    """Write the given files as one backup copy: a .zip or a folder. Returns the files that were skipped."""
    skipped = []
    if compress:
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            for rel in rels:
                stop_point()
                try:
                    z.write(src_file(src, rel), os.path.join(arc_root, rel))
                except (OSError, PermissionError):
                    skipped.append(rel)
            if note:
                z.writestr("_apex_deleted_files.txt", note)
    else:
        os.makedirs(out, exist_ok=True)
        for rel in rels:
            try:
                copy_into(src_file(src, rel), os.path.join(out, arc_root, rel))
            except BackupStopped:
                raise
            except OSError:
                skipped.append(rel)
        if note:
            with open(os.path.join(out, "_apex_deleted_files.txt"), "w", encoding="utf-8") as f:
                f.write(note)
    return skipped


def files_chain(job, src, dest, base, stamp, partial):
    """Full copy, then incremental copies holding only new/changed files; after `retention` incrementals
    the next run starts a new full copy. The previous full+incrementals are kept until the new full exists,
    older ones are removed. Returns (output, message)."""
    state_path = os.path.join(dest, f"{base}.apex-chain.json")
    try:
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError):
        state = {"chains": [], "index": {}}
    chains = state.get("chains") or []
    cur = chains[-1] if chains else None
    keep = int(job["retention"] or 0)
    new_full = (not cur or not os.path.exists(os.path.join(dest, cur["full"]))
                or (keep > 0 and len(cur["incr"]) >= keep))

    files, _ = list_source(src)
    old = {k: tuple(v) for k, v in (state.get("index") or {}).items()}
    if new_full:
        pick = sorted(files)
        deleted = []
    else:
        pick = sorted(r for r, m in files.items() if changed(m, old.get(r)))
        deleted = sorted(set(old) - set(files))
        if not pick and not deleted:
            return "", f"No new or modified files since the last backup ({len(files):,} files checked). Nothing to copy."

    kind = "full" if new_full else "incr"
    ext = ".zip" if job["compress"] else ""
    label = f"{base}_{stamp}_{kind}"
    out = os.path.join(dest, label + ext)
    partial.append(out)
    note = ("Files deleted from the source since the previous backup:\n" + "\n".join(deleted) + "\n") if deleted else ""
    skipped = write_set(src, pick, out, os.path.basename(os.path.normpath(src)) or "root", job["compress"], note)
    stop_point()

    # remember what this copy holds; a file that could not be copied is retried next time
    index = {r: list(m) for r, m in files.items()}
    for r in skipped:
        if r in old:
            index[r] = list(old[r])
        else:
            index.pop(r, None)
    if new_full:
        chains.append({"full": label + ext, "incr": []})
        for gone in chains[:-2]:  # keep the previous set as a fallback, drop older ones
            for name in [gone["full"], *gone["incr"]]:
                p = os.path.join(dest, name)
                shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else (os.path.exists(p) and os.remove(p))
        chains = chains[-2:]
    else:
        cur["incr"].append(label + ext)
    state = {"chains": chains, "index": index}
    tmp = state_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f)
    os.replace(tmp, state_path)

    extra = f" ({len(skipped)} file(s) skipped - locked/denied)" if skipped else ""
    if new_full:
        nxt = f"the next {keep} run(s) copy only new or modified files" if keep else "later runs copy only new or modified files"
        return out, f"Full backup: {len(pick):,} files{extra}. {nxt[0].upper() + nxt[1:]}."
    n = len(cur["incr"])
    return out, (f"Incremental backup {n}{f' of {keep}' if keep else ''}: {len(pick):,} new or modified file(s) "
                 f"of {len(files):,}{extra}" + (f"; {len(deleted)} deleted file(s) listed" if deleted else "") + ".")


class AllDatabasesFailed(RuntimeError):
    """Every selected database failed; the message is already user-friendly."""


def run_job(job_id, trigger="manual"):
    job = get_job(job_id, include_secrets=True)
    if not job:
        return
    with running_lock:
        if job_id in running_jobs:
            return
        running_jobs.add(job_id)
        req = stop_requests[job_id] = {"event": threading.Event(), "by": "", "cancel": []}
    _run_ctx.req = req

    started = now_iso()
    with db() as c:
        run_id = c.execute(
            "INSERT INTO runs (job_id, job_name, trigger, started_at, status, message, owner_id) VALUES (?,?,?,?,?,?,?)",
            (job_id, job["name"], trigger, started, "running", "Backup in progress...", job.get("owner_id")),
        ).lastrowid

    status, message, size, output, data_bytes = "success", "", 0, "", 0
    db_files, failures = {}, []
    partial = []  # what this run wrote so far; removed if the run is stopped
    try:
        dest = job["dest_path"]
        connect_share(dest, job["dest_user"], job["dest_pass"])
        os.makedirs(dest, exist_ok=True)
        base = safe_name(job["name"])
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        label = f"{base}_{stamp}"

        if job["job_type"] == "files":
            src = job["source_path"]
            connect_share(src, job["source_user"], job["source_pass"])
            if not os.path.exists(src):
                raise FileNotFoundError(f"Source path not found: {src}")
            mode = job.get("files_mode") or "full"
            if mode == "update":
                # one copy, updated in place: never delete it, even if the run is stopped
                output = os.path.join(dest, base, os.path.basename(os.path.normpath(src)) or "root")
                copied, total, skipped = files_update(src, output)
                output = os.path.join(dest, base)
                message = (f"Updated the copy: {copied:,} new or modified file(s) of {total:,}" +
                           (f" ({skipped} file(s) skipped - locked/denied)" if skipped else ""))
            elif mode == "chain":
                output, message = files_chain(job, src, dest, base, stamp, partial)
            elif job["compress"]:
                output = os.path.join(dest, label + ".zip")
                partial.append(output)
                skipped = zip_dir(src, output, os.path.basename(os.path.normpath(src)) or "root")
                message = "Folder archived successfully" + (f" ({skipped} file(s) skipped - locked/denied)" if skipped else "")
            else:
                output = os.path.join(dest, label)
                partial.append(output)
                if os.path.isfile(src):
                    os.makedirs(output)
                    copy_file_stoppable(src, os.path.join(output, os.path.basename(src)))
                else:
                    shutil.copytree(src, os.path.join(output, os.path.basename(os.path.normpath(src)) or "root"),
                                    copy_function=copy_file_stoppable)
                message = "Folder copied successfully"
        else:
            names = job["db_names"]
            want_jobs = bool(job.get("agent_jobs")) and job["db_type"] in JOBS_FOLDER
            if not names and not want_jobs:
                raise ValueError("No databases selected for backup")
            work = os.path.join(dest, label)
            partial.append(work)
            os.makedirs(work, exist_ok=True)
            if not names:
                results, failures = [], []
            elif job["db_type"] == "mssql":
                results, failures = mssql_full_backups(job, names, work, stamp)
            else:
                results, failures = dump_full_backups(job, names, work)
            jobs_msg, server_jobs = "", None
            if want_jobs:
                stop_point()
                try:
                    jobs_msg, server_jobs = backup_server_jobs(job, work)
                except BackupStopped:
                    raise
                except Exception as e:  # noqa: BLE001
                    stop_point()
                    failures.append(f"{JOBS_LABEL[job['db_type']]}: "
                                    f"{friendly_db_error(e, job['db_host'], job['db_port'])}")
            with open(os.path.join(work, "_manifest.json"), "w", encoding="utf-8") as f:
                json.dump({"job": job["name"], "engine": job["db_type"], "host": job["db_host"],
                           "databases": names, "server_jobs": server_jobs, "taken_at": now_iso(),
                           "succeeded": results + ([jobs_msg] if jobs_msg else []), "failed": failures},
                          f, indent=2)
            for name in names:  # size of each database's backup file, for the alert email
                sn = safe_name(name)
                hits = [p for p in os.listdir(work) if p == sn or os.path.splitext(p)[0] == sn]
                if hits:
                    db_files[name] = sum(dir_size(os.path.join(work, p)) for p in hits)
            if not results and not jobs_msg:
                shutil.rmtree(work, ignore_errors=True)
                raise AllDatabasesFailed("\n".join(failures))
            if job["compress"]:
                output = work + ".zip"
                partial.append(output)
                zip_dir(work, output, label, compress=False)  # database backups keep their full size
                shutil.rmtree(work, ignore_errors=True)
            else:
                output = work
            message = (f"{len(results)} of {len(names)} database(s) backed up:\n" + "\n".join(results)
                       if names else "")
            if jobs_msg:
                message = (message + "\n\n" if message else "") + jobs_msg
            if failures:
                status = "failed"
                message += "\n\nFailed:\n" + "\n".join(failures)
        stop_point()
        size = dir_size(output) if output else 0
        data_bytes = data_size(output) or size
        if job["job_type"] == "database" or (job.get("files_mode") or "full") == "full":
            apply_retention(dest, base, job["retention"])
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, BackupStopped) or stopping():  # a killed tool can also surface as an error
            status, output, size, db_files, data_bytes = "stopped", "", 0, {}, 0
            message = f"Stopped by {req['by'] or 'a user'} before it finished. " + (
                "Files copied so far are kept in the backup copy." if job["job_type"] == "files"
                and job.get("files_mode") == "update" else "The partial backup was removed.")
            for p in partial:
                try:
                    shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.remove(p)
                except OSError:
                    pass
        else:
            status, message = "failed", (str(exc) if isinstance(exc, AllDatabasesFailed) else
                                         friendly_db_error(exc, job["db_host"], job["db_port"])
                                         if job["job_type"] == "database" else f"{type(exc).__name__}: {exc}")
            output = ""
            traceback.print_exc()
    finally:
        finished = now_iso()
        with db() as c:
            c.execute("UPDATE runs SET finished_at=?, status=?, message=?, size_bytes=?, data_bytes=?, "
                      "output_path=? WHERE id=?", (finished, status, message[:4000], size, data_bytes, output, run_id))
            c.execute("UPDATE jobs SET last_run_at=?, last_status=? WHERE id=?", (finished, status, job_id))
        with running_lock:
            running_jobs.discard(job_id)
            stop_requests.pop(job_id, None)
        _run_ctx.req = None
        threading.Thread(target=send_run_alerts, daemon=True, args=(job, {
            "status": status, "message": message, "size": size, "data": data_bytes, "output": output,
            "started": started,
            "finished": finished, "trigger": trigger, "db_files": db_files, "failures": failures})).start()


# --------------------------------------------------------------------------- #
#  Scheduling
# --------------------------------------------------------------------------- #
def build_trigger(s):
    t = s.get("type", "manual")
    if t == "manual":
        return None
    if t == "once":
        when = dt.datetime.fromisoformat(s["run_at"])
        return DateTrigger(run_date=when) if when > dt.datetime.now() else None
    if t == "interval":
        unit = s.get("unit", "hours")
        if unit not in ("minutes", "hours", "days"):
            raise ValueError("Invalid interval unit")
        return IntervalTrigger(**{unit: max(1, int(s.get("every", 1)))})
    hh, mm = (s.get("time") or "00:00").split(":")[:2]
    if t == "daily":
        return CronTrigger(hour=int(hh), minute=int(mm))
    if t == "weekly":
        days = s.get("days") or ["mon"]
        return CronTrigger(day_of_week=",".join(days), hour=int(hh), minute=int(mm))
    if t == "monthly":
        return CronTrigger(day=int(s.get("day", 1)), hour=int(hh), minute=int(mm))
    raise ValueError(f"Unknown schedule type {t}")


def sync_schedule(job_id):
    sid = f"job-{job_id}"
    if scheduler.get_job(sid):
        scheduler.remove_job(sid)
    job = get_job(job_id)
    if not job or not job["enabled"]:
        return
    trig = build_trigger(job["schedule"])
    if trig:
        scheduler.add_job(run_job, trig, args=[job_id, "scheduled"], id=sid, replace_existing=True)


# --------------------------------------------------------------------------- #
#  API
# --------------------------------------------------------------------------- #
def err(msg, code=400):
    return jsonify({"error": msg}), code


JOB_FIELDS = ["name", "description", "job_type", "source_path", "source_user", "dest_path", "dest_user",
              "db_type", "db_host", "db_port", "db_user", "db_name", "db_auth", "server_path", "export_format", "compress", "retention", "enabled", "files_mode", "agent_jobs"]
SECRET_FIELDS = ["source_pass", "dest_pass", "db_pass"]


def validate_job(p):
    if not (p.get("name") or "").strip():
        return "Job name is required"
    if p.get("job_type") not in ("files", "database"):
        return "Choose a backup type"
    if not (p.get("dest_path") or "").strip():
        return "Destination path is required"
    if (p.get("files_mode") or "full") not in FILES_MODES:
        return "Choose a backup type"
    if p["job_type"] == "files" and not (p.get("source_path") or "").strip():
        return "Source folder / network path is required"
    if p["job_type"] == "database":
        if p.get("db_type") not in DEFAULT_PORTS:
            return "Choose a database engine"
        if not p.get("db_host"):
            return "Database IP address / host is required"
        if p["db_type"] == "mssql" and p.get("db_auth") != "windows" and not p.get("db_user"):
            return "Enter the SQL Server login name"
        if not p.get("db_names") and not (p.get("agent_jobs") and p["db_type"] in ("mssql", "mysql")):
            return "Select at least one database"
    try:
        build_trigger(p.get("schedule") or {"type": "manual"})
    except Exception as e:  # noqa: BLE001
        return f"Invalid schedule: {e}"
    return None


def save_job(payload, job_id=None):
    problem = validate_job(payload)
    if problem:
        return err(problem)
    values = {k: payload.get(k) for k in JOB_FIELDS}
    values["name"] = values["name"].strip()
    values["compress"] = 1 if payload.get("compress", True) else 0
    values["enabled"] = 1 if payload.get("enabled", True) else 0
    values["retention"] = int(payload.get("retention") or 0)
    values["files_mode"] = payload.get("files_mode") or "full"
    values["agent_jobs"] = 1 if payload.get("agent_jobs") and payload.get("db_type") in ("mssql", "mysql") else 0
    values["db_port"] = int(payload["db_port"]) if payload.get("db_port") else None
    values["db_tables"] = "[]"
    values["db_names"] = json.dumps(payload.get("db_names") or [])
    values["db_name"] = (payload.get("db_names") or [""])[0]
    values["schedule"] = json.dumps(payload.get("schedule") or {"type": "manual"})
    values["export_format"] = payload.get("export_format") or "csv"
    values["db_auth"] = "windows" if payload.get("db_auth") == "windows" else "sql"
    for k in SECRET_FIELDS:
        if payload.get(k):
            values[k] = encrypt(payload[k])
        elif payload.get("clear_" + k) or job_id is None:
            values[k] = ""
    values["updated_at"] = now_iso()
    with db() as c:
        if job_id is None:
            values["created_at"] = values["updated_at"]
            values["owner_id"] = g.uid
            cols = ",".join(values)
            job_id = c.execute(f"INSERT INTO jobs ({cols}) VALUES ({','.join('?' * len(values))})",
                               list(values.values())).lastrowid
        else:
            sets = ",".join(f"{k}=?" for k in values)
            c.execute(f"UPDATE jobs SET {sets} WHERE id=?", [*values.values(), job_id])
    sync_schedule(job_id)
    return jsonify(get_job(job_id))


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# ----------------------------------------------------------------- auth
@app.get("/login")
def login_page():
    if session.get("uid"):
        return redirect("/")
    return send_from_directory(app.static_folder, "login.html")


@app.get("/reset")
def reset_page():
    return send_from_directory(app.static_folder, "reset.html")


USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def password_problem(pw):
    if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        return "Password must be at least 8 characters and include letters and numbers."
    return None


def set_password(c, user_id, new_pw):
    """Store a new password and sign the account out of every other session."""
    c.execute("UPDATE users SET password_hash=?, session_ver=COALESCE(session_ver,0)+1 WHERE id=?",
              (generate_password_hash(new_pw), user_id))
    c.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL", (now_iso(), user_id))
    return c.execute("SELECT session_ver FROM users WHERE id=?", (user_id,)).fetchone()[0]


def user_public(row):
    return {"id": row["id"], "username": row["username"], "email": row["email"] or "", "role": row["role"],
            "role_label": ROLES.get(row["role"], row["role"]), "created_at": row["created_at"],
            "last_login_at": row["last_login_at"], "password_set": bool(row["password_hash"]),
            "source": (row["source"] if "source" in row.keys() else None) or "admin"}


@app.post("/api/auth/login")
def api_login():
    body = request.get_json(silent=True) or {}
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    ip = request.remote_addr or "?"
    now = dt.datetime.now().timestamp()
    with login_lock:
        count, until = login_failures.get(ip, [0, 0])
        if until > now:
            return err(f"Too many failed attempts. Try again in {int(until - now) + 1} seconds.", 429)
    if not username:
        return err("Enter your employee number.")
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE username=? OR (email<>'' AND lower(email)=lower(?))",
                         (username, username)).fetchone()
    if user and not user["password_hash"]:
        # new employee: no password yet -> must set one through the emailed link
        return jsonify({"error": "You have not set a password yet. Use \u201cForgot password?\u201d and we will "
                                 "email you a link to set one.", "code": "no_password"}), 403
    if not password:
        return err("Enter your password.")
    if not user or not check_password_hash(user["password_hash"], password):
        with login_lock:
            count = login_failures.get(ip, [0, 0])[0] + 1
            login_failures[ip] = [0, now + LOCK_SECONDS] if count >= MAX_FAILURES else [count, 0]
        left = MAX_FAILURES - count
        msg = "Invalid employee number or password."
        if 0 < left <= 2:
            msg += f" {left} attempt(s) left before a short lock-out."
        elif left <= 0:
            msg = f"Too many failed attempts. Try again in {LOCK_SECONDS} seconds."
        return err(msg, 401)
    with login_lock:
        login_failures.pop(ip, None)
    session.clear()
    session["uid"] = user["id"]
    session["user"] = user["username"]
    session["ver"] = user["session_ver"] or 0
    session.permanent = bool(body.get("remember"))
    with db() as c:
        c.execute("UPDATE users SET last_login_at=? WHERE id=?", (now_iso(), user["id"]))
    return jsonify({"ok": True, "user": user["username"]})


@app.post("/api/auth/logout")
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/auth/me")
def api_me():
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
    if not user:
        session.clear()
        return err("Not signed in", 401)
    return jsonify({**user_public(user),
                    "default_password": check_password_hash(user["password_hash"], DEFAULT_ADMIN_PASS)})


@app.post("/api/auth/password")
def api_change_password():
    body = request.get_json(silent=True) or {}
    current, new = str(body.get("current", "")), str(body.get("new", ""))
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
        if not user or not check_password_hash(user["password_hash"], current):
            return err("Current password is incorrect.")
        problem = password_problem(new)
        if problem:
            return err(problem)
        if new == current:
            return err("New password must be different from the current one.")
        session["ver"] = set_password(c, user["id"], new)
    return jsonify({"ok": True})


# ------------------------------------------------------------ mail settings
MAIL_KEYS = ["smtp_host", "smtp_port", "smtp_security", "smtp_user", "smtp_pass", "from_email", "from_name", "app_url"]


def get_mail_settings(include_secret=False):
    with db() as c:
        rows = dict(c.execute("SELECT key, value FROM settings WHERE key LIKE 'mail.%'").fetchall())
    s = {k: rows.get("mail." + k, "") for k in MAIL_KEYS}
    s["smtp_port"] = int(s["smtp_port"] or 587)
    s["smtp_security"] = s["smtp_security"] or "starttls"
    s["from_name"] = s["from_name"] or "Apex Backup Manager"
    s["has_pass"] = bool(s["smtp_pass"])
    s["smtp_pass"] = decrypt(s["smtp_pass"]) if include_secret else ""
    s["configured"] = bool(s["smtp_host"] and s["from_email"])
    return s


def _login_error(s, exc):
    host = s["smtp_host"].lower()
    pw = s["smtp_pass"].replace(" ", "")
    if "gmail" in host or "google" in host:
        hint = ("Gmail refused the sign-in. Gmail does not accept your normal account password here: "
                "turn on 2-Step Verification, create an App Password at myaccount.google.com/apppasswords, "
                "and paste that 16-letter code as the SMTP password.")
        if len(pw) == 16 and pw.isalpha():
            hint = ("Gmail refused the sign-in. Check that the SMTP username is the full Gmail address that "
                    "created the App Password, and that the App Password has not been revoked.")
        return RuntimeError(hint)
    if "office365" in host or "outlook" in host:
        return RuntimeError("Microsoft refused the sign-in. Check the password (use an app password if the "
                            "account has MFA) and that SMTP AUTH is enabled for this mailbox in Microsoft 365.")
    code = getattr(exc, "smtp_code", "")
    return RuntimeError(f"The mail server refused the sign-in{f' ({code})' if code else ''}. "
                        "Check the SMTP username and password.")


def send_mail(to_addr, subject, text, html=None):
    s = get_mail_settings(include_secret=True)
    if not s["configured"]:
        raise RuntimeError("Mail is not set up. An administrator must fill in Mail Settings first.")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((s["from_name"], s["from_email"]))
    msg["To"] = to_addr
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    ctx = ssl.create_default_context()
    try:
        if s["smtp_security"] == "ssl":
            server = smtplib.SMTP_SSL(s["smtp_host"], s["smtp_port"], timeout=20, context=ctx)
        else:
            server = smtplib.SMTP(s["smtp_host"], s["smtp_port"], timeout=20)
            server.ehlo()
            if s["smtp_security"] == "starttls":
                server.starttls(context=ctx)
                server.ehlo()
        with server:
            if s["smtp_user"]:
                try:
                    server.login(s["smtp_user"], s["smtp_pass"])
                except (smtplib.SMTPAuthenticationError, smtplib.SMTPServerDisconnected) as e:
                    raise _login_error(s, e) from e
            server.send_message(msg)
    except RuntimeError:
        raise
    except smtplib.SMTPAuthenticationError as e:
        raise RuntimeError(f"The mail server rejected the username or password ({e.smtp_code}).") from e
    except (socket.timeout, TimeoutError) as e:
        raise RuntimeError(f"Timed out connecting to {s['smtp_host']}:{s['smtp_port']}.") from e
    except (OSError, smtplib.SMTPException) as e:
        raise RuntimeError(f"Could not send mail: {e}") from e


@app.get("/api/settings/mail")
def api_mail_get():
    return jsonify(get_mail_settings())


@app.put("/api/settings/mail")
def api_mail_put():
    b = request.get_json(silent=True) or {}
    host = str(b.get("smtp_host", "")).strip()
    from_email = str(b.get("from_email", "")).strip()
    if not host:
        return err("Enter the SMTP server address.")
    if not EMAIL_RE.match(from_email):
        return err("Enter a valid sender email address.")
    try:
        port = int(b.get("smtp_port") or 0)
        assert 1 <= port <= 65535
    except (ValueError, AssertionError):
        return err("Enter a valid SMTP port (for example 587).")
    security = b.get("smtp_security") if b.get("smtp_security") in ("starttls", "ssl", "none") else "starttls"
    app_url = str(b.get("app_url", "")).strip().rstrip("/")
    if app_url and not re.match(r"^https?://", app_url):
        return err("App address must start with http:// or https://")
    values = {"smtp_host": host, "smtp_port": str(port), "smtp_security": security,
              "smtp_user": str(b.get("smtp_user", "")).strip(), "from_email": from_email,
              "from_name": str(b.get("from_name", "")).strip(), "app_url": app_url}
    if b.get("smtp_pass"):
        values["smtp_pass"] = encrypt(str(b["smtp_pass"]))
    elif b.get("clear_pass"):
        values["smtp_pass"] = ""
    with db() as c:
        for k, v in values.items():
            c.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      ("mail." + k, v))
    return jsonify(get_mail_settings())


@app.post("/api/settings/mail/test")
def api_mail_test():
    to = str((request.get_json(silent=True) or {}).get("to", "")).strip()
    if not EMAIL_RE.match(to):
        return err("Enter a valid email address to send the test to.")
    try:
        send_mail(to, "Apex Backup Manager – test email",
                  "This is a test message from Apex Backup Manager.\n\nYour mail settings are working.")
    except RuntimeError as e:
        return err(str(e))
    return jsonify({"ok": True})


# --------------------------------------------------------- password resets
forgot_hits = {}  # ip -> [timestamps]


def app_base_url():
    url = get_mail_settings()["app_url"]
    return url or request.host_url.rstrip("/")


def create_reset_link(c, user):
    token = secrets.token_urlsafe(32)
    expires = (dt.datetime.now() + dt.timedelta(minutes=RESET_TTL_MINUTES)).replace(microsecond=0).isoformat(sep=" ")
    c.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL", (now_iso(), user["id"]))
    c.execute("INSERT INTO password_resets (user_id, token_hash, expires_at, created_at) VALUES (?,?,?,?)",
              (user["id"], hashlib.sha256(token.encode()).hexdigest(), expires, now_iso()))
    return f"{app_base_url()}/reset?token={token}"


def send_reset_mail(user, link):
    if not user["password_hash"]:
        return send_welcome_mail(user, link)
    text = (f"Hello {user['username']},\n\n"
            f"A password reset was requested for your Apex Backup Manager account.\n\n"
            f"Open this link to choose a new password (valid for {RESET_TTL_MINUTES} minutes, one use only):\n{link}\n\n"
            f"If you did not ask for this, ignore this email; your password stays the same.")
    html = f"""<div style="font-family:Segoe UI,Arial,sans-serif;max-width:520px;margin:auto;color:#0f1b33">
      <h2 style="color:#ef4444;margin:0 0 4px">Apex</h2><div style="color:#64748b;margin-bottom:22px">Backup Manager</div>
      <p>Hello <b>{user['username']}</b>,</p>
      <p>A password reset was requested for your account. Click the button to choose a new password.</p>
      <p style="margin:28px 0"><a href="{link}" style="background:#2563eb;color:#fff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:600">Reset password</a></p>
      <p style="color:#64748b;font-size:13px">This link works once and expires in {RESET_TTL_MINUTES} minutes.
      If you did not ask for this, ignore this email; your password stays the same.</p></div>"""
    send_mail(user["email"], "Reset your Apex Backup Manager password", text, html)


def lookup_reset(token):
    if not token:
        return None
    with db() as c:
        return c.execute("""SELECT r.id AS rid, r.expires_at, r.used_at, u.* FROM password_resets r
                            JOIN users u ON u.id = r.user_id WHERE r.token_hash=?""",
                         (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()


def send_welcome_mail(user, link):
    text = (f"Hello {user['username']},\n\n"
            f"Open this link to set the password for your Apex Backup Manager account "
            f"(valid for {RESET_TTL_MINUTES} minutes, one use only):\n{link}\n\n"
            f"Then sign in with your employee number ({user['username']}) and the new password.")
    html = f"""<div style="font-family:Segoe UI,Arial,sans-serif;max-width:520px;margin:auto;color:#0f1b33">
      <h2 style="color:#ef4444;margin:0 0 4px">Apex</h2><div style="color:#64748b;margin-bottom:22px">Backup Manager</div>
      <p>Hello <b>{user['username']}</b>,</p>
      <p>Click the button to set the password for your Apex Backup Manager account.</p>
      <p style="margin:28px 0"><a href="{link}" style="background:#2563eb;color:#fff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:600">Set my password</a></p>
      <p>Then sign in with your employee number <b>{user['username']}</b> and the new password.</p>
      <p style="color:#64748b;font-size:13px">This link works once and expires in {RESET_TTL_MINUTES} minutes.</p></div>"""
    send_mail(user["email"], "Set your Apex Backup Manager password", text, html)


# --------------------------------------------------------------------------- #
#  Backup alert emails
# --------------------------------------------------------------------------- #
ALERT_MODES = ("all", "fail", "off")       # all = success and failure
ENGINE_LABELS = {"mssql": "SQL Server", "mysql": "MySQL", "postgres": "PostgreSQL"}
EMAIL_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


def parse_emails(text):
    return [e for e in re.split(r"[,;\s]+", text or "") if e]


def db_server_facts(job):
    """Best effort: OS, host name, version and database sizes of the job's database server."""
    facts = {"os": "", "hostname": "", "version": "", "sizes": {}}
    t = job.get("db_type")
    if job.get("job_type") != "database" or t not in ENGINE_LABELS:
        return facts
    try:
        conn = connect_database(t, job["db_host"], job["db_port"], job["db_user"], job["db_pass"],
                                "master" if t == "mssql" else None, job.get("db_auth") or "sql")
    except Exception:  # noqa: BLE001
        return facts
    try:
        cur = conn.cursor()
        try:
            if t == "mssql":
                cur.execute("SELECT CAST(@@VERSION AS nvarchar(4000)), CAST(SERVERPROPERTY('MachineName') AS nvarchar(200))")
                ver, host = cur.fetchone()
                ver = ver or ""
                os_name = "Linux" if " on Linux" in ver else "Windows"
                ver = ver.splitlines()[0].split(" - ")[0].strip()
            elif t == "mysql":
                cur.execute("SELECT @@version, @@version_compile_os, @@hostname")
                v, comp, host = cur.fetchone()
                comp = (comp or "").lower()
                os_name = ("Windows" if comp.startswith("win") else
                           "macOS" if any(k in comp for k in ("osx", "darwin", "macos")) else "Linux" if comp else "")
                ver = f"MySQL {v}"
            else:
                cur.execute("SELECT version()")
                full = cur.fetchone()[0] or ""
                low = full.lower()
                os_name = ("Windows" if any(k in low for k in ("windows", "mingw", "visual c++", "msvc")) else
                           "Linux" if any(k in low for k in ("linux", "ubuntu", "debian", "red hat", "centos")) else "")
                ver, host = full.split(" on ")[0].strip(), ""
            facts.update(os=os_name, hostname=str(host or ""), version=ver[:160])
        except Exception:  # noqa: BLE001
            pass
        try:
            facts["sizes"] = {d["name"]: d["size_mb"] for d in list_databases(conn, t, include_system=True)}
        except Exception:  # noqa: BLE001
            pass
    finally:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
    return facts


def alert_recipients(job, status):
    """Owner of the job, plus administrators who follow every job (admin-made jobs go to every admin)."""
    with db() as c:
        users = c.execute("SELECT * FROM users").fetchall()
    out = []
    for u in users:
        mode = u["alert_on"] or "all"
        if mode == "off" or (mode == "fail" and status in ("success", "stopped")):
            continue
        owner = job.get("owner_id")
        if u["id"] == owner or (u["role"] == "admin" and (owner is None or u["alert_scope"] == "all")):
            out += parse_emails(u["alert_email"]) or parse_emails(u["email"])
    return list(dict.fromkeys(a.lower() for a in out if EMAIL_RE.match(a)))


def _fmt_mb(mb):
    return "—" if mb is None else fmt_size(int(mb * 1048576))


def _when(s):
    try:
        return dt.datetime.fromisoformat(s).strftime("%d %b %Y, %I:%M:%S %p")
    except (TypeError, ValueError):
        return s or "—"


def size_text(data, stored):
    """'1.51 GB (1,624,887,296 bytes), saved as a 133 MB ZIP'"""
    if not data:
        return "—"
    txt = f"{fmt_size(data)} ({data:,} bytes)"
    if stored and stored < data:
        txt += f", saved as a {fmt_size(stored)} ZIP"
    return txt


def build_alert(job, r, facts, test=False):
    """Return (subject, text, html) for one finished run."""
    from html import escape as h
    ok = r["status"] == "success"
    halted = r["status"] == "stopped"
    partial = not ok and not halted and bool(r.get("db_files"))
    state = ("Backup completed successfully" if ok else "Backup stopped by a user" if halted else
             "Backup partly failed" if partial else "Backup FAILED")
    color = "#16a34a" if ok else "#64748b" if halted else "#d97706" if partial else "#dc2626"
    is_db = job.get("job_type") == "database"
    try:
        took = dt.datetime.fromisoformat(r["finished"]) - dt.datetime.fromisoformat(r["started"])
        took = str(took).split(".")[0]
    except (TypeError, ValueError):
        took = "—"
    rows = [("Status", state), ("Backup job", job["name"])]
    if is_db:
        host = f"{job['db_host']}:{job['db_port'] or DEFAULT_PORTS.get(job['db_type'], '')}"
        rows += [("Backup server name", f"{facts['hostname']} ({host})" if facts.get("hostname") else host),
                 ("Server OS", facts.get("os") or "Unknown (server could not be reached)"),
                 ("Database type", facts.get("version") or ENGINE_LABELS.get(job["db_type"], job["db_type"])),
                 ("Database name", ", ".join(job["db_names"]))]
    else:
        rows += [("Source folder", job.get("source_path") or "—")]
    rows += [("Backup size", size_text(r.get("data") or r.get("size"), r.get("size"))),
             ("Backup date", _when(r["started"]).split(",")[0]),
             ("Started", _when(r["started"])), ("Finished", _when(r["finished"])), ("Duration", took),
             ("Run type", "Scheduled" if r.get("trigger") == "scheduled" else "Manual (Run now)"),
             ("Saved to", r.get("output") or "—"),
             ("Backup taken by", f"Apex on {socket.gethostname()}")]

    dbrows = []
    if is_db:
        failed = {f.split(":", 1)[0].strip() for f in r.get("failures") or []}
        for name in job["db_names"]:
            done = name in (r.get("db_files") or {}) and name not in failed
            dbrows.append((name, _fmt_mb(facts.get("sizes", {}).get(name)),
                           fmt_size(r["db_files"][name]) if name in (r.get("db_files") or {}) else "—",
                           "Completed" if done else "Stopped" if halted else "Failed"))

    prefix = "[Apex TEST] " if test else "[Apex] "
    subject = f"{prefix}{'✅' if ok else '⏹️' if halted else '⚠️' if partial else '❌'} {state}: {job['name']}"
    text = "\n".join(f"{k}: {v}" for k, v in rows)
    if dbrows:
        text += "\n\nDatabases:\n" + "\n".join(f"  {n} - data {d}, backup {b} - {s}" for n, d, b, s in dbrows)
    text += f"\n\nMessage:\n{r.get('message') or ''}"
    if test:
        text = "This is a TEST alert with sample values.\n\n" + text

    td = 'style="padding:8px 12px;border-bottom:1px solid #e5e7eb;vertical-align:top;word-break:break-word;overflow-wrap:anywhere"'
    th = 'style="padding:8px 12px;border-bottom:1px solid #e5e7eb;color:#64748b;text-align:left;font-weight:600;white-space:nowrap;vertical-align:top"'
    detail = "".join(f"<tr><th {th}>{h(k)}</th><td {td}>{h(str(v))}</td></tr>" for k, v in rows[1:])
    dbt = ""
    if dbrows:
        head = "".join(f"<th {th}>{x}</th>" for x in ("Database", "Data size on server", "Backup file size", "Result"))
        body = "".join(f"<tr><td {td}><b>{h(n)}</b></td><td {td}>{h(d)}</td><td {td}>{h(b)}</td>"
                       f"<td {td}><b style=\"color:{'#16a34a' if s == 'Completed' else '#dc2626'}\">{s}</b></td></tr>"
                       for n, d, b, s in dbrows)
        dbt = (f'<h3 style="margin:24px 0 8px;font-size:15px">Databases</h3>'
               f'<table style="border-collapse:collapse;width:100%;font-size:14px"><tr>{head}</tr>{body}</table>')
    html = f"""<div style="font-family:Segoe UI,Arial,sans-serif;max-width:640px;margin:auto;color:#0f1b33">
      <div style="font-size:22px;font-weight:700;color:#ef4444">Apex <span style="color:#64748b;font-size:14px;font-weight:400">Backup Manager</span></div>
      {'<p style="background:#fef3c7;padding:8px 12px;border-radius:8px">This is a <b>test alert</b> with sample values.</p>' if test else ''}
      <div style="margin:18px 0;padding:16px 18px;border-radius:12px;background:{color};color:#fff">
        <div style="font-size:19px;font-weight:700">{h(state)}</div>
        <div style="opacity:.9;margin-top:4px">{h(job['name'])} · {h(_when(r['finished']))}</div></div>
      <table style="border-collapse:collapse;width:100%;font-size:14px">{detail}</table>{dbt}
      <h3 style="margin:24px 0 8px;font-size:15px">Message</h3>
      <pre style="white-space:pre-wrap;background:#f1f5f9;padding:12px;border-radius:8px;font-size:13px;margin:0">{h(r.get('message') or '')}</pre>
      <p style="color:#94a3b8;font-size:12px;margin-top:22px">You get this because backup alerts are on for your Apex account.
      To change them, open Apex → Alert Emails.</p></div>"""
    return subject, text, html


def send_run_alerts(job, r):
    try:
        to = alert_recipients(job, r["status"])
        if not to or not get_mail_settings()["configured"]:
            return
        subject, text, html = build_alert(job, r, db_server_facts(job))
        for addr in to:
            try:
                send_mail(addr, subject, text, html)
            except Exception as e:  # noqa: BLE001
                print(f"  Alert email to {addr} failed: {e}")
    except Exception:  # noqa: BLE001
        traceback.print_exc()


@app.get("/api/alerts")
def api_alerts_get():
    with db() as c:
        u = c.execute("SELECT * FROM users WHERE id=?", (g.uid,)).fetchone()
    return jsonify({"alert_on": u["alert_on"] or "all", "alert_email": u["alert_email"] or "",
                    "alert_scope": u["alert_scope"] or "mine", "account_email": u["email"] or "",
                    "mail_configured": get_mail_settings()["configured"], "is_admin": g.admin})


@app.put("/api/alerts")
def api_alerts_put():
    b = request.get_json(silent=True) or {}
    mode = b.get("alert_on") if b.get("alert_on") in ALERT_MODES else "all"
    scope = b.get("alert_scope") if b.get("alert_scope") in ("mine", "all") else "mine"
    emails = parse_emails(str(b.get("alert_email", "")))
    bad = [e for e in emails if not EMAIL_RE.match(e)]
    if bad:
        return err(f"Not a valid email address: {bad[0]}")
    if len(emails) > 10:
        return err("Enter at most 10 email addresses.")
    with db() as c:
        u = c.execute("SELECT email FROM users WHERE id=?", (g.uid,)).fetchone()
        if mode != "off" and not emails and not (u["email"] or "").strip():
            return err("Enter an email address to send alerts to.")
        c.execute("UPDATE users SET alert_on=?, alert_email=?, alert_scope=? WHERE id=?",
                  (mode, ", ".join(emails), scope if g.admin else "mine", g.uid))
    return api_alerts_get()


@app.post("/api/alerts/test")
def api_alerts_test():
    with db() as c:
        u = c.execute("SELECT * FROM users WHERE id=?", (g.uid,)).fetchone()
    to = parse_emails(u["alert_email"]) or parse_emails(u["email"])
    if not to:
        return err("Save an alert email address first.")
    now = dt.datetime.now().replace(microsecond=0)
    job = {"name": "Sample PostgreSQL backup", "job_type": "database", "db_type": "postgres",
           "db_host": "192.168.1.10", "db_port": 5432, "db_names": ["sales", "inventory"]}
    r = {"status": "success", "started": (now - dt.timedelta(seconds=42)).isoformat(sep=" "), "finished": now.isoformat(sep=" "),
         "trigger": "scheduled", "size": 3_407_872, "output": r"\\fileserver\backups\Sample_PostgreSQL_backup_20261220_020000.zip",
         "db_files": {"sales": 2_621_440, "inventory": 786_432}, "failures": [],
         "message": "2 of 2 database(s) backed up:\nsales: sales.backup 2.5 MB (pg_dump.exe)\ninventory: inventory.backup 768.0 KB (pg_dump.exe)"}
    facts = {"os": "Linux", "hostname": "db-server-01", "version": "PostgreSQL 18.1 (Ubuntu 18.1-1)",
             "sizes": {"sales": 9.8, "inventory": 3.1}}
    subject, text, html = build_alert(job, r, facts, test=True)
    try:
        for addr in to:
            send_mail(addr, subject, text, html)
    except Exception as e:  # noqa: BLE001
        return err(str(e))
    return jsonify({"ok": True, "to": to})



@app.post("/api/auth/forgot")
def api_forgot():
    login = str((request.get_json(silent=True) or {}).get("login", "")).strip()
    if not login:
        return err("Enter your employee number.")
    ip = request.remote_addr or "?"
    now = dt.datetime.now().timestamp()
    with login_lock:
        hits = [t for t in forgot_hits.get(ip, []) if now - t < 900]
        if len(hits) >= 5:
            return err("Too many reset requests. Try again in a few minutes.", 429)
        forgot_hits[ip] = hits + [now]
    generic = {"ok": True, "message": "If that employee number is registered, a link to set your password has been "
                                      "sent to its email address. Check your inbox (and spam folder)."}
    if not get_mail_settings()["configured"]:
        return err("Password reset by email is not available yet: mail is not set up. Ask your administrator to reset your password.")
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE username=? OR (email<>'' AND lower(email)=lower(?))",
                         (login, login)).fetchone()
        if not user or not user["email"]:
            return jsonify(generic)
        link = create_reset_link(c, user)
    try:
        send_reset_mail(user, link)
    except RuntimeError:
        traceback.print_exc()
    return jsonify(generic)


@app.get("/api/auth/reset/check")
def api_reset_check():
    r = lookup_reset(request.args.get("token", ""))
    if not r or r["used_at"] or r["expires_at"] < now_iso():
        return err("This reset link is invalid or has expired. Request a new one from the sign-in page.", 410)
    return jsonify({"ok": True, "username": r["username"]})


@app.post("/api/auth/reset")
def api_reset():
    b = request.get_json(silent=True) or {}
    r = lookup_reset(str(b.get("token", "")))
    if not r or r["used_at"] or r["expires_at"] < now_iso():
        return err("This reset link is invalid or has expired. Request a new one from the sign-in page.", 410)
    new = str(b.get("password", ""))
    problem = password_problem(new)
    if problem:
        return err(problem)
    with db() as c:
        set_password(c, r["id"], new)
    with login_lock:
        login_failures.pop(request.remote_addr or "?", None)
    return jsonify({"ok": True, "username": r["username"]})


# ------------------------------------------------------------ self sign-up
try:
    from version import VERSION as APP_VERSION
except ImportError:  # pragma: no cover
    APP_VERSION = "0.0.0"
signup_hits = {}  # ip -> [timestamps]


def get_setting(key, default=""):
    with db() as c:
        row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def set_setting(key, value):
    with db() as c:
        c.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  (key, value))


def signup_enabled():
    return get_setting("auth.self_signup", "1") != "0"


@app.get("/api/auth/options")
def api_auth_options():
    return jsonify({"signup": signup_enabled(), "mail": get_mail_settings()["configured"], "version": APP_VERSION})


@app.post("/api/auth/register")
def api_register():
    """An employee creates their own account. Self-made accounts are always Operators."""
    if not signup_enabled():
        return err("Creating your own account is turned off. Ask your Apex administrator for an account.", 403)
    ip = request.remote_addr or "?"
    now = dt.datetime.now().timestamp()
    with login_lock:
        hits = [t for t in signup_hits.get(ip, []) if now - t < 900]
        if len(hits) >= 5:
            return err("Too many sign-up attempts from this computer. Try again in a few minutes.", 429)
        signup_hits[ip] = hits + [now]
    b = request.get_json(silent=True) or {}
    username = str(b.get("username", "")).strip()
    email = str(b.get("email", "")).strip()
    pw = str(b.get("password", ""))
    if not USERNAME_RE.match(username):
        return err("Enter your employee number (3–32 letters or numbers, e.g. en10140).")
    if not EMAIL_RE.match(email):
        return err("Enter your work email address. It is used if you ever forget your password.")
    problem = password_problem(pw)
    if problem:
        return err(problem)
    with db() as c:
        if c.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            return err("An account with this employee number already exists. Sign in, or use "
                       "\u201cForgot password?\u201d to set a new password.", 409)
        if c.execute("SELECT 1 FROM users WHERE lower(email)=lower(?)", (email,)).fetchone():
            return err("Another account already uses this email address.", 409)
        cur = c.execute("INSERT INTO users (username, email, password_hash, role, created_at, last_login_at, source) "
                        "VALUES (?,?,?,?,?,?,?)",
                        (username, email, generate_password_hash(pw), "operator", now_iso(), now_iso(), "signup"))
        user = c.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    session.clear()
    session["uid"], session["user"], session["ver"] = user["id"], user["username"], user["session_ver"] or 0
    session.permanent = True
    print(f"  self sign-up: {username} ({email}) from {ip}")
    return jsonify({"ok": True, "user": user["username"], "role": "operator"})


@app.get("/api/settings/signup")
def api_signup_get():
    return jsonify({"enabled": signup_enabled()})


@app.put("/api/settings/signup")
def api_signup_put():
    on = bool((request.get_json(silent=True) or {}).get("enabled"))
    set_setting("auth.self_signup", "1" if on else "0")
    return jsonify({"enabled": on})


# ----------------------------------------------------------------- updates
_ui_cache = [0.0, ""]


def ui_build():
    """Fingerprint of the web UI files: changes whenever the dashboard/UI is updated on the server."""
    if time.time() - _ui_cache[0] > 10:
        h = hashlib.sha256()
        for root, _, files in sorted(os.walk(app.static_folder)):
            for f in sorted(files):
                st = os.stat(os.path.join(root, f))
                h.update(f"{os.path.relpath(os.path.join(root, f), app.static_folder)}:{st.st_size}:{st.st_mtime_ns};".encode())
        _ui_cache[:] = [time.time(), h.hexdigest()[:16]]
    return _ui_cache[1]


def setup_file():
    """The installer team members update from: copied next to the server's program files by Setup."""
    p = os.environ.get("APEX_SETUP_FILE") or (
        os.path.join(os.path.dirname(sys.executable), "setup", "ApexBackup-Setup.exe") if FROZEN else "")
    return p if p and os.path.isfile(p) else None


@app.get("/api/version")
def api_version():
    return jsonify({"version": APP_VERSION, "ui": ui_build(), "setup_available": bool(setup_file())})


@app.get("/download/setup")
def download_setup():
    p = setup_file()
    if not p:
        return err("The installer is not available on this server.", 404)
    # the server address rides in the file name, so Setup can fill it in for the team member
    return send_file(p, as_attachment=True, download_name=f"ApexBackup-Setup-{team_address().replace(':', '-')}.exe",
                     max_age=0)


def team_address():
    """host:port team members use to reach this server (the LAN address when opened as localhost)."""
    host = request.host.split(":")[0]
    port = request.host.split(":")[1] if ":" in request.host else str(PORT)
    if host in ("localhost", "127.0.0.1", "::1"):
        host = lan_address()
    return f"{host}:{port}"


def lan_address():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s_:
            s_.connect(("10.255.255.255", 1))  # no packet is sent
            return s_.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())


@app.get("/api/users/team")
def api_users_team():
    """Admin dashboard: how to bring people in, and who joined recently."""
    team_url = f"http://{team_address()}"
    seen = get_setting("admin.users_seen_at", "")
    week_ago = (dt.datetime.now() - dt.timedelta(days=7)).replace(microsecond=0).isoformat(sep=" ")
    with db() as c:
        rows = c.execute("SELECT * FROM users ORDER BY created_at DESC, id DESC LIMIT 6").fetchall()
        new = c.execute("SELECT * FROM users WHERE source='signup' AND created_at>=? AND created_at>? "
                        "ORDER BY created_at DESC", (week_ago, seen)).fetchall()
        total = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    p = setup_file()
    return jsonify({"team_url": team_url, "version": APP_VERSION, "setup_available": bool(p),
                    "setup_mb": round(os.path.getsize(p) / 1048576, 1) if p else 0,
                    "signup": signup_enabled(), "total_users": total,
                    "recent": [user_public(r) for r in rows], "new_users": [user_public(r) for r in new]})


@app.post("/api/users/seen")
def api_users_seen():
    set_setting("admin.users_seen_at", now_iso())
    return jsonify({"ok": True})


# ------------------------------------------------------------------- users
@app.get("/api/users")
def api_users():
    with db() as c:
        rows = c.execute("SELECT * FROM users ORDER BY lower(username)").fetchall()
    return jsonify({"users": [user_public(r) for r in rows], "mail_configured": get_mail_settings()["configured"]})


def _user_fields(b, creating):
    email = str(b.get("email", "")).strip()
    role = b.get("role") if b.get("role") in ROLES else None
    if email and not EMAIL_RE.match(email):
        return None, "Enter a valid email address (or leave it blank)."
    if not role:
        return None, "Choose a role."
    out = {"email": email, "role": role}
    if creating:
        username = str(b.get("username", "")).strip()
        if not USERNAME_RE.match(username):
            return None, "Employee number must be 3–32 characters: letters, numbers, dot, dash or underscore."
        out["username"] = username
    return out, None


def _other_admins(c, user_id):
    return c.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND id<>?", (user_id,)).fetchone()[0]


@app.post("/api/users")
def api_user_create():
    b = request.get_json(silent=True) or {}
    f, problem = _user_fields(b, creating=True)
    if problem:
        return err(problem)
    pw = str(b.get("password", ""))
    mode = b.get("pw_mode") or ("link" if b.get("send_link") else "set")
    send_link = mode == "link"
    if mode == "self":
        # employee sets their own password via "Forgot password?" on the sign-in page
        if not f["email"]:
            return err("Enter the employee's email address: the set-password link is sent there.")
        pw = None
    elif send_link:
        if not f["email"]:
            return err("Enter an email address to send the set-password link to.")
        if not get_mail_settings()["configured"]:
            return err("Mail is not set up yet. Set a password instead, or fill in Mail Settings first.")
        pw = None  # no password until the user sets their own
    else:
        problem = password_problem(pw)
        if problem:
            return err(problem)
    with db() as c:
        if c.execute("SELECT 1 FROM users WHERE username=?", (f["username"],)).fetchone():
            return err("A user with that employee number already exists.")
        if f["email"] and c.execute("SELECT 1 FROM users WHERE lower(email)=lower(?)", (f["email"],)).fetchone():
            return err("Another user already has that email address.")
        cur = c.execute("INSERT INTO users (username, email, password_hash, role, created_at) VALUES (?,?,?,?,?)",
                        (f["username"], f["email"], generate_password_hash(pw) if pw else "", f["role"], now_iso()))
        user = c.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
        link = create_reset_link(c, user) if send_link else None
    if link:
        try:
            send_reset_mail(user, link)
        except RuntimeError as e:
            return jsonify({"user": user_public(user), "warning": f"User created, but the email failed: {e}"})
    return jsonify({"user": user_public(user)})


@app.put("/api/users/<int:user_id>")
def api_user_update(user_id):
    b = request.get_json(silent=True) or {}
    f, problem = _user_fields(b, creating=False)
    if problem:
        return err(problem)
    pw = str(b.get("password", ""))
    if pw:
        problem = password_problem(pw)
        if problem:
            return err(problem)
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not user:
            return err("User not found.", 404)
        if user["role"] == "admin" and f["role"] != "admin" and not _other_admins(c, user_id):
            return err("There must be at least one administrator.")
        if f["email"] and c.execute("SELECT 1 FROM users WHERE lower(email)=lower(?) AND id<>?",
                                    (f["email"], user_id)).fetchone():
            return err("Another user already has that email address.")
        c.execute("UPDATE users SET email=?, role=? WHERE id=?", (f["email"], f["role"], user_id))
        if pw:
            ver = set_password(c, user_id, pw)
            if user_id == session["uid"]:
                session["ver"] = ver
        user = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return jsonify({"user": user_public(user)})


@app.delete("/api/users/<int:user_id>")
def api_user_delete(user_id):
    if user_id == session["uid"]:
        return err("You cannot delete the account you are signed in with.")
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not user:
            return err("User not found.", 404)
        if user["role"] == "admin" and not _other_admins(c, user_id):
            return err("There must be at least one administrator.")
        c.execute("DELETE FROM password_resets WHERE user_id=?", (user_id,))
        c.execute("DELETE FROM users WHERE id=?", (user_id,))
    return jsonify({"ok": True})


@app.post("/api/users/<int:user_id>/send-reset")
def api_user_send_reset(user_id):
    with db() as c:
        user = c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not user:
            return err("User not found.", 404)
        if not user["email"]:
            return err("This user has no email address. Add one first.")
        if not get_mail_settings()["configured"]:
            return err("Mail is not set up yet. Fill in Mail Settings first.")
        link = create_reset_link(c, user)
    try:
        send_reset_mail(user, link)
    except RuntimeError as e:
        return err(str(e))
    return jsonify({"ok": True})


@app.get("/api/jobs")
def api_jobs():
    where, params = owner_filter()
    with db() as c:
        rows = c.execute(f"SELECT * FROM jobs WHERE {where} ORDER BY id DESC", params).fetchall()
        names = {r[0]: r[1] for r in c.execute("SELECT id, username FROM users")} if g.admin else {}
    out = [job_to_dict(r) for r in rows]
    for j in out:  # administrators see who each job belongs to
        oid = j.get("owner_id")
        j["owner"] = ("admin" if oid is None else names.get(oid, "deleted user")) if g.admin else None
    return jsonify(out)


@app.post("/api/jobs")
def api_create_job():
    return save_job(request.get_json(force=True))


@app.get("/api/jobs/<int:job_id>")
def api_get_job(job_id):
    j = my_job(job_id)
    return jsonify(j) if j else err("Job not found", 404)


@app.put("/api/jobs/<int:job_id>")
def api_update_job(job_id):
    if not my_job(job_id):
        return err("Job not found", 404)
    return save_job(request.get_json(force=True), job_id)


@app.delete("/api/jobs/<int:job_id>")
def api_delete_job(job_id):
    if not my_job(job_id):
        return err("Job not found", 404)
    sid = f"job-{job_id}"
    if scheduler.get_job(sid):
        scheduler.remove_job(sid)
    with db() as c:
        c.execute("DELETE FROM jobs WHERE id=?", (job_id,))
    return jsonify({"ok": True})


@app.post("/api/jobs/<int:job_id>/run")
def api_run_job(job_id):
    if not my_job(job_id):
        return err("Job not found", 404)
    with running_lock:
        if job_id in running_jobs:
            return err("This job is already running", 409)
    threading.Thread(target=run_job, args=(job_id, "manual"), daemon=True).start()
    return jsonify({"ok": True})


def _username():
    with db() as c:
        row = c.execute("SELECT username FROM users WHERE id=?", (g.uid,)).fetchone()
    return row["username"] if row else ""


@app.post("/api/jobs/<int:job_id>/stop")
def api_stop_job(job_id):
    if not my_job(job_id):
        return err("Job not found", 404)
    if not request_stop(job_id, _username()):
        return err("This backup is not running any more (it may have just finished)", 409)
    return jsonify({"ok": True})


@app.post("/api/jobs/stop-all")
def api_stop_all():
    """Stop every running backup the signed-in user can see (operators: only their own)."""
    with running_lock:
        ids = list(running_jobs)
    by, stopped = _username(), 0
    for jid in ids:
        if my_job(jid) and request_stop(jid, by):
            stopped += 1
    return jsonify({"ok": True, "stopped": stopped})


@app.post("/api/jobs/<int:job_id>/toggle")
def api_toggle_job(job_id):
    j = my_job(job_id)
    if not j:
        return err("Job not found", 404)
    with db() as c:
        c.execute("UPDATE jobs SET enabled=? WHERE id=?", (0 if j["enabled"] else 1, job_id))
    sync_schedule(job_id)
    return jsonify(get_job(job_id))


@app.get("/api/runs")
def api_runs():
    limit = min(int(request.args.get("limit", 200)), 1000)
    where, params = owner_filter()
    q = f"SELECT * FROM runs WHERE {where}"
    if request.args.get("job_id"):
        q += " AND job_id=?"
        params.append(int(request.args["job_id"]))
    q += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with db() as c:
        return jsonify([dict(r) for r in c.execute(q, params).fetchall()])


@app.delete("/api/runs")
def api_clear_runs():
    with db() as c:
        where, params = owner_filter()
        c.execute(f"DELETE FROM runs WHERE status != 'running' AND {where}", params)
    return jsonify({"ok": True})


@app.get("/api/stats")
def api_stats():
    w, p = owner_filter()
    day_ago = (dt.datetime.now() - dt.timedelta(days=1)).isoformat(sep=" ")
    with db() as c:
        jobs = c.execute(f"SELECT COUNT(*), SUM(job_type='files'), SUM(job_type='database'), SUM(enabled) FROM jobs "
                         f"WHERE {w}", p).fetchone()
        runs = c.execute(f"""SELECT SUM(status='success'), SUM(status='failed'), COALESCE(SUM(size_bytes),0)
                            FROM runs WHERE {w}""", p).fetchone()
        last24 = c.execute(f"SELECT COUNT(*) FROM runs WHERE started_at >= ? AND {w}", [day_ago, *p]).fetchone()[0]
        failed24 = c.execute(f"SELECT COUNT(*) FROM runs WHERE status='failed' AND started_at >= ? AND {w}",
                             [day_ago, *p]).fetchone()[0]
        last_ok = c.execute(f"SELECT MAX(finished_at) FROM runs WHERE status='success' AND {w}", p).fetchone()[0]
        mine = None if g.admin else {r[0] for r in c.execute(f"SELECT id FROM jobs WHERE {w}", p)}
    upcoming = []
    for sj in scheduler.get_jobs():
        if sj.next_run_time:
            j = get_job(int(sj.id.split("-")[1]))
            if j and (mine is None or j["id"] in mine):
                upcoming.append({"id": j["id"], "name": j["name"], "job_type": j["job_type"],
                                 "next_run": sj.next_run_time.strftime("%Y-%m-%d %H:%M:%S")})
    upcoming.sort(key=lambda x: x["next_run"])
    with running_lock:
        running = len(running_jobs if mine is None else running_jobs & mine)
    return jsonify({
        "total_jobs": jobs[0] or 0, "file_jobs": jobs[1] or 0, "db_jobs": jobs[2] or 0, "enabled_jobs": jobs[3] or 0,
        "success_runs": runs[0] or 0, "failed_runs": runs[1] or 0, "total_bytes": runs[2] or 0,
        "runs_24h": last24, "running": running, "upcoming": upcoming[:8],
        "failed_24h": failed24, "last_success_at": last_ok, "scheduler_running": scheduler.running,
        **(storage_summary() if g.admin else {}),
    })


_storage_cache = {"at": 0.0, "data": {}}


def _path_size(p):
    if os.path.isfile(p):
        return os.path.getsize(p)
    total = 0
    for root, _dirs, files in os.walk(p):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def storage_summary():
    """Bytes of backups still on disk, plus used/total space of the destination drives (cached 60 s)."""
    now = dt.datetime.now().timestamp()
    if now - _storage_cache["at"] < 60 and _storage_cache["data"]:
        return _storage_cache["data"]
    with db() as c:
        outputs = [r[0] for r in c.execute(
            "SELECT output_path FROM runs WHERE status='success' AND output_path<>'' ORDER BY id DESC LIMIT 1000")]
        dests = [r[0] for r in c.execute("SELECT DISTINCT dest_path FROM jobs WHERE dest_path<>''")]
    stored = 0
    for p in dict.fromkeys(outputs):
        try:
            if os.path.exists(p):
                stored += _path_size(p)
        except OSError:
            pass
    roots, used, total = {}, 0, 0
    for d in dests:
        drive = os.path.splitdrive(os.path.abspath(d))[0] or d
        if drive.lower() in roots:
            continue
        probe = d
        while probe and not os.path.exists(probe):
            parent = os.path.dirname(probe)
            probe = parent if parent != probe else ""
        if not probe:
            continue
        try:
            u = shutil.disk_usage(probe)
        except OSError:
            continue
        roots[drive.lower()] = True
        used += u.used
        total += u.total
    data = {"stored_bytes": stored, "disk_used": used, "disk_total": total, "disk_count": len(roots)}
    _storage_cache.update(at=now, data=data)
    return data


def _db_params(p):
    password = p.get("db_pass") or ""
    if not password and p.get("job_id"):
        stored = my_job(int(p["job_id"]), include_secrets=True)
        if stored:
            password = stored["db_pass"]
    if p.get("db_type") not in DEFAULT_PORTS:
        raise ValueError("Choose a database engine")
    if not p.get("db_host"):
        raise ValueError("Enter the database IP address / host")
    auth = "windows" if p.get("db_auth") == "windows" else "sql"
    return p["db_type"], p["db_host"].strip(), p.get("db_port"), (p.get("db_user") or "").strip(), password, auth


@app.post("/api/db/connect")
def api_db_connect():
    p = request.get_json(force=True)
    try:
        db_type, host, port, user, pwd, auth = _db_params(p)
        conn = connect_database(db_type, host, port, user, pwd, None, auth)
        try:
            dbs = list_databases(conn, db_type, bool(p.get("include_system")))
            server = mssql_server_info(conn) if db_type == "mssql" else {}
        finally:
            conn.close()
        if db_type != "mssql":
            tool = find_pg_dump() if db_type == "postgres" else find_tool("mysqldump")
            server = {"dump_tool":os.path.basename(tool) if tool else None}
        return jsonify({"ok": True, "databases": dbs, "server": server})
    except Exception as e:  # noqa: BLE001
        return err("Connection failed: " + friendly_db_error(e, p.get("db_host"), p.get("db_port") or DEFAULT_PORTS.get(p.get("db_type"), "")))


@app.post("/api/db/tables")
def api_db_tables():
    p = request.get_json(force=True)
    try:
        db_type, host, port, user, pwd, auth = _db_params(p)
        if not p.get("db_name"):
            raise ValueError("Choose a database")
        conn = connect_database(db_type, host, port, user, pwd, p["db_name"], auth)
        try:
            tables = list_tables(conn, db_type)
        finally:
            conn.close()
        return jsonify({"ok": True, "tables": tables})
    except Exception as e:  # noqa: BLE001
        return err("Could not load tables: " + friendly_db_error(e, p.get("db_host"), p.get("db_port")))


@app.get("/api/browse")
def api_browse():
    """Folder picker for the local machine (and reachable network shares)."""
    path = (request.args.get("path") or "").strip()
    if not path:
        if os.name == "nt":
            drives = [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]
            return jsonify({"path": "", "parent": None, "folders": [{"name": d, "path": d} for d in drives]})
        path = "/"
    path = os.path.normpath(path)
    if os.name == "nt" and re.fullmatch(r"[A-Za-z]:", path):
        path += "\\"
    if not os.path.isdir(path):
        return err(f"Folder not found or not accessible: {path}", 404)
    try:
        entries = sorted((e for e in os.scandir(path) if e.is_dir(follow_symlinks=False)
                          and not e.name.startswith(("$", "."))), key=lambda e: e.name.lower())
        folders = [{"name": e.name, "path": e.path} for e in entries]
    except PermissionError:
        return err(f"Access denied: {path}", 403)
    parent = os.path.dirname(path.rstrip("\\/"))
    if parent == path.rstrip("\\/") or (os.name == "nt" and re.fullmatch(r"[A-Za-z]:\\?", path)):
        parent = ""
    elif os.name == "nt" and re.fullmatch(r"[A-Za-z]:", parent):
        parent += "\\"
    return jsonify({"path": path, "parent": parent, "folders": folders})


@app.post("/api/browse/mkdir")
def api_mkdir():
    p = request.get_json(force=True)
    base, name = p.get("path") or "", (p.get("name") or "").strip()
    if not base or not name or re.search(r'[<>:"/\\|?*]', name):
        return err("Invalid folder name")
    target = os.path.join(base, name)
    try:
        os.makedirs(target, exist_ok=True)
    except OSError as e:
        return err(str(e))
    return jsonify({"ok": True, "path": target})


@app.get("/api/system")
def api_system():
    info = {"mssql_driver": None, "host": os.environ.get("COMPUTERNAME", "")}
    try:
        info["mssql_driver"] = mssql_driver()
    except Exception:  # noqa: BLE001
        pass
    return jsonify(info)


def start_scheduler():
    init_db()
    scheduler.start()
    with db() as c:
        ids = [r[0] for r in c.execute("SELECT id FROM jobs WHERE enabled=1").fetchall()]
    for jid in ids:
        try:
            sync_schedule(jid)
        except Exception:  # noqa: BLE001
            traceback.print_exc()


if __name__ == "__main__":
    start_scheduler()
    print(f"\n  Apex Backup Manager running at http://localhost:{PORT}\n")
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)
