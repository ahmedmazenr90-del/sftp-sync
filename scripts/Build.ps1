[CmdletBinding()]
param()
. "$PSScriptRoot\Common.ps1"
Set-Location $RepoRoot
New-Item 'logs' -ItemType Directory -Force | Out-Null
Start-Transcript -Path 'logs\build-latest.log' -Force | Out-Null
$originalTemp=$env:TEMP
$originalTmp=$env:TMP
try {
    # Remove stale installers/binaries before any build stage can fail.
    Write-Host '[CLEAN] Clearing generated build, dist and release folders'
    foreach ($name in @('build','dist','release')) {
        $destination=Join-Path $RepoRoot $name
        if (Test-Path -LiteralPath $destination) {
            $item=Get-Item -LiteralPath $destination -Force
            if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                throw "Cannot clean $destination because it is not a regular generated directory."
            }
            try {
                Remove-Item -LiteralPath $destination -Recurse -Force -ErrorAction Stop
            } catch {
                throw "Cannot clear $destination. Close applications using its files, then rebuild. $($_.Exception.Message)"
            }
        }
        New-Item -Path $destination -ItemType Directory -ErrorAction Stop | Out-Null
        Write-Host ('[CLEAN] Ready: '+$destination)
    }
    # A private directory per build avoids stale/elevated pytest profile folders.
    $buildWorkspace=Join-Path (Join-Path $RepoRoot 'logs') ('build-work-'+[Guid]::NewGuid().ToString('N'))
    $buildTemp=Join-Path $buildWorkspace 'temp'
    New-Item -Path $buildTemp -ItemType Directory -Force | Out-Null
    $env:TEMP=$buildTemp
    $env:TMP=$buildTemp
    $pytestBase=Join-Path $buildWorkspace 'pytest'
    Write-Host ('Build temporary workspace: '+$buildWorkspace)
    Write-Host '[1/7] Verify and initialize the offline Python runtime'
    & "$PSScriptRoot\Bootstrap-Runtime.ps1"
    $python=Join-Path $RepoRoot '.venv-offline\Scripts\python.exe'
    Write-Host '[2/7] Import-check all Windows, crypto, UI and packaging dependencies'
    Invoke-Native -File $python -Arguments @('-I',(Join-Path $RepoRoot 'tools\check_runtime.py'),'build')
    Write-Host '[3/7] Run transfer and real SSH integration tests'
    Invoke-Native -File $python -Arguments @('-m','pytest','tests','-q','--basetemp',$pytestBase,'--junitxml=logs\tests.xml')
    Write-Host '[4/7] Compile the desktop app and Windows service with their shared runtime'
    Invoke-Native -File $python -Arguments @('-m','PyInstaller','--noconfirm','--clean','installer\SftpSync.spec')
    Write-Host '[5/7] Verify the compiled application runtime'
    Invoke-Native -File (Join-Path $RepoRoot 'dist\SftpSync\SftpSync.Service.exe') -Arguments @('--self-test')
    Write-Host '[COMPAT] Check native PE minimum versions for Server 2012 R2'
    Invoke-Native -File $python -Arguments @('tools\check_legacy_windows.py','dist\SftpSync')
    Write-Host '[6/7] Stage the application, service and required runtime'
    Invoke-Native -File $python -Arguments @('tools\package_release.py')
    Write-Host '[7/7] Build the offline installation wizard'
    & "$PSScriptRoot\Build-Installer.ps1"
    Write-Host 'BUILD COMPLETE: release\Setup.exe'
    Write-Host 'Double-click Setup.exe, install, then launch SFTP Sync from its desktop or Start menu shortcut.'
} catch {
    Write-Host ('BUILD FAILED: '+$_.Exception.Message) -ForegroundColor Red
    Write-Host $_.ScriptStackTrace
    exit 1
} finally {
    $env:TEMP=$originalTemp
    $env:TMP=$originalTmp
    Stop-Transcript | Out-Null
}
