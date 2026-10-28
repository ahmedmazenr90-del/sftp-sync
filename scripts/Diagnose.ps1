. "$PSScriptRoot\Common.ps1"
Set-Location $RepoRoot
New-Item logs -ItemType Directory -Force | Out-Null
Start-Transcript -Path 'logs\diagnostics-latest.log' -Force | Out-Null
try {
    Write-Host 'SFTP Sync diagnostics (does not print credentials or configuration)'
    Write-Host ('OS: '+[Environment]::OSVersion.VersionString)
    Write-Host ('64-bit process: '+[Environment]::Is64BitProcess)
    Write-Host ('PowerShell: '+$PSVersionTable.PSVersion)
    foreach ($p in @('runtime\manifest.json','runtime\installers\python-3.13.12-amd64.exe','runtime\python\python.exe','.venv-offline\Scripts\python.exe','dist\SftpSync\SftpSync.exe','dist\SftpSync\runtime\python313.dll','dist\SftpSync-Portable.exe')) {
        Write-Host ($p+': '+(Test-Path $p))
    }
    $service=Get-Service SftpSync -ErrorAction SilentlyContinue
    if ($service) {
        Write-Host ('Service status: '+$service.Status)
        Get-CimInstance Win32_Service -Filter "Name='SftpSync'" | Select-Object -Property @('Name','StartMode','StartName','PathName') | Format-List
    } else { Write-Host 'SftpSync service is not installed.' }
    if (Test-Path 'runtime\manifest.json') { Assert-OfflineKit; Write-Host 'Offline asset hashes OK.' }
    Write-Host 'Send logs\build-latest.log and logs\diagnostics-latest.log if the build fails.'
} catch { Write-Host $_.Exception.Message; exit 1 }
finally { Stop-Transcript | Out-Null }
