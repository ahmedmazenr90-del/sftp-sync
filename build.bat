@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (echo Install Python 3.12 x64 with the Windows Python launcher. & exit /b 1)
if not exist .venv py -3.12 -m venv .venv
if errorlevel 1 exit /b 1
.venv\Scripts\python -m pip install -r requirements-build.txt
if errorlevel 1 exit /b 1
.venv\Scripts\python -m pytest -q
if errorlevel 1 exit /b 1
.venv\Scripts\python -m PyInstaller --noconfirm --clean --onedir --name SftpSync --hidden-import win32timezone --hidden-import servicemanager --hidden-import win32serviceutil --hidden-import win32crypt main.py
if errorlevel 1 exit /b 1
echo Built dist\SftpSync\SftpSync.exe
