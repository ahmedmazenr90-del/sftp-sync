#Requires -RunAsAdministrator
param([string]$Path="$env:ProgramData\SftpSync\keys\id_ed25519")
$ErrorActionPreference='Stop'
if (Test-Path $Path) { throw 'Key exists. Use a different filename to rotate without destroying the old key.' }
if (!(Get-Command ssh-keygen.exe -ErrorAction SilentlyContinue)) { throw 'Install Windows OpenSSH Client optional feature.' }
New-Item -ItemType Directory -Force (Split-Path $Path) | Out-Null
# Interactive passphrase entry: never put passphrases on the command line.
& ssh-keygen.exe -t ed25519 -a 100 -f $Path -C SftpSync
if ($LASTEXITCODE) { throw 'Key generation failed' }
& icacls.exe $Path /inheritance:r /grant:r '*S-1-5-18:F' '*S-1-5-32-544:F' 'NT SERVICE\SftpSync:R'
if ($LASTEXITCODE) { throw 'Private key ACL failed' }
Write-Host "Install ONLY $Path.pub on the remote account. Keep the private key local. Test before changing jobs."
