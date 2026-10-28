#Requires -RunAsAdministrator
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference='Stop'
if ($Path.StartsWith('\\')) { throw 'UNC paths need a domain service identity and both share/NTFS rights; see OPERATIONS.md.' }
if (![System.IO.Path]::IsPathRooted($Path)) { throw 'Use an absolute path.' }
New-Item -ItemType Directory -Path $Path -Force | Out-Null
& icacls.exe $Path /grant 'NT SERVICE\SftpSync:(OI)(CI)M'
if ($LASTEXITCODE) { throw 'ACL grant failed' }
Write-Host 'Created folder if missing and granted service Modify rights. Existing ACLs preserved.'
