<#
  Puts an Apex data package (made by export-data.ps1) in place on this server.
  Run it as the Windows user that runs Apex. Any existing data here is kept in a dated backup folder.

    powershell -ExecutionPolicy Bypass -File import-data.ps1 -DataZip C:\path\apex-data.zip
#>
param([Parameter(Mandatory)] [string] $DataZip)
$ErrorActionPreference = "Stop"
if (-not (Test-Path $DataZip)) { throw "File not found: $DataZip" }
$data = Join-Path $env:LOCALAPPDATA "Apex Backup Manager\data"
$running = Get-Process ApexBackup -ErrorAction SilentlyContinue
if ($running) { throw "Apex is running on this server. Exit it from the tray icon first." }
if (Test-Path "$data\backup_manager.db") {
    $keep = "$data-before-import-" + (Get-Date -Format "yyyyMMdd-HHmmss")
    Copy-Item $data $keep -Recurse
    Write-Host "  Existing data kept in $keep"
}
New-Item -ItemType Directory -Force $data | Out-Null
Expand-Archive $DataZip -DestinationPath $data -Force
foreach ($f in "backup_manager.db", "secret.key") {
    if (-not (Test-Path "$data\$f")) { throw "$f is missing from the package" }
}
Write-Host "  Apex data imported into $data"
