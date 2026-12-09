"""Run with the prebuilt office's Python and the Date Picker harness environment."""

import argparse
import os
from pathlib import Path
from unittest.mock import patch

import test_upstream_datepicker as datepicker


def run(cycle_action=False):
    mode = "cycle action" if cycle_action else "desktop"
    expected_case = "default" if cycle_action else "desktop first"
    sentinel = AssertionError(f"Injected failure after the first {mode} Date Picker exercise")
    crash_dir = Path(os.environ["PLUGINHOST_PROFILE_DIR"]).resolve() / "crash"
    existing_dumps = {dump.name for dump in crash_dir.glob("*.dmp")}
    exercise_case = datepicker.exercise_case
    process = None

    def fail_after_first(harness, office, doc, case, mark, *, desktop=False):
        nonlocal process
        exercise_case(harness, office, doc, case, mark, desktop=desktop)
        assert case == expected_case and desktop == (not cycle_action), (
            f"Unexpected Date Picker case: {case}, desktop={desktop}"
        )
        assert doc.isModified(), "Expected a dirty first Calc fixture before injecting the failure"
        process = office.proc
        assert process is not None and process.poll() is None, "Expected a running owned office process"
        raise sentinel

    with patch.object(datepicker, "exercise_case", fail_after_first):
        try:
            if cycle_action:
                datepicker.run("action", 1)
            else:
                datepicker.run("desktop")
        except AssertionError as error:
            if error is not sentinel:
                raise
        else:
            raise AssertionError("Expected the injected Date Picker failure to escape")

    status = process.poll()
    assert status == 0, f"Expected a normal exit of the owned office process, got {status!r}"
    new_dumps = sorted({dump.name for dump in crash_dir.glob("*.dmp")} - existing_dumps)
    assert not new_dumps, f"Unexpected new office crash dumps: {new_dumps}"
    print(f"PASS Date Picker {mode} failure cleanup", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-action", action="store_true")
    run(parser.parse_args().cycle_action)
