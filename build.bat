@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Build.ps1"
set "BuildExit=%errorlevel%"
if not "%BuildExit%"=="0" echo Build failed. Read logs\build-latest.log. Keep the full runtime folder beside build.bat.
if /i not "%~1"=="--ci" pause
exit /b %BuildExit%
