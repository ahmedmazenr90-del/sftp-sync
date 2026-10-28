param([string]$Name='sftp-sync')
$ErrorActionPreference='Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (!(Get-Command git -ErrorAction SilentlyContinue)) { throw 'Install Git for Windows on the publishing PC.' }
if (!(Get-Command gh -ErrorAction SilentlyContinue)) { throw 'Install GitHub CLI and run gh auth login first. Publishing requires internet; normal build/install do not.' }
if (!(Test-Path .git)) {
    $login=& gh api user --jq .login
    if ($LASTEXITCODE) { throw 'GitHub login failed. Run gh auth login.' }
    $accountId=& gh api user --jq .id
    if ($LASTEXITCODE) { throw 'GitHub account lookup failed.' }
    & git init -b main
    if ($LASTEXITCODE) { throw 'Git initialization failed.' }
    & git config user.name $login
    & git config user.email "$accountId+$login@users.noreply.github.com"
    & git add .
    if ($LASTEXITCODE) { throw 'Could not stage source/runtime files.' }
    & git commit -m 'Add Windows SFTP sync service and offline runtime build kit'
    if ($LASTEXITCODE) { throw 'Could not commit source/runtime files.' }
}
& gh repo create $Name --private --source . --remote origin --push
if ($LASTEXITCODE) { throw 'GitHub repository creation/push failed. Check whether a repository/remote with that name already exists.' }
