@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Setup.ps1"
set "SetupExit=%errorlevel%"
if /i not "%~1"=="--ci" pause
exit /b %SetupExit%
