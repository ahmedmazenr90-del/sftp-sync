#Requires -RunAsAdministrator
param([string]$InstallDir="$env:ProgramFiles\SftpSync")
. "$PSScriptRoot\Common.ps1"
Assert-Admin
$Source=Join-Path $RepoRoot 'dist\SftpSync'
if (!(Test-Path "$Source\SftpSync.exe") -or !(Test-Path "$Source\runtime\python313.dll")) { throw 'Use the full new compiled release, including runtime.' }
Invoke-Native -File "$Source\SftpSync.exe" -Arguments @('--self-test')
Stop-Service SftpSync
(Get-Service SftpSync).WaitForStatus('Stopped',[TimeSpan]::FromSeconds(120))
$Backup="$InstallDir.rollback.$(Get-Date -Format yyyyMMddHHmmss)"
Copy-Item $InstallDir $Backup -Recurse
try {
    Copy-Item "$Source\*" $InstallDir -Recurse -Force
    Invoke-Native -File "$InstallDir\SftpSync.exe" -Arguments @('--self-test')
    Start-Service SftpSync
    (Get-Service SftpSync).WaitForStatus('Running',[TimeSpan]::FromSeconds(45))
    @{installed=(Get-Date).ToUniversalTime().ToString('o');version='0.2.0';path=$InstallDir} | ConvertTo-Json | Set-Content "$env:ProgramData\SftpSync\installed.json" -Encoding UTF8
} catch {
    Stop-Service SftpSync -ErrorAction SilentlyContinue
    Copy-Item "$Backup\*" $InstallDir -Recurse -Force
    Start-Service SftpSync
    throw
}
Write-Host "Upgraded. Previous binaries retained at $Backup. Configuration was preserved."
