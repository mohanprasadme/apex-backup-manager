<#
  Packs this PC's Apex data (jobs, users, alert settings, backup logs, mail settings and the
  encryption key for saved passwords) into one zip, to move Apex to another server.

    powershell -ExecutionPolicy Bypass -File export-data.ps1 -OutFile D:\apex-data.zip

  The zip contains secrets: copy it straight to the new server (USB stick or a private share),
  NEVER put it in GitHub, and delete it once the new server is running.
  Close Apex first (tray icon -> Exit) so the database is not being written while it is copied.
#>
param([string] $OutFile = (Join-Path ([Environment]::GetFolderPath("Desktop")) "apex-data.zip"))
$ErrorActionPreference = "Stop"
$data = Join-Path $env:LOCALAPPDATA "Apex Backup Manager\data"
if (-not (Test-Path "$data\backup_manager.db")) { throw "No Apex data found in $data" }
if (Get-Process ApexBackup -ErrorAction SilentlyContinue) {
    throw "Apex is still running. Exit it from the tray icon first, then run this again."
}
$tmp = Join-Path $env:TEMP ("apex-export-" + [guid]::NewGuid())
New-Item -ItemType Directory $tmp | Out-Null
foreach ($f in "backup_manager.db", "secret.key", "session.key") {
    if (Test-Path "$data\$f") { Copy-Item "$data\$f" $tmp }
}
if (Test-Path $OutFile) { Remove-Item $OutFile }
Compress-Archive -Path "$tmp\*" -DestinationPath $OutFile
Remove-Item $tmp -Recurse -Force
Write-Host "Saved $OutFile ($([math]::Round((Get-Item $OutFile).Length / 1KB)) KB). Keep it private."
