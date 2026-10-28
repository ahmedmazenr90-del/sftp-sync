$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path $PSScriptRoot -Parent
$script:NativeCalls = 0
function Invoke-Native {
    param([Parameter(Mandatory)][string]$File, [string[]]$Arguments=@())
    $script:NativeCalls++
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed (exit $LASTEXITCODE): $File" }
}
function Assert-WindowsX64 {
    if (![Environment]::Is64BitOperatingSystem -or ![Environment]::Is64BitProcess) { throw 'Use 64-bit Windows PowerShell on Windows x64.' }
    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'This offline runtime supports Windows AMD64/x64 only, not ARM64.' }
}
function Assert-OfflineKit {
    $manifestPath=Join-Path $RepoRoot 'runtime\manifest.json'
    if (!(Test-Path $manifestPath)) { throw 'runtime\manifest.json is missing. Extract the FULL OfflineKit ZIP.' }
    $manifest=Get-Content $manifestPath -Raw | ConvertFrom-Json
    $installer=Join-Path $RepoRoot 'runtime\installers\python-3.13.12-amd64.exe'
    if (!(Test-Path $installer)) {
        $parts=@($manifest.files | Where-Object path -Like '*.exe.part*' | Sort-Object path)
        if ($parts.Count -ne 3) { throw 'All three bundled Python installer parts are required.' }
        foreach ($part in $parts) {
            $partPath=Join-Path $RepoRoot $part.path
            if (!(Test-Path $partPath) -or (Get-FileHash $partPath -Algorithm SHA256).Hash -ne $part.sha256) { throw "Missing/damaged installer part: $($part.path)" }
        }
        Write-Host 'Reassembling bundled Python installer from local parts. No download is needed.'
        $assembled=$installer+'.assembling'
        $output=[System.IO.File]::Create($assembled)
        try {
            foreach ($part in $parts) {
                $inputStream=[System.IO.File]::OpenRead((Join-Path $RepoRoot $part.path))
                try { $inputStream.CopyTo($output) } finally { $inputStream.Dispose() }
            }
        } finally { $output.Dispose() }
        $expectedInstaller=$manifest.files | Where-Object path -EQ 'runtime/installers/python-3.13.12-amd64.exe'
        if ((Get-FileHash $assembled -Algorithm SHA256).Hash -ne $expectedInstaller.sha256) { throw 'Reassembled installer checksum failed.' }
        Move-Item -LiteralPath $assembled -Destination $installer -Force
    }
    foreach ($entry in $manifest.files) {
        $path=Join-Path $RepoRoot $entry.path
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Offline file missing: $($entry.path). Extract the full ZIP again." }
        if ((Get-Item -LiteralPath $path).Length -ne $entry.bytes -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $entry.sha256) {
            throw "Offline file checksum failed: $($entry.path). Extract the full ZIP again."
        }
    }
    $expected=@($manifest.files | Where-Object path -Like '*.whl').Count
    if (@(Get-ChildItem (Join-Path $RepoRoot 'runtime\wheels') -Filter '*.whl').Count -ne $expected) { throw 'Unexpected wheel files; use a clean OfflineKit extraction.' }
}
function Assert-Admin {
    $principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Administrator rights required. Right-click this batch file and select Run as administrator.' }
}
