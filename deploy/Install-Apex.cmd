@echo off
rem Double-click to install Apex on this PC as the signed-in user (asks for administrator rights once).
rem Copies the package to C:\apex-setup\package first, so it also works when started from a network share.
echo Copying the setup package to C:\apex-setup\package ...
robocopy "%~dp0." "C:\apex-setup\package" /E /NFL /NDL /NJH /NJS /NP >nul
if %ERRORLEVEL% GEQ 8 (
  echo Could not copy the package to C:\apex-setup\package
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\apex-setup\package\Install-Apex.ps1" -SourceDir "%~dp0."
