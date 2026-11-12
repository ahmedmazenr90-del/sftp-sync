# Internal installer hook. Users launch Setup.exe and the desktop shortcut.
#Requires -RunAsAdministrator
[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('Prepare','Configure','Verify','Remove','Resume')][string]$Operation,
      [string]$InstallDir=(Split-Path $PSScriptRoot -Parent),
      [string]$StateFile='')
$ErrorActionPreference='Stop'
function Native([string]$File,[string[]]$Arguments) {
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Windows command failed: $File (exit $LASTEXITCODE)" }
}
function Stop-Worker {
    $service=Get-Service SftpSync -ErrorAction SilentlyContinue
    if ($service -and $service.Status -ne 'Stopped') {
        Stop-Service SftpSync -ErrorAction Stop
        (Get-Service SftpSync).WaitForStatus('Stopped',[TimeSpan]::FromSeconds(120))
    }
}
try {
    if ($Operation -eq 'Prepare') {
        $existing=Get-Service SftpSync -ErrorAction SilentlyContinue
        if ($StateFile) {
            $state=if ($existing -and $existing.Status -eq 'Running') { 'Running' } else { 'Stopped' }
            $state | Set-Content -LiteralPath $StateFile -Encoding ASCII
        }
        Stop-Worker
        exit 0
    }
    if ($Operation -eq 'Resume') {
        if (Get-Service SftpSync -ErrorAction SilentlyContinue) { Start-Service SftpSync }
        exit 0
    }
    if ($Operation -eq 'Remove') {
        Stop-Worker
        if (Get-Service SftpSync -ErrorAction SilentlyContinue) {
            Native -File sc.exe -Arguments @('delete','SftpSync')
        }
        Remove-Item "$env:ProgramData\SftpSync\installed.json" -ErrorAction SilentlyContinue
        # Config, history, keys, backups and transfer folders intentionally survive uninstall.
        exit 0
    }
    $serviceExe=Join-Path $InstallDir 'SftpSync.Service.exe'
    if (!(Test-Path $serviceExe) -or !(Test-Path (Join-Path $InstallDir 'runtime\python313.dll'))) {
        throw 'The service executable or bundled runtime is missing.'
    }
    if ($Operation -eq 'Verify') {
        Native -File $serviceExe -Arguments @('--self-test')
        if ((Get-Service SftpSync).Status -ne 'Running') { throw 'The installed service is not running.' }
        exit 0
    }
    Stop-Worker
    $created=$false
    $oldPath=$null
    try {
        Native -File icacls.exe -Arguments @($InstallDir,'/inheritance:r','/grant:r','*S-1-5-18:(OI)(CI)F','*S-1-5-32-544:(OI)(CI)F','*S-1-5-32-545:(OI)(CI)RX')
        $service=Get-CimInstance Win32_Service -Filter "Name='SftpSync'"
        if ($service) {
            # Preserve a previously configured domain/gMSA identity on upgrade.
            $oldPath=$service.PathName
            $result=Invoke-CimMethod -InputObject $service -MethodName Change -Arguments @{PathName=('"'+$serviceExe+'"')}
            if ($result.ReturnValue -ne 0) { throw "Cannot update service executable: $($result.ReturnValue)" }
        } else {
            $credential=New-Object System.Management.Automation.PSCredential('NT AUTHORITY\LocalService',(New-Object System.Security.SecureString))
            New-Service -Name SftpSync -DisplayName 'SFTP Sync Service' -Description 'Verified SFTP transfers, backups and audit history.' -BinaryPathName ('"'+$serviceExe+'"') -StartupType Automatic -Credential $credential | Out-Null
            $created=$true
        }
        Native -File sc.exe -Arguments @('config','SftpSync','start=','delayed-auto')
        Native -File sc.exe -Arguments @('sidtype','SftpSync','unrestricted')
        $data="$env:ProgramData\SftpSync"
        New-Item -Path $data -ItemType Directory -Force | Out-Null
        Native -File icacls.exe -Arguments @($data,'/inheritance:r','/grant:r','*S-1-5-18:(OI)(CI)F','*S-1-5-32-544:(OI)(CI)F','NT SERVICE\SftpSync:(OI)(CI)M')
        foreach ($folder in @('logs','keys','Transfers\Incoming','Transfers\Outgoing','Transfers\Backup')) {
            New-Item -Path (Join-Path $data $folder) -ItemType Directory -Force | Out-Null
        }
        Native -File sc.exe -Arguments @('failure','SftpSync','reset=','86400','actions=','restart/10000/restart/30000/restart/60000')
        Native -File sc.exe -Arguments @('failureflag','SftpSync','1')
        Native -File $serviceExe -Arguments @('--self-test')
        Start-Service SftpSync
        (Get-Service SftpSync).WaitForStatus('Running',[TimeSpan]::FromSeconds(45))
        @{installed=(Get-Date).ToUniversalTime().ToString('o');version='0.3.10';path=$InstallDir} | ConvertTo-Json | Set-Content "$data\installed.json" -Encoding UTF8
        # Remove the shortcut created by the pre-0.3 batch installer.
        Remove-Item "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\SFTP Sync Management.lnk" -ErrorAction SilentlyContinue
    } catch {
        if ($created) {
            Stop-Worker
            & sc.exe delete SftpSync | Out-Null
        } elseif ($oldPath) {
            $service=Get-CimInstance Win32_Service -Filter "Name='SftpSync'"
            if ($service) { Invoke-CimMethod -InputObject $service -MethodName Change -Arguments @{PathName=$oldPath} | Out-Null }
        }
        throw
    }
    exit 0
} catch {
    $message='SFTP Sync installation failed: '+$_.Exception.Message
    Write-Error $message -ErrorAction Continue
    # No credentials/configuration content is written to this diagnostic file.
    $message | Out-File (Join-Path $env:TEMP 'SftpSync-install-error.log') -Encoding UTF8
    exit 1
}
