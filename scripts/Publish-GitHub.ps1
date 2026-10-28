param([string]$Name='sftp-sync')
$ErrorActionPreference='Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (!(Get-Command gh -ErrorAction SilentlyContinue)) { throw 'Install GitHub CLI and run gh auth login first.' }
& gh repo create $Name --private --source . --remote origin --push
if ($LASTEXITCODE) { throw 'GitHub repository creation/push failed.' }
