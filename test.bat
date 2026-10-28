@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Test-Offline.ps1"
set "TestExit=%errorlevel%"
if /i not "%~1"=="--ci" pause
exit /b %TestExit%
