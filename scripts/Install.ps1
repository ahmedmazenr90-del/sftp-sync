#Requires -RunAsAdministrator
[CmdletBinding()]
param([string]$InstallDir="$env:ProgramFiles\SftpSync")
. "$PSScriptRoot\Common.ps1"
Assert-WindowsX64
Assert-Admin
$Source=Join-Path $RepoRoot 'dist\SftpSync'
if (!(Test-Path "$Source\SftpSync.exe") -or !(Test-Path "$Source\runtime\python313.dll")) {
    throw 'The compiled application or its runtime folder is missing. Run build.bat first, or use the complete Offline-Deploy ZIP.'
}
# Deployment packages carry a full checksummed manifest. Source builds are tested by Build.ps1.
$manifestPath=Join-Path $RepoRoot 'deploy-manifest.json'
if (Test-Path $manifestPath) {
    $manifest=Get-Content $manifestPath -Raw | ConvertFrom-Json
    foreach ($entry in $manifest.files) {
        $path=Join-Path $RepoRoot $entry.path
        if (!(Test-Path -LiteralPath $path) -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $entry.sha256) {
            throw "Deployment file missing or damaged: $($entry.path). Extract the complete release ZIP again."
        }
    }
}
if (Get-Service SftpSync -ErrorAction SilentlyContinue) { throw 'Service already exists. Use scripts\Upgrade.ps1 instead of setup.bat.' }
if (!(Test-Path $InstallDir)) { New-Item -ItemType Directory -Force $InstallDir | Out-Null }
Copy-Item "$Source\*" $InstallDir -Recurse -Force
Invoke-Native -File icacls.exe -Arguments @($InstallDir,'/inheritance:r','/grant:r','*S-1-5-18:(OI)(CI)F','*S-1-5-32-544:(OI)(CI)F','*S-1-5-32-545:(OI)(CI)RX')
Invoke-Native -File (Join-Path $InstallDir 'SftpSync.exe') -Arguments @('--self-test')
$created=$false
try {
    # New-Service preserves a quoted executable path with spaces without cmd.exe escaping.
    $credential=New-Object System.Management.Automation.PSCredential('NT AUTHORITY\LocalService',(New-Object System.Security.SecureString))
    New-Service -Name SftpSync -DisplayName 'SFTP Sync Service' -Description 'Verified SFTP transfers with durable recovery and local audit history.' -BinaryPathName ('"'+$InstallDir+'\SftpSync.exe"') -StartupType Automatic -Credential $credential | Out-Null
    $created=$true
    Invoke-Native -File sc.exe -Arguments @('config','SftpSync','start=','delayed-auto')
    Invoke-Native -File sc.exe -Arguments @('sidtype','SftpSync','unrestricted')
    $Data="$env:ProgramData\SftpSync"
    New-Item -ItemType Directory -Force $Data | Out-Null
    Invoke-Native -File icacls.exe -Arguments @($Data,'/inheritance:r','/grant:r','*S-1-5-18:(OI)(CI)F','*S-1-5-32-544:(OI)(CI)F','NT SERVICE\SftpSync:(OI)(CI)M')
    Invoke-Native -File sc.exe -Arguments @('failure','SftpSync','reset=','86400','actions=','restart/10000/restart/30000/restart/60000')
    Invoke-Native -File sc.exe -Arguments @('failureflag','SftpSync','1')
    @{installed=(Get-Date).ToUniversalTime().ToString('o');version='0.2.0';path=$InstallDir} | ConvertTo-Json | Set-Content "$Data\installed.json" -Encoding UTF8
    $Shell=New-Object -ComObject WScript.Shell
    $Shortcut=$Shell.CreateShortcut("$env:ProgramData\Microsoft\Windows\Start Menu\Programs\SFTP Sync Management.lnk")
    $Shortcut.TargetPath="$InstallDir\SftpSync.exe"; $Shortcut.Arguments='--ui'; $Shortcut.Save()
    Start-Service SftpSync
    (Get-Service SftpSync).WaitForStatus('Running',[TimeSpan]::FromSeconds(45))
    Write-Host 'Installed offline. Run manage.bat, add a server, test it, and create a disabled copy job.'
} catch {
    if ($created) {
        Stop-Service SftpSync -ErrorAction SilentlyContinue
        & sc.exe delete SftpSync | Out-Null
        Remove-Item "$env:ProgramData\SftpSync\installed.json" -ErrorAction SilentlyContinue
    }
    throw
}
