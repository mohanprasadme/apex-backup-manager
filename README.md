# Apex Backup Manager

Backups of folders, network shares and databases (SQL Server, MySQL, PostgreSQL) for a team, with schedules,
users, alert emails and a desktop app for team members.

## How changes reach the server

```
you / Claude  ──push or merge to main──►  GitHub  ──►  runner on the Apex server
                                                       builds Setup.exe and reinstalls Apex (data kept)
```

- **Ask Claude on GitHub:** open an issue (or comment on one) and write `@claude` followed by what you want.
  Claude opens a pull request; merge it and the server updates by itself in about 10 minutes.
- **Watch a deploy:** repository → **Actions** → **Deploy Apex to server**. A red ✗ means the old version is still running.
- **Redeploy without a change:** Actions → Deploy Apex to server → **Run workflow**.

## Moving Apex to a new server (one time)

1. **On the old server**, exit Apex (tray icon → Exit), then pack the data:
   `powershell -ExecutionPolicy Bypass -File deploy\export-data.ps1 -OutFile D:\apex-data.zip`
   The zip holds saved passwords and their key: copy it by USB or a private share, never into GitHub.
2. **On GitHub**: Settings → Actions → Runners → **New self-hosted runner** → Windows. Copy the token after `--token`.
3. **On the new server**, signed in as the Windows user that will run Apex, open PowerShell **as administrator**
   in a copy of this repository's `deploy` folder and run:
   ```
   powershell -ExecutionPolicy Bypass -File setup-server.ps1 -RepoUrl https://github.com/<you>/apex-backup-manager -Token <token> -DataZip D:\apex-data.zip
   ```
4. On GitHub: Actions → **Deploy Apex to server** → **Run workflow**. When it is green, Apex runs on the new server.
5. In Apex on the new server: Mail Settings → update **App address** to the new server's address,
   then Share Apex → give team members the new installer (it carries the new address).
6. **Turn off Apex on the old server** (Settings → Apps → Apex Backup Manager → Uninstall), so scheduled
   backups do not run twice.

The new server also needs the database tools used for backups: PostgreSQL client (`pg_dump`),
MySQL client (`mysqldump`) and Microsoft ODBC Driver 18 for SQL Server.
Keep the Apex user signed in (lock the screen rather than signing out); the runner and Apex start at sign-in.

## Connecting Claude (one time)

1. Install the Claude GitHub app on this repository: https://github.com/apps/claude
2. Add **one** repository secret (Settings → Secrets and variables → Actions → New repository secret):
   - `CLAUDE_CODE_OAUTH_TOKEN`: run `claude setup-token` in a terminal (uses your Claude Pro/Max plan), or
   - `ANTHROPIC_API_KEY`: a key from console.anthropic.com (pay per use).
3. Test it: open an issue titled `@claude add a footer with the version number to the sign-in page`.

See `CLAUDE.md` for how the code is organised.
