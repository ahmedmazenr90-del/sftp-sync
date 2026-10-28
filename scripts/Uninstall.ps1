#Requires -RunAsAdministrator
$ErrorActionPreference='Stop'
Stop-Service SftpSync -ErrorAction SilentlyContinue
& sc.exe delete SftpSync
if ($LASTEXITCODE) { throw 'Service removal failed' }
Remove-Item "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\SFTP Sync Management.lnk" -ErrorAction SilentlyContinue
Write-Host 'Service removed. Binaries, configuration, audit database, folder ACL grants and all transferred files retained for recovery.'
