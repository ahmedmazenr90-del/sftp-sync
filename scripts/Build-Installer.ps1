. "$PSScriptRoot\Common.ps1"
$compiler=Join-Path $RepoRoot 'runtime\inno\ISCC.exe'
if (!(Test-Path $compiler)) {
    $installer=Join-Path $RepoRoot 'runtime\installers\innosetup-6.7.3.exe'
    Write-Host 'Initializing the bundled Inno Setup compiler offline.'
    $p=Start-Process -FilePath $installer -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/CURRENTUSER','/NOICONS',('/DIR="'+(Join-Path $RepoRoot 'runtime\inno')+'"'),('/LOG="'+(Join-Path $RepoRoot 'logs\inno-bootstrap.log')+'"')) -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Bundled Inno Setup initialization failed: $($p.ExitCode). See logs\inno-bootstrap.log." }
}
if (!(Test-Path $compiler)) { throw 'The bundled Inno Setup compiler was not initialized.' }
Invoke-Native -File $compiler -Arguments @((Join-Path $RepoRoot 'installer\SftpSync.iss'))
$setup=Join-Path $RepoRoot 'release\Setup.exe'
if (!(Test-Path $setup)) { throw 'Inno Setup did not create release\Setup.exe.' }
$hash=(Get-FileHash $setup -Algorithm SHA256).Hash.ToLowerInvariant()
("$hash  Setup.exe") | Set-Content (Join-Path $RepoRoot 'release\Setup.sha256') -Encoding ASCII
Write-Host 'SUCCESS: release\Setup.exe. This is the only file needed to install SFTP Sync offline.'
