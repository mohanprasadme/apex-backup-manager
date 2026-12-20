# PyInstaller spec – team member (client) build: only the desktop window onto the shared server.
# No web server, database drivers, scheduler or encryption: those run on the server PC only.
import os
APP = os.path.abspath(os.path.join(SPECPATH, "..", "backup_app"))

a = Analysis(
    [os.path.join(APP, "launcher.py")],
    pathex=[APP],
    datas=[],
    hiddenimports=["version", "webview", "webview.platforms.edgechromium", "webview.platforms.winforms", "clr"],
    excludes=["app", "flask", "werkzeug", "jinja2", "waitress", "pystray", "PIL", "cryptography", "pyodbc",
              "pymysql", "psycopg2", "apscheduler", "tzlocal", "tzdata", "sqlite3", "_sqlite3",
              "lzma", "_lzma", "bz2", "_bz2", "decimal", "_decimal", "unittest", "pydoc", "xmlrpc",
              "tkinter", "matplotlib", "numpy", "pandas", "IPython", "pytest", "setuptools", "pkg_resources"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ApexBackup",
          icon=os.path.join(APP, "apex.ico"), console=False, upx=False,
          version=os.path.join(SPECPATH, "version_info.txt"))
coll = COLLECT(exe, a.binaries, a.datas, name="ApexClient", upx=False)
