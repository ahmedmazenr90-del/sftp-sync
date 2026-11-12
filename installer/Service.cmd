@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Windows Server 2012 R2 service setup without PowerShell. Run by elevated Inno Setup.
set "ACTION=%~1"
set "INSTALL=%~2"
set "STATE=%~3"
set "LOG=%TEMP%\SftpSync-install-error.log"
if /I "%ACTION%"=="Prepare" goto Prepare
if /I "%ACTION%"=="Configure" goto Configure
if /I "%ACTION%"=="Verify" goto Verify
if /I "%ACTION%"=="Remove" goto Remove
if /I "%ACTION%"=="Resume" goto Resume
goto Fail

:Prepare
> "%STATE%" echo Stopped
sc.exe query SftpSync >nul 2>&1
if errorlevel 1 exit /b 0
sc.exe query SftpSync | findstr /C:"RUNNING" >nul
if not errorlevel 1 > "%STATE%" echo Running
call :StopWorker
exit /b %errorlevel%

:Configure
if not exist "%INSTALL%\SftpSync.Service.exe" goto Fail
if not exist "%INSTALL%\runtime\python313.dll" goto Fail
icacls.exe "%INSTALL%" /inheritance:r /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-32-545:(OI)(CI)RX" >nul
if errorlevel 1 goto Fail
sc.exe query SftpSync >nul 2>&1
if errorlevel 1 (
  sc.exe create SftpSync binPath= "\"%INSTALL%\SftpSync.Service.exe\"" start= auto obj= "NT AUTHORITY\LocalService" DisplayName= "SFTP Sync Service"
) else (
  call :StopWorker
  if errorlevel 1 goto Fail
  rem Reconfigure only the executable path; preserve the configured service identity.
  sc.exe config SftpSync binPath= "\"%INSTALL%\SftpSync.Service.exe\""
)
if errorlevel 1 goto Fail
sc.exe config SftpSync start= delayed-auto >nul
if errorlevel 1 goto Fail
sc.exe sidtype SftpSync unrestricted >nul
if errorlevel 1 goto Fail
set "DATA=%ProgramData%\SftpSync"
for %%D in ("%DATA%" "%DATA%\logs" "%DATA%\keys" "%DATA%\Transfers\Incoming" "%DATA%\Transfers\Outgoing" "%DATA%\Transfers\Backup") do (
  if not exist "%%~D" mkdir "%%~D"
  if errorlevel 1 goto Fail
)
icacls.exe "%DATA%" /inheritance:r /grant:r "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" "NT SERVICE\SftpSync:(OI)(CI)M" >nul
if errorlevel 1 goto Fail
sc.exe failure SftpSync reset= 86400 actions= restart/10000/restart/30000/restart/60000 >nul
if errorlevel 1 goto Fail
sc.exe failureflag SftpSync 1 >nul
if errorlevel 1 goto Fail
"%INSTALL%\SftpSync.Service.exe" --self-test
if errorlevel 1 goto Fail
sc.exe start SftpSync >nul
if errorlevel 1 goto Fail
call :WaitRunning
if errorlevel 1 goto Fail
> "%DATA%\installed.json" echo {"version":"0.3.11","installer":"native-legacy"}
exit /b 0

:Verify
"%INSTALL%\SftpSync.Service.exe" --self-test
if errorlevel 1 goto Fail
call :WaitRunning
exit /b %errorlevel%

:Remove
sc.exe query SftpSync >nul 2>&1
if errorlevel 1 exit /b 0
call :StopWorker
if errorlevel 1 goto Fail
sc.exe delete SftpSync
if errorlevel 1 goto Fail
if exist "%ProgramData%\SftpSync\installed.json" del /q "%ProgramData%\SftpSync\installed.json"
exit /b 0

:Resume
sc.exe query SftpSync >nul 2>&1
if errorlevel 1 exit /b 0
sc.exe start SftpSync >nul
exit /b %errorlevel%

:StopWorker
sc.exe query SftpSync | findstr /C:"STOPPED" >nul
if not errorlevel 1 exit /b 0
sc.exe stop SftpSync >nul 2>&1
for /L %%N in (1,1,60) do (
  sc.exe query SftpSync | findstr /C:"STOPPED" >nul
  if not errorlevel 1 exit /b 0
  ping -n 2 127.0.0.1 >nul
)
exit /b 1

:WaitRunning
for /L %%N in (1,1,45) do (
  sc.exe query SftpSync | findstr /C:"RUNNING" >nul
  if not errorlevel 1 exit /b 0
  ping -n 2 127.0.0.1 >nul
)
exit /b 1

:Fail
> "%LOG%" echo Legacy native service setup failed during %ACTION%. Check permissions, application self-test and Windows System service events.
exit /b 1
