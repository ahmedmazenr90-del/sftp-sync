[CmdletBinding()]
param()
. "$PSScriptRoot\Common.ps1"
$principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    try {
        $p=Start-Process powershell.exe -Verb RunAs -Wait -PassThru -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"'+$PSCommandPath+'"'))
        exit $p.ExitCode
    } catch { Write-Host 'Administrator approval was cancelled. Installation did not run.'; exit 1 }
}
Set-Location $RepoRoot
New-Item logs -ItemType Directory -Force | Out-Null
Start-Transcript -Path 'logs\setup-latest.log' -Force | Out-Null
try {
    if (!(Test-Path 'dist\SftpSync\SftpSync.exe')) { throw 'Compiled application missing. Run build.bat first, or extract SftpSync-Offline-Deploy.zip. setup.bat installs an existing build; it does not compile it.' }
    & "$PSScriptRoot\Install.ps1"
    if (!$?) { throw 'Installation failed.' }
    Write-Host 'Installed successfully. Run manage.bat to configure your SFTP server and jobs offline.'
} catch {
    Write-Host ('SETUP FAILED: '+$_.Exception.Message) -ForegroundColor Red
    Write-Host $_.ScriptStackTrace
    exit 1
} finally { Stop-Transcript | Out-Null }
