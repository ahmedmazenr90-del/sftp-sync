#Requires -RunAsAdministrator
[CmdletBinding()]
param([string]$InstallDir="$env:ProgramFiles\SftpSync")
$ErrorActionPreference='Stop'
$Source=Join-Path $PSScriptRoot '..\dist\SftpSync'
if (!(Test-Path "$Source\SftpSync.exe")) { throw 'Build first: run build.bat on Windows.' }
if (Get-Service SftpSync -ErrorAction SilentlyContinue) { throw 'Service exists. Use Upgrade.ps1.' }
New-Item -ItemType Directory -Force $InstallDir | Out-Null
Copy-Item "$Source\*" $InstallDir -Recurse -Force
# Restrict executable directory before registering the service.
& icacls.exe $InstallDir /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' | Out-Null
if ($LASTEXITCODE) { throw 'Executable ACL failed' }
& sc.exe create SftpSync binPath= "`"$InstallDir\SftpSync.exe`"" start= delayed-auto obj= 'NT AUTHORITY\LocalService' DisplayName= 'SFTP Sync Service'
if ($LASTEXITCODE) { throw 'Service registration failed' }
& sc.exe sidtype SftpSync unrestricted
if ($LASTEXITCODE) { throw 'Service SID configuration failed' }
$Data="$env:ProgramData\SftpSync"
New-Item -ItemType Directory -Force $Data | Out-Null
& icacls.exe $Data /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' 'NT SERVICE\SftpSync:(OI)(CI)M'
if ($LASTEXITCODE) { throw 'Data ACL failed' }
& sc.exe failure SftpSync reset= 86400 actions= restart/10000/restart/30000/restart/60000
if ($LASTEXITCODE) { throw 'Service recovery configuration failed' }
& sc.exe failureflag SftpSync 1
if ($LASTEXITCODE) { throw 'Failure flag configuration failed' }
$Shell=New-Object -ComObject WScript.Shell
$Shortcut=$Shell.CreateShortcut("$env:ProgramData\Microsoft\Windows\Start Menu\Programs\SFTP Sync Management.lnk")
$Shortcut.TargetPath="$InstallDir\SftpSync.exe"; $Shortcut.Arguments='--ui'; $Shortcut.Save()
Start-Service SftpSync
Write-Host 'Installed. Launch management as Administrator. Configure disabled jobs, grant folder access, then enable.'
