"""Apex Backup Manager – desktop launcher.

Starts the web app in the background, shows a tray icon and opens the browser.
Flags:  --no-browser   start silently in the tray (used for "Start with Windows")
"""
import ctypes
import json
import os
import shutil
import tempfile
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser

APP_NAME = "Apex Backup Manager"
try:
    from version import VERSION
except ImportError:  # pragma: no cover
    VERSION = "0.0.0"
FROZEN = getattr(sys, "frozen", False)
RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
ROOT = os.environ.get("APEX_HOME") or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), APP_NAME)
DATA_DIR = os.path.join(ROOT, "data")
LOG_DIR = os.path.join(ROOT, "logs")
CONFIG = os.path.join(ROOT, "config.json")
RUNFILE = os.path.join(ROOT, "running.json")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.environ.setdefault("APEX_DATA_DIR", DATA_DIR)

# windowed .exe has no console: send output to a log file
if FROZEN or sys.stdout is None:
    _log = open(os.path.join(LOG_DIR, "apex.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log
print(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} starting {APP_NAME} =====")

# never flash a console window for pg_dump / mysqldump / net use
if os.name == "nt":
    _Popen = subprocess.Popen

    class _QuietPopen(_Popen):
        def __init__(self, *a, **kw):
            kw["creationflags"] = kw.get("creationflags", 0) | 0x08000000  # CREATE_NO_WINDOW
            super().__init__(*a, **kw)
    subprocess.Popen = _QuietPopen


def msgbox(text, title=APP_NAME, flags=0x40):
    if os.name == "nt":
        return ctypes.windll.user32.MessageBoxW(None, text, title, flags | 0x10000)  # MB_SETFOREGROUND
    print(text)


def load_config():
    # mode: "local"  = private app on this PC (default)
    #       "server" = holds the team's shared database, runs the backups, reachable on the network
    #       "client" = team member's PC: just opens the shared server (server_url), no local database
    cfg = {"mode": "local", "host": "127.0.0.1", "port": 8002, "server_url": ""}
    try:
        with open(CONFIG, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except (OSError, ValueError):
        traceback.print_exc()
    return cfg


def port_free(host, port):
    # Windows lets 127.0.0.1:N bind even when 0.0.0.0:N is taken, so also check nobody answers there
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as c:
        c.settimeout(0.5)
        if c.connect_ex(("127.0.0.1", port)) == 0:
            return False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", socket.SO_REUSEADDR), 1)
        try:
            s.bind(("0.0.0.0" if host == "0.0.0.0" else "127.0.0.1", port))
            return True
        except OSError:
            return False


def save_config(cfg):
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no packet is sent; just picks the LAN interface
            return s.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())


def normalize_url(u):
    u = (u or "").strip().rstrip("/")
    if u and "://" not in u:
        u = "http://" + u
    if u and u.count(":") == 1:  # no port given
        u += ":8002"
    return u


def input_box(prompt, default=""):
    q = lambda t: t.replace("'", "''")  # noqa: E731
    ps = ("Add-Type -AssemblyName Microsoft.VisualBasic;"
          f"[Microsoft.VisualBasic.Interaction]::InputBox('{q(prompt)}','{q(APP_NAME)}','{q(default)}')")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                       capture_output=True, text=True)
    return r.stdout.strip()


def client_url(cfg):
    """Team member's PC: find the shared server (asking for its address if needed). None = give up."""
    url = normalize_url(cfg.get("server_url"))
    while True:
        if url and is_apex(url):
            return url
        msg = (f"Cannot reach the Apex server at\n{url}\n\nCheck that the server PC is switched on, Apex is "
               "running on it, and you are on the office network / VPN.\n\nChange the server address?"
               if url else "No Apex server address is set.\n\nSet it now?")
        if msgbox(msg, flags=0x04 | 0x30) != 6:
            return None
        new = normalize_url(input_box("Apex server address (for example http://192.168.1.157:8002):", url))
        if not new:
            return None
        url = cfg["server_url"] = new
        save_config(cfg)


def is_apex(url):
    try:
        with urllib.request.urlopen(url + "/login", timeout=2) as r:
            return b"Apex" in r.read(4000)
    except Exception:  # noqa: BLE001
        return False


SHOW_EVENT = "Local\\ApexBackupManager_ShowWindow"


class DesktopApi:
    """Functions the Apex page can call inside the desktop window (window.pywebview.api.*)."""

    def __init__(self, mode, server_url=""):
        self._mode, self._server = mode, server_url.rstrip("/")
        self._busy = False

    def info(self):
        return {"version": VERSION, "mode": self._mode}

    def update(self):
        """Team member's PC: download the installer from the server, run it silently, reopen Apex."""
        if self._mode != "client" or not self._server:
            return {"error": "Updates are installed on the server by running the new Setup there."}
        if self._busy:
            return {"ok": True}
        self._busy = True
        try:
            dest = os.path.join(tempfile.gettempdir(), f"ApexBackup-Setup-{int(time.time())}.exe")
            with urllib.request.urlopen(self._server + "/download/setup", timeout=120) as r, open(dest, "wb") as f:
                shutil.copyfileobj(r, f)
            with open(dest, "rb") as f:
                if f.read(2) != b"MZ":
                    raise RuntimeError("the server did not send a valid installer")
            print(f"update: downloaded {os.path.getsize(dest)} bytes, running installer")
            # The installer closes this app itself once it really starts installing, then reopens it.
            # If security software refuses to run it, the app simply stays open (see update_status).
            self._proc = subprocess.Popen([dest, "--silent", "--launch"], close_fds=True,
                                          creationflags=0x00000008 | 0x00000200)  # DETACHED | NEW_PROCESS_GROUP
            return {"ok": True}
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._busy = False
            return {"error": f"The update could not be downloaded: {e}"}

    def update_status(self):
        p = getattr(self, "_proc", None)
        if p is None or p.poll() is None:
            return {"running": p is not None}
        self._busy = False
        if p.returncode == 0:
            return {"done": True}
        code = p.returncode & 0xFFFFFFFF
        print(f"update installer ended with {code:#x} while the app was still open")
        return {"blocked": True, "error": "Windows or this PC's security software did not let the update install "
                                          f"(code {code:#x}). Click Download to get the installer in your web browser "
                                          "and run it; your settings are kept."}

    def reveal_setup(self):
        """Server PC: open Explorer with the installer selected, ready to share."""
        p = os.path.join(os.path.dirname(sys.executable), "setup", "ApexBackup-Setup.exe")
        if not (FROZEN and os.path.isfile(p)):
            return {"error": "The installer file is only available in the installed server app."}
        subprocess.Popen(["explorer", "/select,", p])
        return {"ok": True}

    def download(self):
        """Fallback: let the browser download the installer (the normal, user-approved way)."""
        if self._server:
            webbrowser.open(self._server + "/download/setup")
        return {"ok": True}


class Window:
    """The Apex desktop window (Edge WebView2 via pywebview). Falls back to the browser if unavailable."""

    def __init__(self, url, close_hides, api=None):
        self.url, self.close_hides, self.win, self.quitting, self.api = url, close_hides, None, False, api

    def show(self):
        if self.win is None:
            webbrowser.open(self.url)
            return
        try:
            self.win.restore()
            self.win.show()
            self.win.on_top = True
            self.win.on_top = False
        except Exception:  # noqa: BLE001
            traceback.print_exc()

    def quit(self):
        self.quitting = True
        if self.win is not None:
            self.win.destroy()

    def run(self, hidden=False):
        """Blocks on the main thread until the window is closed / quit. Returns False if no WebView2."""
        try:
            import webview
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            return False

        def on_closing():
            if self.close_hides and not self.quitting:
                self.win.hide()
                return False  # cancel the close; the server keeps running in the tray
            return True

        self.win = webview.create_window(APP_NAME, self.url, width=1440, height=900, min_size=(1024, 640),
                                         hidden=hidden, text_select=True, zoomable=True, js_api=self.api)
        self.win.events.closing += on_closing
        webview.settings["ALLOW_DOWNLOADS"] = True  # "Download Setup.exe" on the dashboard
        try:
            webview.start(gui="edgechromium", private_mode=False, storage_path=os.path.join(ROOT, "webview"))
            return True
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            self.win = None
            return False


def watch_show_requests(window):
    """A second launch of ApexBackup.exe signals this event instead of starting again."""
    k32 = ctypes.windll.kernel32
    evt = k32.CreateEventW(None, False, False, SHOW_EVENT)
    while True:
        k32.WaitForSingleObject(evt, 0xFFFFFFFF)
        window.show()


def main():
    background = "--no-browser" in sys.argv  # started by Windows at sign-in: no window

    # ---- single instance: a second launch just brings the existing window forward
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\ApexBackupManager_SingleInstance")
    if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        if not background:
            evt = ctypes.windll.kernel32.OpenEventW(0x0002, False, SHOW_EVENT)  # EVENT_MODIFY_STATE
            if evt:
                ctypes.windll.kernel32.SetEvent(evt)
        return
    _keep = mutex  # noqa: F841  (held for the life of the process)

    cfg = load_config()

    # ---- team member's PC: only a window onto the shared server
    if cfg.get("mode") == "client":
        url = client_url(cfg)
        if not url:
            return
        first = url + ("/login#register" if "--welcome" in sys.argv else "")
        win = Window(first, close_hides=False, api=DesktopApi("client", url))
        threading.Thread(target=watch_show_requests, args=(win,), daemon=True).start()
        if not win.run():
            webbrowser.open(url)
        os._exit(0)

    server = cfg.get("mode") == "server"
    host, port = ("0.0.0.0" if server else cfg["host"]), int(cfg["port"])
    if not port_free(host, port) and server:
        msgbox(f"Port {port} is already in use on this PC, so the Apex server cannot start.\n\n"
               f"Team members connect to this port. Close the program using it, or change \"port\" in:\n"
               f"{CONFIG}\n(and give team members the new address).", flags=0x10)
        return
    if not port_free(host, port):
        alt = next((p for p in range(port + 1, port + 50) if port_free(host, p)), None)
        if not alt:
            msgbox(f"Port {port} is in use and no free port was found nearby.\n\nChange \"port\" in:\n{CONFIG}",
                   flags=0x10)
            return
        print(f"port {port} busy, using {alt}")
        port = alt
    url = f"http://localhost:{port}"
    team_url = f"http://{lan_ip()}:{port}" if server else url

    # ---- start the web app
    os.environ["BACKUP_APP_HOST"], os.environ["BACKUP_APP_PORT"] = host, str(port)
    try:
        import app as apex  # noqa: E402  (after env + stdout are set up)
        apex.start_scheduler()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        msgbox(f"{APP_NAME} could not start.\n\nDetails are in:\n{os.path.join(LOG_DIR, 'apex.log')}", flags=0x10)
        return

    from waitress import serve

    def run_server():
        try:
            serve(apex.app, host=host, port=port, threads=12, ident=None)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            msgbox(f"The web server stopped unexpectedly.\n\nSee {os.path.join(LOG_DIR, 'apex.log')}", flags=0x10)
            os._exit(1)

    threading.Thread(target=run_server, daemon=True, name="web").start()
    for _ in range(100):
        if is_apex(url):
            break
        time.sleep(0.1)
    with open(RUNFILE, "w", encoding="utf-8") as f:
        json.dump({"url": url, "pid": os.getpid()}, f)
    print(f"listening on {host}:{port}  ({team_url}, mode={cfg.get('mode')})")

    win = Window(url, close_hides=True, api=DesktopApi(cfg.get("mode", "local")))  # close -> keeps running in tray
    threading.Thread(target=watch_show_requests, args=(win,), daemon=True).start()

    # ---- tray icon
    import pystray
    from PIL import Image

    def quit_app(icon, item):
        if msgbox("Quit Apex Backup Manager?\n\nScheduled backups will not run while it is closed"
                  + (", and team members cannot connect." if server else "."), flags=0x04 | 0x20) != 6:
            return
        icon.stop()
        win.quit()

    menu = pystray.Menu(
        pystray.MenuItem("Open Apex Backup Manager", lambda i, it: win.show(), default=True),
        pystray.MenuItem("Open in web browser", lambda i, it: webbrowser.open(url)),
        pystray.MenuItem(f"Team address: {team_url}" if server else f"Address: {url}", None, enabled=False),
        pystray.MenuItem("Open data folder", lambda i, it: os.startfile(ROOT)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", quit_app),
    )
    icon = pystray.Icon("apex", Image.open(os.path.join(RES_DIR, "apex.png")),
                        f"{APP_NAME} – {'server' if server else 'running'}", menu)
    icon.run_detached()

    if not win.run(hidden=background):
        # no WebView2 runtime: use the browser and keep running from the tray
        if not background:
            webbrowser.open(url)
        while not win.quitting:
            time.sleep(0.5)

    print("quitting")
    try:
        icon.stop()
    except Exception:  # noqa: BLE001
        pass
    try:
        apex.scheduler.shutdown(wait=False)
        os.remove(RUNFILE)
    except Exception:  # noqa: BLE001
        pass
    os._exit(0)


if __name__ == "__main__":
    main()
