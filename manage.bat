@echo off
setlocal
if not exist "%ProgramFiles%\SftpSync\SftpSync.exe" (
    echo SFTP Sync is not installed. Run setup.bat first.
    pause
    exit /b 1
)
"%ProgramFiles%\SftpSync\SftpSync.exe" --ui
if errorlevel 1 pause
