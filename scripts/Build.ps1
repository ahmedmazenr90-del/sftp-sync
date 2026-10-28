[CmdletBinding()]
param()
. "$PSScriptRoot\Common.ps1"
Set-Location $RepoRoot
New-Item 'logs' -ItemType Directory -Force | Out-Null
Start-Transcript -Path 'logs\build-latest.log' -Force | Out-Null
$originalTemp=$env:TEMP
$originalTmp=$env:TMP
try {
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
    Write-Host '[4/7] Compile service with its bundled runtime folder'
    $imports=@('--hidden-import','win32timezone','--hidden-import','servicemanager','--hidden-import','win32serviceutil','--hidden-import','win32crypt','--hidden-import','sftpsync.service','--collect-all','paramiko')
    Invoke-Native -File $python -Arguments (@('-m','PyInstaller','--noconfirm','--clean','--noupx','--onedir','--contents-directory','runtime','--name','SftpSync')+$imports+@('main.py'))
    Write-Host '[5/7] Compile a single EXE containing Python and the required runtime'
    Invoke-Native -File $python -Arguments (@('-m','PyInstaller','--noconfirm','--clean','--noupx','--onefile','--name','SftpSync-Portable')+$imports+@('main.py'))
    Write-Host '[6/7] Test BOTH compiled applications, including DPAPI and Windows DLL imports'
    Invoke-Native -File (Join-Path $RepoRoot 'dist\SftpSync\SftpSync.exe') -Arguments @('--self-test')
    Invoke-Native -File (Join-Path $RepoRoot 'dist\SftpSync-Portable.exe') -Arguments @('--self-test')
    Write-Host '[7/7] Assemble the offline deployment ZIP'
    Invoke-Native -File $python -Arguments @('tools\package_release.py')
    Write-Host 'SUCCESS. Copy release\SftpSync-Offline-Deploy.zip to your offline Windows server.'
    Write-Host 'Extract it, then run setup.bat as Administrator. You do not need Python or internet on that server.'
} catch {
    Write-Host ('BUILD FAILED: '+$_.Exception.Message) -ForegroundColor Red
    Write-Host $_.ScriptStackTrace
    exit 1
} finally {
    $env:TEMP=$originalTemp
    $env:TMP=$originalTmp
    Stop-Transcript | Out-Null
}
