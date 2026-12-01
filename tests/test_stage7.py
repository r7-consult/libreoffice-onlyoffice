"""Stage 7 gate: a renderer crash is recovered once, then reported in the panel.

Linux (WebKitGTK): kill the WebKitWebProcess descendants of soffice.
  1. plugin loads (one `webhost|created`);
  2. first kill -> `webhost|process-terminated`, `webhost|renderer-reload`, then `webhost|loaded`;
  3. second kill -> `webhost|recovery-exhausted` and `webhost|failure-page` (visible message, not a blank view);
  4. LibreOffice still answers UNO and no second `webhost|created` appeared.
Windows (WebView2) keeps the process-list branch, but the pass condition is the same.
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def _ps():
    out = subprocess.run(["ps", "-eo", "pid=,ppid=,args="], capture_output=True, text=True, timeout=30)
    rows = []
    for line in out.stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            rows.append((int(parts[0]), int(parts[1]), parts[2]))
    return rows


def kill_linux_web_processes(root_pid):
    children = {}
    for pid, ppid, args in _ps():
        children.setdefault(ppid, []).append((pid, args))
    killed, stack = [], [root_pid]
    while stack:
        for pid, args in children.get(stack.pop(), []):
            if "WebKitWebProcess" in args:
                killed.append(pid)
            stack.append(pid)
    for pid in killed:
        try:
            os.kill(pid, 9)
        except OSError:
            pass
    return killed


def kill_windows_webview_processes():
    script = (
        "Get-CimInstance Win32_Process -Filter \"Name='msedgewebview2.exe'\" | "
        "Where-Object { $_.CommandLine -like '*PluginHost*data*' } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force; $_.ProcessId }"
    )
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                         capture_output=True, text=True, timeout=60)
    return [line for line in out.stdout.split() if line.isdigit()]


def run():
    mark = harness.log_mark()
    office = harness.Office().start()
    ok = False
    try:
        doc = office.new_document("writer")
        frame = doc.getCurrentController().getFrame()
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")
        if not harness.wait_for_new_log(
                mark, lambda l: "|webhost|created|" in l and "count=1" in l, timeout=30):
            print("stage7: plugin never started")
            return False
        if not harness.wait_for_new_log(mark, lambda l: "|webhost|loaded" in l, timeout=30):
            print("stage7: plugin page never loaded")
            return False

        first_kill_mark = harness.log_mark()
        kill = kill_windows_webview_processes if os.name == "nt" else \
            (lambda: kill_linux_web_processes(office.proc.pid))
        killed1 = kill()
        print("stage7 killed:", killed1)
        terminated = harness.wait_for_new_log(
            first_kill_mark, lambda l: "|webhost|process-terminated" in l, timeout=30)
        reloaded = harness.wait_for_new_log(
            first_kill_mark, lambda l: "|webhost|renderer-reload" in l, timeout=30)
        recovered = harness.wait_for_new_log(
            first_kill_mark, lambda l: "|webhost|loaded" in l, timeout=45)

        second_kill_mark = harness.log_mark()
        killed2 = kill()
        print("stage7 killed again:", killed2)
        exhausted = harness.wait_for_new_log(
            second_kill_mark, lambda l: "|webhost|recovery-exhausted" in l, timeout=45)
        page = harness.wait_for_new_log(
            second_kill_mark, lambda l: "|webhost|failure-page" in l, timeout=30)

        alive = doc.getText() is not None
        created = [l for l in harness.read_log_lines()[mark:] if "|webhost|created|" in l]
        ok = (bool(killed1) and bool(killed2) and bool(terminated) and bool(reloaded)
              and bool(recovered) and bool(exhausted) and bool(page) and alive and len(created) == 1)
        print("stage7 terminated:", bool(terminated), "reloaded:", bool(reloaded),
              "recovered:", bool(recovered), "exhausted:", bool(exhausted),
              "failure-page:", bool(page), "alive:", alive, "created:", len(created))
        doc.close(True)
    finally:
        office.stop()
    return ok


if __name__ == "__main__":
    result = run()
    print("stage7:", "PASS" if result else "FAIL")
    sys.exit(0 if result else 1)
