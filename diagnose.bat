@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Diagnose.ps1"
set "DiagExit=%errorlevel%"
pause
exit /b %DiagExit%
