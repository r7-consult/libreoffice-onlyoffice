"""Item-102 diagnostic: vary only the third Calc opener (remote UNO or same-profile IPC).

The original GetSelectedText gate (receipt `selected.ptwZ`) aborted on its third remote
UNO open, after a multi-cell case and a single-cell tab case. This control instead tests
the same single-cell newline on all three documents and verifies each disappears from the
desktop after close. Passing one arm does not establish that the original gate is fixed.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402
from test_get_selected_text import PLUGIN, _close, _open_deck_and_wait  # noqa: E402
from test_upstream_datepicker import current_calc, open_calc_via_ipc  # noqa: E402

VALUE = "a\nb"  # embedded newline: single-cell reply must be byte-for-byte


def _exercise(office, doc, label, mark):
    """Seed VALUE in D11 and select it, exactly the original gate's single-cell newline case.

    The fixture reads the live selection and writes its three replies into A1/A2/A3, so the
    seeded cell must not be one of those.
    """
    sheet = harness.sheet(doc)
    sheet.getCellRangeByName("D11").setString(VALUE)
    controller = doc.getCurrentController()
    assert controller.select(sheet.getCellRangeByName("D11")), f"{label}: could not select D11"
    frame = controller.getFrame()
    frame.activate()
    _open_deck_and_wait(office, frame, mark)
    # The fixture writes its replies into A1/A2/A3; the single-cell reply must be byte-for-byte.
    report = harness.wait_cell(doc, "A1", "sep=", timeout=40)
    assert report == "sep=" + json.dumps(VALUE), f"{label}: A1 reply {report!r}"
    return report


def _open_remote(office):
    if current_calc(office) is not None:
        raise RuntimeError("a spreadsheet was already open; this arm expects remote UNO opens only")
    return office.new_document("calc")


def _close_checked(office, doc, label):
    """Close and prove the model is gone, not just that close() returned."""
    doc.setModified(False)
    doc.close(True)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if current_calc(office) is None:
            return
        time.sleep(0.1)
    raise RuntimeError(f"{label}: Calc still on the desktop 10 seconds after close")


def run(third_open):
    assert "PLUGINHOST_TEST_MODE" not in os.environ, "Run without native test hooks"
    assert os.environ.get("PLUGINHOST_PLUGIN") == PLUGIN, f"Set PLUGINHOST_PLUGIN={PLUGIN}"
    assert os.environ.get("PLUGINHOST_LOG"), "Set PLUGINHOST_LOG"
    if third_open not in ("uno", "ipc"):
        raise ValueError(f"--third-open must be uno or ipc, got {third_open!r}")
    results = {}
    with harness.checked_office(timeout=90) as office:
        for index in (1, 2, 3):
            label = f"open{index}"
            mark = harness.log_mark()
            doc = (open_calc_via_ipc(harness, office) if index == 3 and third_open == "ipc"
                   else _open_remote(office))
            try:
                results[label] = _exercise(office, doc, label, mark)
            except BaseException:
                _close(doc)  # Best effort only when the arm has already failed.
                raise
            _close_checked(office, doc, label)
    print(json.dumps({"third_open": third_open, "results": results}, indent=2))
    return True


def _parse(argv):
    mode = "uno"
    for arg in argv:
        if arg.startswith("--third-open="):
            mode = arg.split("=", 1)[1]
        else:
            raise SystemExit(f"unknown argument {arg!r}")
    return mode


if __name__ == "__main__":
    try:
        run(_parse(sys.argv[1:]))
    except (RuntimeError, AssertionError, ValueError) as err:
        sys.exit(f"get_selected_text_thirdopen: FAIL: {err}")
    print("get_selected_text_thirdopen: PASS")
