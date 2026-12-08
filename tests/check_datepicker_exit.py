"""Exercise the shared office shutdown gate without loading UNO."""

from contextlib import redirect_stderr
from io import StringIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import Mock, patch

# The stage runner uses -I, so it does not add this script's directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
with (
    patch.dict(os.environ, {"LO_PROGRAM": str(Path(__file__).resolve().parent)}, clear=True),
    patch.dict(sys.modules, {"uno": ModuleType("uno")}),
):
    import harness


def check_run(status, *, stale=False, new=False, startup_error=None, body_error=None,
              stop_error=None, poll_error=None):
    with TemporaryDirectory() as profile:
        crash_dir = Path(profile) / "crash"
        crash_dir.mkdir()
        if stale:
            (crash_dir / "stale.dmp").touch()

        office = Mock()
        proc = Mock()
        proc.poll.side_effect = poll_error
        office.proc = None

        def start(timeout):
            office.proc = proc
            if startup_error is not None:
                raise startup_error

        def stop():
            office.proc = None
            proc.poll.return_value = status
            if new:
                (crash_dir / "fresh.dmp").touch()
            if stop_error is not None:
                raise stop_error

        office.start.side_effect = start
        office.stop.side_effect = stop
        body = Mock(side_effect=body_error)
        stderr = StringIO()
        with (
            patch.object(harness, "Office", return_value=office),
            patch.dict(os.environ, {"PLUGINHOST_PROFILE_DIR": profile}),
            redirect_stderr(stderr),
        ):
            error = None
            try:
                with harness.checked_office() as started:
                    body(started)
            except Exception as exc:
                error = exc

        office.start.assert_called_once_with(timeout=30)
        office.stop.assert_called_once_with()
        if startup_error is not None:
            body.assert_not_called()
        else:
            body.assert_called_once_with(office)
        original_error = startup_error or body_error or stop_error or poll_error
        expected_dumps = ["fresh.dmp"] if new else []
        details = f"status={status}, new dumps={expected_dumps}"
        diagnostics = stderr.getvalue()
        if startup_error is not None or (body_error is None and stop_error is not None):
            proc.poll.assert_not_called()
        else:
            proc.poll.assert_called_once_with()
        if original_error is not None:
            assert error is original_error, error
            if stop_error is not None and stop_error is not original_error:
                assert str(stop_error) in diagnostics, diagnostics
            if body_error is not None:
                expected = str(poll_error) if poll_error is not None else details
                assert expected in diagnostics and "stale.dmp" not in diagnostics, diagnostics
        elif status != 0 or new:
            assert isinstance(error, RuntimeError), error
            assert details in str(error), error
        else:
            assert error is None, error


class UnoLikeError(Exception):
    """PyUNO forwards Python attribute writes to the remote UNO struct."""
    def __setattr__(self, name, value):
        if name == "__traceback__":
            raise TypeError("traceback cannot be converted to a UNO type")
        super().__setattr__(name, value)


if __name__ == "__main__":
    check_run(134, new=True, body_error=UnoLikeError("Binary URP bridge disposed"))
    check_run(0)
    check_run(0, stale=True)
    check_run(0, stale=True, new=True)
    check_run(1)
    check_run(-11)
    check_run(None)
    check_run(0, startup_error=RuntimeError("startup failed"))
    check_run(0, startup_error=RuntimeError("startup failed"), stop_error=OSError("stop failed"))
    check_run(0, body_error=ValueError("case failed"))
    check_run(-11, stale=True, new=True, body_error=ValueError("case failed"))
    check_run(-11, new=True, body_error=ValueError("case failed"), stop_error=OSError("stop failed"))
    check_run(0, body_error=ValueError("case failed"), poll_error=OSError("poll failed"))
    check_run(0, poll_error=OSError("poll failed"))
    check_run(0, stop_error=OSError("stop failed"))
    print("PASS shared office shutdown gate")
