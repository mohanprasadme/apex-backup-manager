<#
  One-click Apex server install, run from a setup package folder (made on the old server) that holds:
    apex-backup-manager-main\   the repository (deploy scripts)
    tools\msodbcsql18.msi       Microsoft ODBC Driver 18 for SQL Server (optional)
    tools\pgsql-bin\            PostgreSQL client programs incl. pg_dump.exe (optional)
    apex-data.zip               data from the old server, made by export-data.ps1 (optional)

  Start it with Install-Apex.cmd (double-click; it copies the package to C:\apex-setup\package first) while signed in as the Windows user that will run Apex.
  It asks for administrator rights once and for the GitHub runner token, then:
  installs the database tools, puts the data in place, registers the GitHub runner and starts it.
#>
param([string] $ForUser = "", [string] $SourceDir = "", [switch] $Elevated)
$ErrorActionPreference = "Stop"
$pkg = $PSScriptRoot
$repoUrl = "https://github.com/mohanprasadme/apex-backup-manager"
$me = "$env:USERDOMAIN\$env:USERNAME"

function Step($t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }

if (-not $Elevated) {
    # Re-start as administrator, remembering who is signed in: Apex must be set up for that user.
    Start-Process powershell.exe -Verb RunAs -ArgumentList @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"", "-Elevated", "-ForUser", "`"$me`"", "-SourceDir", "`"$SourceDir`"")
    return
}

try {
    Write-Host "Apex Backup Manager - server install" -ForegroundColor Green
    if ($ForUser -and $ForUser -ne $me) {
        throw "Administrator rights were given as $me, but you are signed in as $ForUser. " +
              "Apex would be set up for the wrong account. Make $ForUser an administrator of this PC " +
              "(or sign in as an administrator account that will run Apex), then run Install-Apex again."
    }
    Write-Host "Setting up Apex for $me"

    # 1) Local copy of the setup files
    Step "Copying setup files to C:\apex-setup"
    $local = "C:\apex-setup"
    New-Item -ItemType Directory -Force $local | Out-Null
    Copy-Item "$pkg\apex-backup-manager-main" $local -Recurse -Force
    Get-ChildItem $local -Recurse -File | Unblock-File
    Write-Host "  Done"

    # 2) Database tools
    Step "Database tools"
    $odbc = Get-ItemProperty "HKLM:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Drivers" -ErrorAction SilentlyContinue
    if ($odbc -and $odbc."ODBC Driver 18 for SQL Server") {
        Write-Host "  ODBC Driver 18 for SQL Server: already installed"
    } elseif (Test-Path "$pkg\tools\msodbcsql18.msi") {
        Write-Host "  Installing ODBC Driver 18 for SQL Server..."
        $p = Start-Process msiexec.exe -Wait -PassThru -ArgumentList @(
            "/i", "`"$pkg\tools\msodbcsql18.msi`"", "/qn", "/norestart", "IACCEPTMSODBCSQLLICENSETERMS=YES")
        if ($p.ExitCode -notin 0, 3010) { throw "ODBC Driver install failed (msiexec exit $($p.ExitCode))" }
        Write-Host "  ODBC Driver 18 for SQL Server: installed"
    } else { Write-Host "  ODBC Driver 18 not in the package: SQL Server jobs need it" -ForegroundColor Yellow }

    if (Get-ChildItem "C:\Program Files\PostgreSQL\*\bin\pg_dump.exe" -ErrorAction SilentlyContinue) {
        Write-Host "  pg_dump: already installed"
    } elseif (Test-Path "$pkg\tools\pgsql-bin\pg_dump.exe") {
        $pgDir = "C:\Program Files\PostgreSQL\18\bin"
        New-Item -ItemType Directory -Force $pgDir | Out-Null
        Copy-Item "$pkg\tools\pgsql-bin\*" $pgDir -Recurse -Force
        Write-Host "  pg_dump: copied to $pgDir"
    } else { Write-Host "  pg_dump not in the package: PostgreSQL jobs will use the slower built-in export" -ForegroundColor Yellow }

    # 3) Data from the old server
    $dataZip = ""
    if (Test-Path "$pkg\apex-data.zip") {
        $dataZip = "$local\apex-data.zip"
        Copy-Item "$pkg\apex-data.zip" $dataZip -Force
        Step "Data from the old server found"
    } else {
        Step "No apex-data.zip in the package"
        $ans = Read-Host "  Continue WITHOUT your old jobs and users (a fresh, empty Apex)? Type YES to continue"
        if ($ans -ne "YES") { throw "Stopped. Ask for apex-data.zip to be copied into the package, then run Install-Apex again." }
    }

    # 4) GitHub runner token
    Step "GitHub runner token"
    Write-Host "  On GitHub: $repoUrl/settings/actions/runners/new?arch=x64&os=win"
    Write-Host "  Copy the code after --token (valid for 1 hour) and paste it here."
    $token = (Read-Host "  Token").Trim()
    if ($token -match "--token\s+(\S+)") { $token = $Matches[1] }
    if (-not $token) { throw "No token given." }

    # 5) Firewall, data import, runner (the deploy script does the rest)
    Step "Firewall, data and GitHub runner"
    $setup = "$local\apex-backup-manager-main\deploy\setup-server.ps1"
    if ($dataZip) { & $setup -RepoUrl $repoUrl -Token $token -DataZip $dataZip }
    else { & $setup -RepoUrl $repoUrl -Token $token }

    # 6) The data package holds secrets: remove every copy
    if ($dataZip) {
        Remove-Item $dataZip -Force -ErrorAction SilentlyContinue
        Remove-Item "$pkg\apex-data.zip" -Force -ErrorAction SilentlyContinue
        if ($SourceDir) { Remove-Item (Join-Path $SourceDir "apex-data.zip") -Force -ErrorAction SilentlyContinue }
        Write-Host "  Removed apex-data.zip copies (the data is now in place)"
    }

    Write-Host ""
    Write-Host "ALL DONE on this PC." -ForegroundColor Green
    Write-Host "Last step: on GitHub open Actions -> 'Deploy Apex to server' -> Run workflow."
    Write-Host "Apex opens on this PC about 10-15 minutes later."
} catch {
    Write-Host ""
    Write-Host "STOPPED: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Take a photo or screenshot of this window and send it to Claude."
}
Write-Host ""
Read-Host "Press Enter to close"
