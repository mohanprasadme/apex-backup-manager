# PyInstaller spec – builds dist/ApexBackup/ApexBackup.exe (windowed, one folder)
import os
APP = os.path.abspath(os.path.join(SPECPATH, "..", "backup_app"))

a = Analysis(
    [os.path.join(APP, "launcher.py")],
    pathex=[APP],
    datas=[(os.path.join(APP, "static"), "static"), (os.path.join(APP, "apex.png"), ".")],
    hiddenimports=["app", "version", "waitress", "pystray._win32", "pyodbc", "pymysql", "psycopg2",
                   "apscheduler.triggers.cron", "apscheduler.triggers.date", "apscheduler.triggers.interval",
                   "apscheduler.executors.pool", "apscheduler.jobstores.memory",
                   "webview", "webview.platforms.edgechromium", "webview.platforms.winforms", "clr"],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ApexBackup",
          icon=os.path.join(APP, "apex.ico"), console=False, upx=False,
          version=os.path.join(SPECPATH, "version_info.txt"))
coll = COLLECT(exe, a.binaries, a.datas, name="ApexBackup", upx=False)
