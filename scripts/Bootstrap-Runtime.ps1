[CmdletBinding()]
param()
. "$PSScriptRoot\Common.ps1"
Assert-WindowsX64
Assert-OfflineKit
$python=Join-Path $RepoRoot 'runtime\python\python.exe'
if (!(Test-Path $python)) {
    $installer=Join-Path $RepoRoot 'runtime\installers\python-3.13.12-amd64.exe'
    $target=Join-Path $RepoRoot 'runtime\python'
    New-Item (Join-Path $RepoRoot 'logs') -ItemType Directory -Force | Out-Null
    Write-Host 'Installing the bundled Python runtime locally. No internet, PATH changes or global Python installation is required.'
    $installerArgs=@('/quiet', '/log', ('"'+(Join-Path $RepoRoot 'logs\python-install.log')+'"'),
        ('TargetDir="'+$target+'"'), 'InstallAllUsers=0', 'Include_launcher=0', 'InstallLauncherAllUsers=0',
        'PrependPath=0','AppendPath=0','AssociateFiles=0','Shortcuts=0',
        'Include_exe=1','Include_lib=1','Include_pip=1','Include_tcltk=1',
        'Include_doc=0','Include_test=0','Include_dev=0','Include_tools=0','Include_debug=0','Include_symbols=0')
    $process=Start-Process -FilePath $installer -ArgumentList $installerArgs -Wait -PassThru
    if ($process.ExitCode -notin @(0,3010)) { throw "Bundled Python installer failed: $($process.ExitCode). Read logs\python-install.log." }
    if ($process.ExitCode -eq 3010) { throw 'Python runtime installed; Windows requested a restart. Restart, then rerun build.bat.' }
}
if (!(Test-Path $python)) { throw 'Bundled runtime python.exe was not created. Read logs\python-install.log.' }
Invoke-Native -File $python -Arguments @('-I',(Join-Path $RepoRoot 'tools\check_runtime.py'),'base')
# A fresh build environment prevents unrelated user packages or old wheels leaking into releases.
$venv=Join-Path $RepoRoot '.venv-offline'
if (Test-Path $venv) { Remove-Item $venv -Recurse -Force }
Invoke-Native -File $python -Arguments @('-I','-m','venv',$venv)
$buildPython=Join-Path $venv 'Scripts\python.exe'
$env:PIP_NO_INDEX='1'; $env:PIP_DISABLE_PIP_VERSION_CHECK='1'; $env:PYTHONNOUSERSITE='1'
Invoke-Native -File $buildPython -Arguments @('-I','-m','pip','--isolated','install','--no-index','--only-binary=:all:','--find-links',(Join-Path $RepoRoot 'runtime\wheels'),'--require-hashes','-r',(Join-Path $RepoRoot 'runtime\requirements-offline.lock'))
Invoke-Native -File $buildPython -Arguments @('-I','-m','pip','--isolated','check')
Write-Host 'Offline runtime and all pinned packages are ready.'
