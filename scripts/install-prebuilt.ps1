# Installs a local or downloaded prebuilt plugin library, then creates its OXT.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\install-prebuilt.ps1 -LocalPath C:\tmp\pluginhost.dll
[CmdletBinding(DefaultParameterSetName = 'Local')]
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Local')]
    [string]$LocalPath,
    [Parameter(Mandatory = $true, ParameterSetName = 'Remote')]
    [uri]$Url,
    [ValidateSet('windows_x86_64', 'linux_x86_64')]
    [string]$Platform = 'windows_x86_64',
    [ValidatePattern('^[A-Fa-f0-9]{64}$')]
    [string]$Sha256,
    [switch]$SkipPack
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$libraryName = if ($Platform -eq 'linux_x86_64') { 'pluginhost.so' } else { 'pluginhost.dll' }
$destination = Join-Path $root (Join-Path 'build' (Join-Path 'bin' $libraryName))
$expectedExtension = if ($Platform -eq 'linux_x86_64') { '.so' } else { '.dll' }
$download = $null

try {
    if ($PSCmdlet.ParameterSetName -eq 'Remote') {
        if ($Url.Scheme -ne 'https') { throw "Prebuilt URL must use HTTPS: $Url" }
        $download = Join-Path ([IO.Path]::GetTempPath()) (([IO.Path]::GetRandomFileName()) + $expectedExtension)
        Invoke-WebRequest -Uri $Url -OutFile $download
        $source = $download
    } else {
        $source = $LocalPath
    }

    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "Missing prebuilt library: $source"
    }
    $extension = [IO.Path]::GetExtension($source).ToLowerInvariant()
    if ($extension -ne $expectedExtension) {
        throw "Prebuilt library extension '$extension' does not match $Platform (expected $expectedExtension)."
    }
    if ($Sha256) {
        $actual = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        if ($actual -ne $Sha256.ToUpperInvariant()) {
            throw "SHA256 mismatch for $source. Expected $Sha256, got $actual."
        }
    }

    New-Item -ItemType Directory -Force -Path (Split-Path $destination) | Out-Null
    Copy-Item -LiteralPath $source -Destination $destination -Force
    if (-not $SkipPack) {
        & (Join-Path $PSScriptRoot 'pack.ps1') -Platform $Platform
    } else {
        Get-Item -LiteralPath $destination | Select-Object FullName, Length
    }
} finally {
    if ($download -and (Test-Path -LiteralPath $download)) {
        Remove-Item -LiteralPath $download -Force
    }
}
