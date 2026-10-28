#Requires -RunAsAdministrator
param([string]$InstallDir="$env:ProgramFiles\SftpSync")
$ErrorActionPreference='Stop'
$Source=Join-Path $PSScriptRoot '..\dist\SftpSync'
if (!(Test-Path "$Source\SftpSync.exe")) { throw 'Build first.' }
Stop-Service SftpSync
$Backup="$InstallDir.rollback.$(Get-Date -Format yyyyMMddHHmmss)"
Copy-Item $InstallDir $Backup -Recurse
try {
    Copy-Item "$Source\*" $InstallDir -Recurse -Force
    Start-Service SftpSync
    (Get-Service SftpSync).WaitForStatus('Running',[TimeSpan]::FromSeconds(45))
} catch {
    Stop-Service SftpSync -ErrorAction SilentlyContinue
    Copy-Item "$Backup\*" $InstallDir -Recurse -Force
    Start-Service SftpSync
    throw
}
Write-Host "Upgraded. Previous binaries retained at $Backup. Configuration was preserved."
