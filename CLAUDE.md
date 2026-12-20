# Apex Backup Manager

Windows backup web app for a team: folder / network-share backups and full database backups
(SQL Server, MySQL, PostgreSQL), schedules, users, alert emails. One PC is the team server; team members run
a small client that opens the server's page in a desktop window.

## Layout
- `backup_app/app.py`: the whole server: Flask + waitress, APScheduler, SQLite, Fernet-encrypted secrets, all `/api/*` routes.
- `backup_app/static/`: the single-page UI (`index.html`, `app.js`, `style.css`) and the sign-in page (`login.*`).
- `backup_app/launcher.py`: desktop window (pywebview) and tray icon; `version.py` holds `VERSION`.
- `packaging/`: PyInstaller specs, `installer.py` (Setup.exe), `build.ps1` (builds both installers into `release/`).
- `deploy/`: one-time server setup and data move scripts. `.github/workflows/deploy.yml` installs on the server.

## Rules
- Never commit app data: `*.db`, `secret.key`, `session.key`, `data/`, `release/`. They hold users and saved database passwords.
- Roles: `admin` sees everything; `operator` sees only their own jobs and runs (`owner_filter`, `my_job`, `can_see`). Keep new endpoints scoped the same way.
- Database schema changes go in `init_db()` as `ALTER TABLE ... ADD COLUMN` migrations: existing servers upgrade in place.
- Bump `VERSION` in `backup_app/version.py` only when the team-member client must be reinstalled (launcher/installer changes).
  UI and server changes reach clients automatically.
- Pages with forms must not be redrawn by the 4-second auto refresh in `app.js` (see `ADMIN_ROUTES, "alerts"`).

## Checking a change
- `python -m py_compile backup_app/app.py packaging/installer.py`
- Run locally against a throwaway data folder, never the real one:
  `APEX_DATA_DIR=<empty temp dir> BACKUP_APP_PORT=8020 python backup_app/app.py` (a new data folder starts with the default admin account from `DEFAULT_ADMIN_USER` / `DEFAULT_ADMIN_PASS`).
- Windows-only parts (pywebview, PyInstaller build, ODBC) cannot run on Linux CI; keep Python syntax-checkable there.

## Deploying
Merging to `main` runs "Deploy Apex to server" on the self-hosted runner (label `apex-server`) on the Apex server:
it builds the installers and runs `ApexBackup-Setup.exe --silent --server --no-firewall --launch`, which keeps the data.
