from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "tests/harness.py").read_text()

assert 'def _soffice_executable():' in SOURCE
assert 'os.environ.get("LO_EXECUTABLE")' in SOURCE
assert '"soffice.exe" if os.name == "nt" else "soffice"' in SOURCE
assert 'soffice = _soffice_executable()' in SOURCE
assert 'def _require_linux_display():' in SOURCE
assert 'os.environ.get("DISPLAY")' in SOURCE
assert 'Linux panel tests need an X11 or XWayland session.' in SOURCE
assert '_require_linux_display()' in SOURCE
print("check_linux_harness: PASS")
