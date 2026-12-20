<#
  One-time setup of a new Apex server (Windows).

  Run it ON THE NEW SERVER, signed in as the Windows user that should run Apex,
  in PowerShell opened with "Run as administrator":

    powershell -ExecutionPolicy Bypass -File setup-server.ps1 `
        -RepoUrl https://github.com/<you>/apex-backup-manager `
        -Token <registration token> `
        -DataZip C:\path\apex-data.zip         # optional: your jobs, users and logs from the old server

  Get the token on GitHub: repository -> Settings -> Actions -> Runners -> New self-hosted runner -> Windows.
  It is the value after "--token" in the commands shown there (valid for one hour).

  What it does:
    1. Opens TCP port 8002 in Windows Firewall so team members can reach Apex.
    2. Puts your Apex data in place (if -DataZip is given).
    3. Downloads the official GitHub Actions runner to C:\actions-runner and registers it with the label "apex-server".
    4. Starts the runner hidden every time this user signs in (Apex needs a signed-in desktop session).
  After this, run "Deploy Apex to server" once from the repository's Actions tab, or push a change to main.
#>
param(
    [Parameter(Mandatory)] [string] $RepoUrl,
    [Parameter(Mandatory)] [string] $Token,
    [string] $DataZip = "",
    [string] $RunnerDir = "C:\actions-runner",
    [int] $Port = 8002
)
$ErrorActionPreference = "Stop"
$me = "$env:USERDOMAIN\$env:USERNAME"
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) { throw "Open PowerShell with 'Run as administrator' (needed once, for the firewall rule)." }
Write-Host "Setting up Apex server for $me" -ForegroundColor Cyan

# 1) Firewall
if (-not (Get-NetFirewallRule -DisplayName "Apex Backup Manager" -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName "Apex Backup Manager" -Direction Inbound -Protocol TCP -LocalPort $Port `
        -Action Allow -Profile Domain, Private | Out-Null
    Write-Host "  Firewall: port $Port opened (Domain and Private networks)"
} else { Write-Host "  Firewall: rule already exists" }

# 2) Data from the old server
if ($DataZip) {
    & (Join-Path $PSScriptRoot "import-data.ps1") -DataZip $DataZip
}

# 3) GitHub Actions runner
New-Item -ItemType Directory -Force $RunnerDir | Out-Null
Set-Location $RunnerDir
if (-not (Test-Path "$RunnerDir\config.cmd")) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $rel = Invoke-RestMethod "https://api.github.com/repos/actions/runner/releases/latest" -Headers @{ "User-Agent" = "apex-setup" }
    $asset = $rel.assets | Where-Object { $_.name -like "actions-runner-win-x64-*.zip" } | Select-Object -First 1
    Write-Host "  Downloading GitHub runner $($rel.tag_name)..."
    Invoke-WebRequest $asset.browser_download_url -OutFile "$RunnerDir\runner.zip" -UseBasicParsing
    Expand-Archive "$RunnerDir\runner.zip" -DestinationPath $RunnerDir -Force
    Remove-Item "$RunnerDir\runner.zip"
}
& "$RunnerDir\config.cmd" --unattended --url $RepoUrl --token $Token --name "apex-$env:COMPUTERNAME" `
    --labels apex-server --work _work --replace
if ($LASTEXITCODE) { throw "Runner registration failed (is the token still valid? It expires after one hour)." }

# 4) Start the runner hidden at sign-in, as this user, in the desktop session (so Apex's window can open)
$task = "GitHub runner (Apex)"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -Command `"& '$RunnerDir\run.cmd'`"" -WorkingDirectory $RunnerDir
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $me
$principal = New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName $task
Write-Host "  Runner registered as apex-$env:COMPUTERNAME and started (scheduled task '$task')"

Write-Host ""
Write-Host "Done. Next:" -ForegroundColor Green
Write-Host "  1. On GitHub, open Actions -> 'Deploy Apex to server' -> Run workflow (first install takes ~10 minutes)."
Write-Host "  2. Keep this user signed in on the server (lock the screen instead of signing out)."
Write-Host "  3. Install the database tools Apex uses for backups if they are not here yet:"
Write-Host "     PostgreSQL client (pg_dump), MySQL client (mysqldump), Microsoft ODBC Driver 18 for SQL Server."
