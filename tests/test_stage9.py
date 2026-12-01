"""Stage 9 gate (draft): saved-URL session key + legacy data-dir migration.

Pass:
  - after saving a Calc document and reopening it, the hello plugin session key
    uses the 32-char pathToken of the saved URL (`webhost|created|hello|<token>|count=1`),
    never `unsaved-0x...` or `untitled`;
  - a legacy data directory created under the pre-migration layout
    (`legacyPathToken(url)` key, see below) is migrated: a
    `panel|data-dir-migrated|oldDir -> newDir` line is logged, the probe file
    appears inside the new directory, and the old directory is gone;
  - no `data-dir-migration-failed` / `-collision` / `-query-failed` line.

Sequencing (required by the migration code): the office is started first, then
the legacy directory is created, and only then is the saved document reopened.
src/plugin_panel.cxx:315-357 runs the migration at panel attach time, comparing
`pluginDataDir(pluginId, legacyPathToken(savedUrl))` against
`pluginDataDir(pluginId, pathToken(savedUrl))`, so the legacy directory must
exist before the reopened document's panel attaches. The document is saved and
closed before the legacy directory is created so that the token is known, and
the deck is shown only on the reopened (saved) document.

Token algorithms are reimplemented faithfully from src/paths.cxx:
  - pathToken (src/paths.cxx:100-119): two uint64 FNV-style lanes over the
    UTF-8 bytes, printed as 16+16 lowercase hex digits (32 chars total);
  - legacyPathToken (src/paths.cxx:121-131): each byte that is not ASCII
    alnum, '.', '_' or '-' is replaced by '_' (byte-wise, like the C++ loop
    over unsigned char).
"""
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def path_token(text):
    """pathToken() from src/paths.cxx:100-119, over the UTF-8 bytes of `text`."""
    first = 1469598103934665603
    second = 1099511628211 ^ 0x9E3779B97F4A7C15
    for byte in text.encode("utf-8"):
        first ^= byte
        first = (first * 1099511628211) & 0xFFFFFFFFFFFFFFFF
        second ^= (byte + 0x9D) & 0xFFFFFFFFFFFFFFFF
        second = (second * 14029467366897019727) & 0xFFFFFFFFFFFFFFFF
    return f"{first:016x}{second:016x}"


def legacy_path_token(text):
    """legacyPathToken() from src/paths.cxx:121-131, byte-wise like the C++ loop."""
    out = []
    for byte in text.encode("utf-8"):
        ch = chr(byte)
        if ch.isascii() and (ch.isalnum() or ch in ".-_"):
            out.append(ch)
        else:
            out.append("_")
    return "".join(out) or "untitled"


def plugin_data_root():
    """The pluginDataDir() root before the pluginId segment (src/paths.cxx:67-90).

    Linux branch: PLUGINHOST_DATA_DIR override wins (paths.cxx:71-72); otherwise
    XDG_DATA_HOME/PluginHost/data, else $HOME/.local/share/PluginHost/data.
    """
    override = os.environ.get("PLUGINHOST_DATA_DIR")
    if override:
        return override
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return os.path.join(xdg, "PluginHost", "data")
    home = os.environ.get("HOME", ".")
    return os.path.join(home, ".local", "share", "PluginHost", "data")


def _created_line(lines):
    """The last `webhost|created|hello|` line, as (docToken, count) or None."""
    for line in reversed(lines):
        m = re.search(r"\|webhost\|created\|hello\|([^|]+)\|count=(\d+)", line)
        if m:
            return m.group(1), int(m.group(2))
    return None


def run():
    mark = harness.log_mark()
    office = harness.Office().start()
    results = {}
    doc = None
    try:
        # 1. Create, save, and close a Calc document. harness.py has no save
        # helper, so storeAsURL is called directly with an explicit calc8 filter.
        doc = office.new_document("calc")
        tmpdir = tempfile.mkdtemp(prefix="stage9-")
        save_path = os.path.join(tmpdir, "stage9doc.ods")
        url = "file://" + save_path  # LibreOffice normalizes this to file:///...
        prop = office.uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        prop.Name = "FilterName"
        prop.Value = "calc8"
        doc.storeAsURL(url, (prop,))
        saved_url = doc.getURL()
        doc.close(True)
        doc = None

        # 2. AFTER office start and BEFORE reopening the saved doc: pre-create
        # the LEGACY data dir (plugin_panel.cxx migrates it at attach time).
        token = path_token(saved_url)
        legacy_key = legacy_path_token(saved_url)
        data_root = plugin_data_root()
        old_dir = os.path.join(data_root, "hello", legacy_key)
        new_dir = os.path.join(data_root, "hello", token)
        os.makedirs(old_dir, exist_ok=True)
        with open(os.path.join(old_dir, "probe.txt"), "w", encoding="utf-8") as f:
            f.write("legacy")

        # 3. Reopen the saved document, activate, and attach the plugin deck.
        reopen_mark = harness.log_mark()
        doc = office.desktop.loadComponentFromURL(saved_url, "_blank", 0, ())
        frame = doc.getCurrentController().getFrame()
        frame.activate()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")

        created = harness.wait_for_new_log(
            reopen_mark, lambda l: "|webhost|created|hello|" in l, timeout=30)
        if not created:
            raise RuntimeError("no webhost|created|hello| line after reopening")
        created_token, count = _created_line(created)

        migrated = harness.wait_for_new_log(
            reopen_mark, lambda l: "|panel|data-dir-migrated|" in l, timeout=30)
        migration_failed = [l for l in harness.read_log_lines()[reopen_mark:]
                            if "|panel|data-dir-migration-failed|" in l
                            or "|panel|data-dir-migration-collision|" in l
                            or "|panel|data-dir-migration-query-failed|" in l]

        results["savedUrl"] = saved_url
        results["expectedToken"] = token
        results["legacyKey"] = legacy_key
        results["dataRoot"] = data_root
        results["createdToken"] = created_token
        results["count"] = count
        results["savedTokenUsed"] = (created_token == token
                                     and not created_token.startswith("unsaved-0x")
                                     and created_token != "untitled")
        results["countIs1"] = count == 1
        results["migratedLine"] = migrated[-1] if migrated else None
        results["probeInNewDir"] = os.path.isfile(os.path.join(new_dir, "probe.txt"))
        results["oldDirGone"] = not os.path.exists(old_dir)
        results["noMigrationFailureLines"] = not migration_failed

        # UNO still responsive on the reopened document.
        results["docAlive"] = doc.getSheets().getCount() >= 1
    finally:
        if doc is not None:
            try:
                doc.close(True)
            except Exception:  # noqa: BLE001 - best effort during teardown
                pass
        office.stop()

    print(json.dumps(results, indent=2))
    return all([results.get("savedTokenUsed"), results.get("countIs1"),
                results.get("migratedLine"), results.get("probeInNewDir"),
                results.get("oldDirGone"), results.get("noMigrationFailureLines"),
                results.get("docAlive")])


if __name__ == "__main__":
    result = run()
    print("stage9:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
