#!/usr/bin/env python3
"""Headless runner for the tests of one card (PLAN_FULL_API section 5, F5).

Run:  python -I tests/run_member.py --card cards/todo/<name>.md
      (scripts/check_card.py runs this command; its exit code decides PASS or FAIL)
      python -I tests/run_member.py --test tests/members/cell/Api/GetActiveSheet.js [more test files]
      python -I tests/run_member.py --all          (every tests/members/**/*.js, for example the ten pilot members)
      Add  --oxt dist/<file>.oxt  to choose the extension package (default: the newest dist/*.oxt).

For each test file (from the card's "Tests:" line, --test or --all) it:
  0. installs the .oxt into the fresh profile with unopkg (the profile is new, so nothing is installed otherwise),
  1. starts LibreOffice headless with a private user profile and a socket listener on the port,
  2. opens a blank fixture document for the area (tests/members/<area>/...), makes it the active document, and fills it
     from the optional seed file next to the test (<test>.seed.json, see apply_seed),
  3. calls the TestRunner service (org.example.pluginhost.TestRunner, planned in PLAN_FULL_API F5) with the
     test source, which runs setup and run inside the engine and returns the result as JSON,
  4. compares {"value": ...} with tests/expected/<id>.json.

Expectations are never written here. A missing expectation is a failure.

Exit codes:
  0  every test passed
  1  at least one test failed, or has no expectation
  2  the runner cannot run here: LibreOffice, unopkg, the .oxt, the uno module or the TestRunner service is missing

Settings (environment variables, all optional):
  LO_PROGRAM          LibreOffice program folder with soffice and the uno module.
                      Default: C:\\Program Files\\LibreOffice\\program
  PLUGINHOST_API_DIR  folder with api_shim.js, bridge.js and bridge_allowlist.json. Default: extension\\js of this repo.
  PLUGINHOST_TEST_PORT  UNO socket port. Default: 2083.

Not verified yet: this file has not been run. It needs the build machine, the TestRunner service and LibreOffice.
"""

import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICE = "org.example.pluginhost.TestRunner"
EXPECTED_DIR = os.path.join(ROOT, "tests", "expected")
FACTORY_BY_AREA = {
    "cell": "private:factory/scalc",
    "word": "private:factory/swriter",
    "slide": "private:factory/simpress",
}
DEFAULT_LO_PROGRAM = r"C:\Program Files\LibreOffice\program" if os.name == "nt" else "/usr/lib/libreoffice/program"
DEFAULT_PORT = 2083
CONNECT_TIMEOUT_S = 60


def exit_cannot_run(message):
    print("CANNOT RUN: " + message)
    sys.exit(2)


def parse_card(path):
    """Reads 'Key: value' lines of a card. Returns a dict with the Tests list and the Members list."""
    fields = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"^([A-Za-z ]+):\s*(.*)$", line.strip())
            if m:
                fields[m.group(1).strip()] = m.group(2).strip()
    tests = [t.strip() for t in fields.get("Tests", "").split(",") if t.strip()]
    if not tests:
        print("FAIL card has no Tests line: " + path)  # a bad card is a failure (1), not "cannot run" (2)
        sys.exit(1)
    return {"tests": tests, "members": fields.get("Members", "")}


def area_of(test_rel):
    """tests/members/<area>/<class>/<file>.js -> area. Falls back to 'common'."""
    parts = test_rel.replace("\\", "/").split("/")
    if len(parts) >= 3 and parts[0] == "tests" and parts[1] == "members":
        return parts[2]
    return "common"


def load_test(test_rel):
    """Returns (id, source) of one test file. The file must define TEST with an id."""
    path = os.path.join(ROOT, test_rel)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(r'\bid:\s*"([^"]+)"', text)
    if not m:
        raise ValueError("test has no id: " + test_rel)
    return m.group(1), text


def driver_source(test_text):
    """The engine evaluates this expression; it must return a value, not a function."""
    return "(function () {\n" + test_text + "\nreturn TEST.run(TEST.setup(Api));\n})()"


def expected_value(test_id):
    path = os.path.join(EXPECTED_DIR, test_id + ".json")
    if not os.path.exists(path):
        return None, "no expectation at tests/expected/" + test_id + ".json"
    with open(path, encoding="utf-8") as fh:
        return json.load(fh), None


def start_office(lo_program, port, profile_dir):
    """Starts soffice headless with a socket listener and its own user profile.

    The private profile matters: with the default profile a running LibreOffice of the same user would take the command
    line over and exit, and the instance we connect to would not have our environment (PLUGINHOST_TEST_SERVICE).
    """
    soffice = os.path.join(lo_program, "soffice.exe" if os.name == "nt" else "soffice")
    if not os.path.exists(soffice):
        exit_cannot_run("soffice not found in " + lo_program + " (set LO_PROGRAM)")
    accept = "--accept=socket,host=localhost,port=%d;urp;StarOffice.ComponentContext" % port
    profile = "-env:UserInstallation=" + pathlib.Path(profile_dir).as_uri()
    return subprocess.Popen([soffice, "--headless", "--norestore", "--nologo", "--nodefault", profile, accept])


def connect(port):
    import uno  # provided by LibreOffice's program folder, see main()

    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
    url = "uno:socket,host=localhost,port=%d;urp;StarOffice.ComponentContext" % port
    deadline = time.time() + CONNECT_TIMEOUT_S
    last = None
    while time.time() < deadline:
        try:
            return resolver.resolve(url)
        except Exception as exc:  # the office is still starting
            last = exc
            time.sleep(1)
    exit_cannot_run("no LibreOffice on port %d after %d s: %s" % (port, CONNECT_TIMEOUT_S, last))


def open_fixture(desktop, area):
    factory = FACTORY_BY_AREA.get(area, FACTORY_BY_AREA["cell"])
    return desktop.loadComponentFromURL(factory, "_blank", 0, ())


def activate_fixture(desktop, doc):
    """Makes the fixture the desktop's current component, as the engine's activeModel() reads it.

    Headless, the frame is activated by posted focus events, so right after loadComponentFromURL the current component
    can still be another (or no) document. XFrameImpl::activate() (framework/source/services/frame.cxx) sets the
    desktop's active frame synchronously through xParent->setActiveFrame(this) when the frame was inactive, and a frame
    that is already active was set earlier. The poll below is only a guard.
    """
    doc.getCurrentController().getFrame().activate()
    deadline = time.time() + 5
    while time.time() < deadline:
        current = desktop.getCurrentComponent()
        if current is not None and current == doc:
            return
        time.sleep(0.1)
    raise RuntimeError("the fixture document did not become the desktop's current component within 5 s")


def apply_seed(doc, area, test_rel):
    """Fills the fixture from <test>.seed.json, if it exists. It is plain UNO, independent of the code under test.

    Calc:    {"cells": {"A1": 1, "B1": "x"}}       cells of the first sheet; a number or a string each
    Writer:  {"paragraphs": ["first", "second"]}   the blank document is filled with these paragraphs
    """
    seed_path = os.path.join(ROOT, os.path.splitext(test_rel)[0] + ".seed.json")
    if not os.path.exists(seed_path):
        return
    with open(seed_path, encoding="utf-8") as fh:
        seed = json.load(fh)
    if area == "cell":
        sheet = doc.getSheets().getByIndex(0)
        for addr, value in seed.get("cells", {}).items():
            cell_value = float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else str(value)
            sheet.getCellRangeByName(addr).setDataArray(((cell_value,),))
    elif area == "word":
        text = doc.getText()
        cursor = text.createTextCursor()
        for i, paragraph in enumerate(seed.get("paragraphs", [])):
            if i:
                text.insertControlCharacter(cursor, 0, False)  # com.sun.star.text.ControlCharacter.PARAGRAPH_BREAK
            text.insertString(cursor, paragraph, False)


def run_one(runner, desktop, area, test_rel):
    """Returns (passed, message) for one test file."""
    test_id, test_text = load_test(test_rel)
    expected, missing = expected_value(test_id)
    if missing:
        return False, test_id + ": " + missing
    doc = open_fixture(desktop, area)
    import uno  # on sys.path since main() added the LibreOffice program folder

    try:
        activate_fixture(desktop, doc)
        apply_seed(doc, area, test_rel)
    except Exception as exc:
        try:
            doc.close(True)
        except Exception:
            pass
        return False, test_id + ": cannot prepare the fixture: " + str(exc)

    try:
        raw = uno.invoke(runner, "run", (driver_source(test_text), "{}"))
    except Exception as exc:
        return False, test_id + ": engine error: " + str(exc)
    finally:
        try:
            doc.close(True)
        except Exception:
            pass
    try:
        actual = json.loads(raw)
    except (TypeError, ValueError):
        return False, test_id + ": result is not JSON: " + repr(raw)[:120]
    if actual != expected:
        return False, test_id + ": expected %s, got %s" % (json.dumps(expected), json.dumps(actual))
    return True, test_id + ": value matches"


def find_oxt(explicit):
    """The .oxt to install: --oxt, else the newest dist/*.oxt. Exit 2 when there is none."""
    if explicit:
        path = explicit if os.path.isabs(explicit) else os.path.abspath(explicit)
        if not os.path.isfile(path):
            exit_cannot_run("the .oxt given with --oxt does not exist: " + path)
        return path
    candidates = sorted(pathlib.Path(ROOT, "dist").glob("*.oxt"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        exit_cannot_run("no extension package: build one (scripts/pack.sh) so that dist/*.oxt exists, or pass --oxt")
    return str(candidates[0])


def install_extension(lo_program, profile_uri, oxt):
    """unopkg add into the runner's own profile. Exit 2 if unopkg is missing or fails."""
    unopkg = os.path.join(lo_program, "unopkg.com" if os.name == "nt" else "unopkg")
    if os.name == "nt" and not os.path.exists(unopkg):
        unopkg = os.path.join(lo_program, "unopkg.exe")
    if not os.path.exists(unopkg):
        exit_cannot_run("unopkg not found in " + lo_program + " (set LO_PROGRAM)")
    cmd = [unopkg, "add", "--suppress-license", "-env:UserInstallation=" + profile_uri, oxt]
    try:
        done = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired) as exc:
        exit_cannot_run("unopkg could not run: " + str(exc))
    if done.returncode != 0:
        exit_cannot_run("unopkg add failed (exit %d) for %s:\n%s" % (done.returncode, oxt, done.stdout))
    print("installed " + os.path.basename(oxt) + " into the test profile")


def all_test_files():
    base = pathlib.Path(ROOT, "tests", "members")
    return sorted(p.relative_to(ROOT).as_posix() for p in base.rglob("*.js"))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--card", help="path of the card, for example cards/todo/cell-ApiRange-03.md")
    ap.add_argument("--test", nargs="+", metavar="FILE", help="run these test files, for example tests/members/cell/Api/GetActiveSheet.js")
    ap.add_argument("--all", action="store_true", help="run every test file under tests/members/")
    ap.add_argument("--oxt", help="extension package to install (default: newest dist/*.oxt)")
    args = ap.parse_args(argv)
    if sum(1 for x in (args.card, args.test, args.all) if x) != 1:
        ap.error("give exactly one of --card, --test, --all")

    if args.card:
        card = parse_card(os.path.join(ROOT, args.card) if not os.path.isabs(args.card) else args.card)
    elif args.test:
        card = {"tests": [os.path.relpath(os.path.abspath(t), ROOT).replace("\\", "/") for t in args.test], "members": ""}
    else:
        card = {"tests": all_test_files(), "members": ""}
        if not card["tests"]:
            print("FAIL no test files under tests/members/")
            return 1
    oxt = find_oxt(args.oxt)

    lo_program = os.environ.get("LO_PROGRAM", DEFAULT_LO_PROGRAM)
    try:
        port = int(os.environ.get("PLUGINHOST_TEST_PORT", DEFAULT_PORT))
    except ValueError:
        exit_cannot_run("PLUGINHOST_TEST_PORT is not a number")
    os.environ.setdefault("PLUGINHOST_API_DIR", os.path.join(ROOT, "extension", "js"))
    # Test-only switch: without it the TestRunner service is not created (see docs/TEST_RUNNER.md).
    os.environ["PLUGINHOST_TEST_SERVICE"] = "1"
    if not os.path.isdir(lo_program):
        exit_cannot_run("LibreOffice program folder not found: " + lo_program + " (set LO_PROGRAM)")
    sys.path.insert(0, lo_program)
    if hasattr(os, "add_dll_directory"):  # Windows, Python 3.8+: pyuno needs the DLLs of the program folder
        os.add_dll_directory(lo_program)
    try:
        import uno  # noqa: F401  (checked here so that a missing module is exit 2, not a traceback with exit 1)
    except ImportError as exc:
        exit_cannot_run("the uno module cannot be imported from " + lo_program + ": " + str(exc))

    profile_dir = tempfile.mkdtemp(prefix="pluginhost-lo-")
    office = None
    desktop = None
    results = []
    try:
        install_extension(lo_program, pathlib.Path(profile_dir).as_uri(), oxt)
        office = start_office(lo_program, port, profile_dir)
        ctx = connect(port)
        smgr = ctx.ServiceManager
        runner = smgr.createInstanceWithContext(SERVICE, ctx)
        if runner is None:
            exit_cannot_run("service " + SERVICE + " is not registered: build with -DPH_TEST_HOOKS=ON (see docs/TEST_RUNNER.md)")
        desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)

        for test_rel in card["tests"]:
            area = area_of(test_rel)
            try:
                ok, msg = run_one(runner, desktop, area, test_rel)
            except Exception as exc:  # OSError, ValueError, and UNO exceptions: this test fails, the others still run
                ok, msg = False, test_rel + ": " + str(exc)
            results.append(ok)
            print(("PASS " if ok else "FAIL ") + msg)
    finally:
        try:
            if desktop is not None:
                desktop.terminate()
        except Exception:
            pass
        try:
            if office is not None:
                office.wait(timeout=15)
        except Exception:
            office.terminate()
        shutil.rmtree(profile_dir, ignore_errors=True)
    passed = sum(results)
    print("PASS %d/%d" % (passed, len(results)) if all(results) else "FAIL %d/%d" % (passed, len(results)))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
