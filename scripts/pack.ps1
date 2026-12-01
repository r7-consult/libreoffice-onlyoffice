# Builds a platform-tagged OXT from the matching shared library and extension\.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\pack.ps1 [-Platform windows_x86_64|linux_x86_64]
param(
    [ValidateSet('windows_x86_64', 'linux_x86_64')]
    [string]$Platform = 'windows_x86_64'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$libraryName = if ($Platform -eq 'linux_x86_64') { 'pluginhost.so' } else { 'pluginhost.dll' }
$library = Join-Path $root (Join-Path 'build' (Join-Path 'bin' $libraryName))
$ext = Join-Path $root 'extension'
$stage = Join-Path $root (Join-Path 'build' 'oxt-stage')
$out = Join-Path $root (Join-Path 'dist' "pluginhost-$Platform.oxt")

if (-not (Test-Path -LiteralPath $library -PathType Leaf)) { throw "Missing $library. Provide a prebuilt artifact with scripts\install-prebuilt.ps1 or build the project first (scripts\build.ps1)." }

if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item -Recurse -Path (Join-Path $ext '*') -Destination $stage
Copy-Item -Path $library -Destination $stage

# Platform tag and shared-library name in staged metadata
$desc = Join-Path $stage 'description.xml'
$descText = Get-Content $desc -Raw
if ($descText -notmatch 'UPDATED_SUPPORTED_PLATFORM') { throw "Missing platform placeholder in $desc" }
$descText.Replace('UPDATED_SUPPORTED_PLATFORM', $Platform) | Set-Content -Path $desc -Encoding utf8
$components = Join-Path $stage 'pluginhost.components'
$componentText = Get-Content $components -Raw
if ($componentText -notmatch 'pluginhost\.dll') { throw "Missing plugin library URI in $components" }
$componentText.Replace('pluginhost.dll', $libraryName) | Set-Content -Path $components -Encoding utf8
$manifest = Join-Path $stage (Join-Path 'META-INF' 'manifest.xml')
$manifestText = Get-Content $manifest -Raw
if ($manifestText -notmatch 'platform=windows_x86_64') { throw "Missing platform metadata in $manifest" }
$manifestText.Replace('platform=windows_x86_64', "platform=$Platform") | Set-Content -Path $manifest -Encoding utf8

if (Test-Path $out) { Remove-Item -Force $out }
New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
Compress-Archive -Path (Join-Path $stage '*') -DestinationPath ($out + '.zip') -Force
Rename-Item -Path ($out + '.zip') -NewName (Split-Path $out -Leaf)
Get-Item $out | Select-Object FullName, Length
