from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PACK = (ROOT / "scripts/pack.sh").read_text(); INSTALL = (ROOT / "scripts/install-linux.sh").read_text(); UNINSTALL = (ROOT / "scripts/uninstall-linux.sh").read_text()
for marker in ("set -eu", "bin/pluginhost.so", "UPDATED_SUPPORTED_PLATFORM", "linux_x86_64", "pluginhost.so", "zip"): assert marker in PACK, marker
for marker in ("--profile", "--oxt", "PLUGINHOST_TEST_UNOPKG", "LIBREOFFICE", "soffice", "libreoffice", "file://", "add --force", " list", "--version", "MIN_LO_MAJOR=7", "MIN_LO_MINOR=6", "too old", "-lt", "-eq"): assert marker in INSTALL, marker
assert "--shared" not in INSTALL
for marker in ("--profile", "PLUGINHOST_TEST_UNOPKG", "UNOPKG", "file://", "remove org.example.pluginhost"): assert marker in UNINSTALL, marker
assert "--shared" not in UNINSTALL
print("check_linux_packaging: PASS")
