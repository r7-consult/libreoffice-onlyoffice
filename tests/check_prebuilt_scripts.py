"""Static regression checks for the prebuilt packaging PowerShell scripts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = (ROOT / "scripts" / "pack.ps1").read_text(encoding="utf-8")
INSTALL = (ROOT / "scripts" / "install-prebuilt.ps1").read_text(encoding="utf-8")


def require(text: str, needle: str) -> None:
    assert needle in text, f"missing {needle!r}"


# Packaging supports both platform libraries and refuses directories as artifacts.
require(PACK, "[ValidateSet('windows_x86_64', 'linux_x86_64')]")
require(PACK, "Test-Path -LiteralPath $library -PathType Leaf")
require(PACK, "pluginhost.so")
require(PACK, "pluginhost.dll")
require(PACK, "Compress-Archive")
require(PACK, "pluginhost-$Platform.oxt")
require(PACK, "manifest.xml")
require(PACK, "platform=$Platform")

INSTALL_SCRIPT = (ROOT / "scripts" / "install.ps1").read_text(encoding="utf-8")
require(INSTALL_SCRIPT, "pluginhost-windows_x86_64.oxt")

# Installer has local/HTTPS sources, optional integrity verification, and stage-only mode.
require(INSTALL, "ParameterSetName = 'Local'")
require(INSTALL, "ParameterSetName = 'Remote'")
require(INSTALL, "if ($Url.Scheme -ne 'https')")
require(INSTALL, "Get-FileHash -LiteralPath $source -Algorithm SHA256")
require(INSTALL, "[switch]$SkipPack")
require(INSTALL, "if (-not $SkipPack)")
require(INSTALL, "GetExtension($source).ToLowerInvariant()")
require(INSTALL, "does not match $Platform")
require(INSTALL, "expectedExtension")

print("check_prebuilt_scripts: PASS")

LINUX_INSTALL = (ROOT / "scripts" / "install-prebuilt-linux.sh").read_text(encoding="utf-8")
for marker in (
    "--local-path", "--url", "https://", "--sha256", "sha256sum",
    "--skip-pack", "pluginhost.so", "build/bin", "scripts/pack.sh",
    "mktemp", "trap cleanup EXIT", "curl -fsSL",
    "--sha256 is required with --url",
):
    require(LINUX_INSTALL, marker)
