# Rebuilds release\ApexBackup-Setup.exe.  Run:  powershell -ExecutionPolicy Bypass -File packaging\build.ps1
# Needs: python -m pip install pyinstaller waitress pystray pillow  (+ the app's requirements.txt)
$ErrorActionPreference = "Stop"
$ver = (Select-String -Path "$PSScriptRoot\..\backup_app\version.py" -Pattern 'VERSION = "(.+)"').Matches[0].Groups[1].Value
$v4 = ($ver.Split(".") + @("0","0","0"))[0..3] -join ", "
(Get-Content "$PSScriptRoot\version_info.txt") -replace "\(\d+, \d+, \d+, \d+\)", "($v4)" -replace "'\d+\.\d+\.\d+'\)", "'$ver')" | Set-Content "$PSScriptRoot\version_info.txt" -Encoding utf8
Write-Host "Building Apex $ver"
$pkg = $PSScriptRoot
$root = Split-Path $pkg -Parent
$b = Join-Path $env:TEMP "apex_build"          # short path: avoids Windows 260-char path limit
Remove-Item $b -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory $b | Out-Null

# 1) team-member (client) edition: just the window onto the server -> small download
python -m PyInstaller --noconfirm --clean --log-level WARN --distpath "$b\dist" --workpath "$b\cwork" "$pkg\ApexClient.spec"
New-Item -ItemType Directory "$b\c" | Out-Null
Compress-Archive -Path "$b\dist\ApexClient\*" -DestinationPath "$b\c\client.zip" -CompressionLevel Optimal
(Get-Content "$pkg\version_info.txt") -replace "'Apex Backup Manager'\)", "'Apex Backup Manager Setup (team member)')" `
    -replace "ApexBackup.exe", "ApexBackup-Setup.exe" | Set-Content "$b\cversion_info.txt" -Encoding utf8
python -m PyInstaller --noconfirm --clean --log-level WARN --onefile --windowed --name ApexBackup-Client-Setup `
    --icon "$root\backup_app\apex.ico" --version-file "$b\cversion_info.txt" --add-data "$b\c\client.zip;." `
    --paths "$root\backup_app" --hidden-import version --exclude-module tkinter --exclude-module ssl --exclude-module _ssl `
    --exclude-module _hashlib --exclude-module lzma --exclude-module _lzma --exclude-module bz2 --exclude-module _bz2 `
    --exclude-module decimal --exclude-module _decimal --exclude-module unittest --exclude-module pydoc `
    --distpath "$b\setup" --workpath "$b\cswork" --specpath $b "$pkg\installer.py"

# 2) full edition (server or any PC); carries the client Setup so the server can hand it out
python -m PyInstaller --noconfirm --clean --log-level WARN --distpath "$b\dist" --workpath "$b\work" "$pkg\ApexBackup.spec"
Compress-Archive -Path "$b\dist\ApexBackup\*" -DestinationPath "$b\app.zip" -CompressionLevel Optimal

(Get-Content "$pkg\version_info.txt") -replace "'Apex Backup Manager'\)", "'Apex Backup Manager Setup')" `
    -replace "ApexBackup.exe", "ApexBackup-Setup.exe" | Set-Content "$b\version_info.txt" -Encoding utf8
python -m PyInstaller --noconfirm --clean --log-level WARN --onefile --windowed --name ApexBackup-Setup `
    --icon "$root\backup_app\apex.ico" --version-file "$b\version_info.txt" --add-data "$b\app.zip;." `
    --add-data "$b\setup\ApexBackup-Client-Setup.exe;." `
    --paths "$root\backup_app" --hidden-import version --exclude-module tkinter --distpath "$b\setup" --workpath "$b\swork" --specpath $b "$pkg\installer.py"

New-Item -ItemType Directory "$root\release" -Force | Out-Null
Copy-Item "$b\setup\ApexBackup-Setup.exe", "$b\setup\ApexBackup-Client-Setup.exe" "$root\release\" -Force
Get-ChildItem "$root\release\*.exe" | ForEach-Object { Write-Host ("Built: {0}  {1:N1} MB" -f $_.Name, ($_.Length / 1MB)) }
