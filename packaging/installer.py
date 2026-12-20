"""Apex Backup Manager – Windows installer / uninstaller (per-user, no admin rights needed).

  ApexBackup-Setup.exe              interactive install / upgrade
  ApexBackup-Setup.exe --silent --server               install as the team's shared server
  ApexBackup-Setup.exe --silent --client <server-url>   install on a team member's PC
  uninstall.exe --uninstall         remove (registered in Settings > Apps)
"""
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import winreg
import zipfile

APP = "Apex Backup Manager"
try:
    from version import VERSION  # backup_app/version.py, bundled at build time
except ImportError:  # pragma: no cover
    VERSION = "0.0.0"
PUBLISHER = "Apex"
EXE = "ApexBackup.exe"
REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\ApexBackupManager"
LOCAL = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
APPDATA = os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")
INSTALL_DIR = os.path.join(LOCAL, "Programs", APP)
DATA_ROOT = os.path.join(LOCAL, APP)
START_MENU = os.path.join(APPDATA, r"Microsoft\Windows\Start Menu\Programs")
STARTUP = os.path.join(START_MENU, "Startup")
CONFIG = os.path.join(DATA_ROOT, "config.json")
PORT = 8002
FW_RULE = "Apex Backup Manager"
NO_WINDOW = 0x08000000
RES = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
# Two editions are built from this file:
#   full   (app.zip + the client installer)  -> server, or any PC
#   client (client.zip only, ~4x smaller)     -> team members' PCs; this is what the server hands out
CLIENT_ONLY = not os.path.exists(os.path.join(RES, "app.zip"))
PAYLOAD = os.path.join(RES, "client.zip" if CLIENT_ONLY else "app.zip")
CLIENT_SETUP = os.path.join(RES, "ApexBackup-Client-Setup.exe")

MB_OK, MB_YESNO, MB_INFO, MB_QUESTION, MB_ERROR, MB_WARN = 0x0, 0x4, 0x40, 0x20, 0x10, 0x30
IDYES = 6


def box(text, flags=MB_INFO, title=f"{APP} Setup"):
    return ctypes.windll.user32.MessageBoxW(None, text, title, flags | 0x10000)


def ask(text, default_no=False):
    return box(text, MB_YESNO | MB_QUESTION | (0x100 if default_no else 0)) == IDYES


def ask3(text):
    """Yes / No / Cancel -> 'yes' | 'no' | None"""
    r = box(text, 0x3 | MB_QUESTION)
    return {6: "yes", 7: "no"}.get(r)


def input_box(prompt, default=""):
    q = lambda t: t.replace("'", "''")  # noqa: E731
    ps = ("Add-Type -AssemblyName Microsoft.VisualBasic;"
          f"[Microsoft.VisualBasic.Interaction]::InputBox('{q(prompt)}','{q(APP)} Setup','{q(default)}')")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                       capture_output=True, text=True, creationflags=NO_WINDOW)
    return r.stdout.strip()


def normalize_url(u):
    u = (u or "").strip().rstrip("/")
    if u and "://" not in u:
        u = "http://" + u
    if u and u.count(":") == 1:
        u += f":{PORT}"
    return u


def reachable(url):
    try:
        with urllib.request.urlopen(url + "/login", timeout=4) as r:
            return b"Apex" in r.read(4000)
    except Exception:  # noqa: BLE001
        return False


def read_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_config(cfg):
    os.makedirs(DATA_ROOT, exist_ok=True)
    merged = {"mode": "local", "host": "127.0.0.1", "port": PORT, "server_url": ""}
    merged.update(read_config())
    merged.update(cfg)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2)


def firewall(add, port=PORT):
    """Open/close the inbound port. Needs admin, so Windows shows its own UAC prompt."""
    cmd = f'/c netsh advfirewall firewall delete rule name="{FW_RULE}" >nul'
    if add:
        cmd += (f' & netsh advfirewall firewall add rule name="{FW_RULE}" dir=in action=allow '
                f'protocol=TCP localport={port} profile=private,domain')
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", cmd, None, 0)
    return r > 32


def lan_ip():
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "this-pc-ip"


def address_from_filename():
    """The server names the download ApexBackup-Setup-<host>-<port>.exe, so we can fill the address in."""
    m = re.search(r"ApexBackup-Setup-(.+)-(\d+)(?:\s*\(\d+\))?\.exe$", os.path.basename(sys.executable), re.I)
    return normalize_url(f"{m.group(1)}:{m.group(2)}") if m else ""


def ask_server_url(url):
    while True:
        url = normalize_url(input_box("Apex server address (your administrator can see it under Share Apex),\n"
                                      "for example  http://192.168.1.157:8002", url))
        if not url:
            return None
        if reachable(url) or ask(f"Could not reach an Apex server at\n{url}\n\n"
                                 "Use this address anyway? (Choose No to type it again.)", default_no=True):
            return url


def choose_client(silent):
    """Team-member edition: always a client. Returns ("client", url) | None."""
    prev = read_config()
    if "--client" in sys.argv:
        i = sys.argv.index("--client")
        url = normalize_url(sys.argv[i + 1] if i + 1 < len(sys.argv) else "")
    else:
        url = normalize_url(prev.get("server_url")) or address_from_filename()
    if silent:
        return ("client", url) if url else None
    if url and reachable(url) and ask(f"Connect to the Apex server at\n    {url}\n\n(Choose No to enter a different address.)"):
        return "client", url
    url = ask_server_url(url)
    return ("client", url) if url else None


def choose_mode(silent):
    """Returns ("server", None) | ("client", url) | None (cancelled)."""
    if CLIENT_ONLY:
        return choose_client(silent)
    if "--server" in sys.argv:
        return "server", None
    if "--client" in sys.argv:
        i = sys.argv.index("--client")
        url = normalize_url(sys.argv[i + 1] if i + 1 < len(sys.argv) else "")
        return ("client", url) if url else None
    prev = read_config()
    if silent:
        return prev.get("mode", "server"), prev.get("server_url")
    if prev.get("mode") in ("server", "client"):
        kind = "the shared SERVER" if prev["mode"] == "server" else f"a team member's PC (server: {prev.get('server_url')})"
        if ask(f"This PC is currently set up as {kind}.\n\nKeep that setup?"):
            return prev["mode"], prev.get("server_url")
    a = ask3("How will this computer use Apex Backup Manager?\n\n"
             "YES  =  This is the SERVER.\n"
             "        It stores the team's shared database (jobs, users, logs) and runs the scheduled backups.\n"
             "        Install it on ONE always-on PC or server only.\n\n"
             "NO  =  This is a TEAM MEMBER's PC.\n"
             "        It connects to the server, so everyone sees and manages the same jobs.")
    if a == "yes":
        return "server", None
    if a != "no":
        return None
    url = ask_server_url(prev.get("server_url", ""))
    return ("client", url) if url else None


def desktop_dir():
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)  # CSIDL_DESKTOPDIRECTORY
    return buf.value or os.path.join(os.path.expanduser("~"), "Desktop")


def make_shortcut(lnk, target, args="", desc=APP):
    os.makedirs(os.path.dirname(lnk), exist_ok=True)
    q = lambda s: s.replace("'", "''")  # noqa: E731
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{q(lnk)}');"
          f"$s.TargetPath='{q(target)}';$s.Arguments='{q(args)}';$s.WorkingDirectory='{q(os.path.dirname(target))}';"
          f"$s.IconLocation='{q(target)},0';$s.Description='{q(desc)}';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                   creationflags=NO_WINDOW, check=True, capture_output=True)


def _ours_ps(action):
    """PowerShell over ApexBackup.exe processes started from THIS install folder only."""
    q = INSTALL_DIR.replace("'", "''")
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                           f"Get-Process ApexBackup -ErrorAction SilentlyContinue | "
                           f"Where-Object {{ $_.Path -and $_.Path.StartsWith('{q}\\', 'OrdinalIgnoreCase') }} | {action}"],
                          creationflags=NO_WINDOW, capture_output=True, text=True)


def stop_running():
    _ours_ps("Stop-Process -Force")
    time.sleep(1.5)


def is_running():
    return bool(_ours_ps("Select-Object -ExpandProperty Id").stdout.strip())


def shortcuts():
    return [os.path.join(desktop_dir(), f"{APP}.lnk"), os.path.join(START_MENU, f"{APP}.lnk"),
            os.path.join(STARTUP, f"{APP}.lnk")]


def dir_size_kb(path):
    return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(path) for f in fs) // 1024


# ------------------------------------------------------------------ install
def install(silent=False):
    existing = os.path.exists(os.path.join(INSTALL_DIR, EXE))
    if CLIENT_ONLY and existing and read_config().get("mode", "local") != "client":
        # never swap the server's program for the team-member edition (the server would stop working)
        if not silent:
            box("This is the team member's Setup. This PC runs the Apex server, so it was not changed.\n\n"
                "To update the server, run the full ApexBackup-Setup.exe from your Apex release folder.", MB_WARN)
        sys.exit(2)
    if not silent:
        intro = (f"{'Update' if existing else 'Install'} {APP} {VERSION} on this computer?\n\n"
                 f"Install folder:\n{INSTALL_DIR}\n\n"
                 "A desktop shortcut and a Start menu entry will be created.\n"
                 "No administrator rights are needed.")
        if existing:
            intro += "\n\nYour existing jobs, users and settings are kept."
        if not ask(intro):
            return
    choice = choose_mode(silent)
    if not choice:
        return
    mode, server_url = choice
    if mode == "client":
        autostart = False  # nothing runs locally on a team member's PC
    elif silent:
        autostart = True
    else:
        autostart = ask("Start the Apex server automatically when you sign in to Windows?\n\n"
                        "Strongly recommended: team members can only connect, and scheduled backups only run, "
                        "while the server is running. It runs quietly in the system tray.")

    if is_running():
        if not silent and not ask("Apex Backup Manager is running. Close it to continue the installation?"):
            return
        stop_running()

    try:
        # replace program files; user data lives in %LOCALAPPDATA%\Apex Backup Manager and is untouched
        if os.path.isdir(INSTALL_DIR):
            for name in os.listdir(INSTALL_DIR):
                p = os.path.join(INSTALL_DIR, name)
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        os.makedirs(INSTALL_DIR, exist_ok=True)
        with zipfile.ZipFile(PAYLOAD) as z:
            z.extractall(INSTALL_DIR)
        uninst = os.path.join(INSTALL_DIR, "uninstall.exe")
        shutil.copy2(sys.executable, uninst)
        if mode == "server":
            # team members' PCs download this copy when they press Update
            os.makedirs(os.path.join(INSTALL_DIR, "setup"), exist_ok=True)
            # team members' PCs get the small team-member edition (falls back to this full Setup)
            shutil.copy2(CLIENT_SETUP if os.path.exists(CLIENT_SETUP) else sys.executable,
                         os.path.join(INSTALL_DIR, "setup", "ApexBackup-Setup.exe"))

        target = os.path.join(INSTALL_DIR, EXE)
        make_shortcut(os.path.join(desktop_dir(), f"{APP}.lnk"), target)
        make_shortcut(os.path.join(START_MENU, f"{APP}.lnk"), target)
        startup_lnk = os.path.join(STARTUP, f"{APP}.lnk")
        if autostart:
            make_shortcut(startup_lnk, target, "--no-browser", f"{APP} (background)")
        elif os.path.exists(startup_lnk):
            os.remove(startup_lnk)

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            for name, val in (("DisplayName", APP), ("DisplayVersion", VERSION), ("Publisher", PUBLISHER),
                              ("DisplayIcon", f"{target},0"), ("InstallLocation", INSTALL_DIR),
                              ("UninstallString", f'"{uninst}" --uninstall'),
                              ("QuietUninstallString", f'"{uninst}" --uninstall --silent')):
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
            winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, dir_size_kb(INSTALL_DIR))
            winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
        if mode == "server":
            write_config({"mode": "server", "host": "0.0.0.0"})
        else:
            write_config({"mode": "client", "server_url": server_url})
    except Exception as e:  # noqa: BLE001
        if not silent:
            box(f"Installation failed:\n\n{e}", MB_ERROR)
        sys.exit(1)

    if silent and "--launch" in sys.argv:  # in-app update: reopen Apex
        subprocess.Popen([os.path.join(INSTALL_DIR, EXE)], cwd=INSTALL_DIR, close_fds=True)
    if mode == "server":
        port = int(read_config().get("port", PORT))
        fw_ok = "--no-firewall" in sys.argv or firewall(True, port)  # silent IT installs run elevated
        if not silent:
            team = f"http://{lan_ip()}:{port}"
            done = (f"{APP} {VERSION} is installed as the TEAM SERVER.\n\n"
                    f"Team members connect to:\n    {team}\n"
                    "(give them this address when they install Apex; it is also in the tray menu).\n\n")
            if not fw_ok:
                done += ("The firewall was NOT opened (administrator approval was declined), so other PCs cannot "
                         "connect yet. Re-run Setup and approve the Windows prompt, or ask IT to allow TCP port "
                         f"{port}.\n\n")
            done += ("First sign-in: admin / Admin@123  (change it straight away).\n"
                     "Then add your team under Administration \u2192 Users.\n\nOpen Apex now?")
            if ask(done):
                subprocess.Popen([os.path.join(INSTALL_DIR, EXE)], cwd=INSTALL_DIR, close_fds=True)
        return

    if silent:
        return
    if ask(f"{APP} {VERSION} is installed.\n\n"
           f"It connects to the team server at\n    {server_url}\n\n"
           "Next: create your account with your employee number and choose your own password "
           "(or sign in, if you already have one).\n\n"
           "Open Apex Backup Manager now?"):
        subprocess.Popen([os.path.join(INSTALL_DIR, EXE), "--welcome"], cwd=INSTALL_DIR, close_fds=True)


# ---------------------------------------------------------------- uninstall
def uninstall(silent=False):
    if not silent and not ask(f"Remove {APP} from this computer?"):
        return
    wipe_data = False
    if not silent and os.path.isdir(DATA_ROOT):
        wipe_data = ask("Also delete the Apex data stored on THIS PC (on the server: the team's backup jobs, "
                        "users, mail settings and logs)?\n\n"
                        "Choose No to keep it for a later re-install.\n"
                        "Backup files already written to your destination folders are never deleted.",
                        default_no=True)
    was_server = read_config().get("mode") == "server"
    stop_running()
    if was_server and not silent and "--no-firewall" not in sys.argv:
        firewall(False)
    for lnk in shortcuts():
        try:
            os.remove(lnk)
        except FileNotFoundError:
            pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG_KEY)
    except FileNotFoundError:
        pass
    if wipe_data:
        shutil.rmtree(DATA_ROOT, ignore_errors=True)
    # this uninstall.exe lives in INSTALL_DIR: remove the folder after we exit
    subprocess.Popen(f'cmd /c ping -n 3 127.0.0.1 >nul & rmdir /s /q "{INSTALL_DIR}"',
                     creationflags=NO_WINDOW, cwd=tempfile.gettempdir(), close_fds=True)
    if not silent:
        box(f"{APP} has been removed." + ("" if wipe_data else f"\n\nYour data was kept in:\n{DATA_ROOT}"))


if __name__ == "__main__":
    silent = "--silent" in sys.argv
    if "--uninstall" in sys.argv:
        uninstall(silent)
    else:
        install(silent)
