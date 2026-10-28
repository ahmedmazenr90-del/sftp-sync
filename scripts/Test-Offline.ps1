. "$PSScriptRoot\Common.ps1"
Set-Location $RepoRoot
New-Item logs -ItemType Directory -Force | Out-Null
Start-Transcript -Path 'logs\self-test-latest.log' -Force | Out-Null
try {
    $exe=Join-Path $RepoRoot 'dist\SftpSync\SftpSync.exe'
    if (Test-Path $exe) {
        Invoke-Native -File $exe -Arguments @('--self-test')
    } elseif (Test-Path "$env:ProgramFiles\SftpSync\SftpSync.exe") {
        Invoke-Native -File "$env:ProgramFiles\SftpSync\SftpSync.exe" -Arguments @('--self-test')
    } elseif (Test-Path (Join-Path $RepoRoot '.venv-offline\Scripts\python.exe')) {
        Invoke-Native -File (Join-Path $RepoRoot '.venv-offline\Scripts\python.exe') -Arguments @('main.py','--self-test')
    } else {
        throw 'No compiled app or offline build environment found. Run build.bat first. This download is a source/build kit, not a compiled release.'
    }
    Write-Host 'PASS. No real SFTP connection was made and no configured files were changed.'
} catch {
    Write-Host ('SELF-TEST FAILED: '+$_.Exception.Message) -ForegroundColor Red
    exit 1
} finally { Stop-Transcript | Out-Null }
