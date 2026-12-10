# Results: prototype P-1 (Linux scope)

Status on 2026-12-02: Linux, undocked WebKitGTK prototype. The historical matrix below spans different test builds. It is not a full certification of the current OXT. Receipt of plugin traffic, an interceptor attaching, and a user completing an action are distinct outcomes.

### Linux target 7.5.3.2

Built with the official 7.5.3.2 x86_64 SDK and type registries, test hooks OFF, then installed with that version's `unopkg` into isolated profiles. **Branch OXT SHA-256:** `3c6ced8e4ac29b88d9ddf7c100fc88cee0a96022ead23018887d09d451a24612`. Both the installer and the OXT require 7.5.3.2. The runtime confirmed registration. See [build instructions](LINUX_BUILD.md) and [physical action commands](TEST_MATRIX_LINUX_MACOS.md#repeat-a-gtk3x11-row). Tests used the unmodified `deploy/*.plugin` archives from marketplace revision `82f3349aaa9d6baa7201a4bf309d0763afd23cb8`, GTK3/X11, Xvfb and D-Bus.

| Action on 7.5.3.2 | Observation | Shutdown |
|---|---|---|
| Writer Text Highlighter: Apply, Revert | Only the second `mark` changed cyan → yellow → cyan; document language round-tripped and the prior edit remained independently undoable. | Exit 0; no new dump. An earlier concurrent test could not reach AT-SPI before Apply; the verified run used a private `XDG_RUNTIME_DIR`. |
| Calc Serbian Text Converter: Convert to Latin | B2 `Жена` → `Žena`, C2 remained the formula `="Жена"`, neighbours unchanged; one Undo and one Redo restored/reapplied the edit. | Exit 0; no new dump. |
| Calc Date Picker: ISO Insert date | Numeric dates in B3:D3, one Undo, saved ODS reopened with dates and E3 formula intact. | **FAIL after document checks**: Office exited 134, new dump `08ff4b90-dfb2-4595-e81469ae-323b0c35.dmp`. |

Local receipts: `build/lo753target/final-{highlight-private,serbian,date}.capture`; final OXT: `build/lo753target/dist-7.5.3.2/pluginhost-linux_x86_64.oxt`. The first Date Picker failure (`055cf647…`, dump `50257f10-8092-4515-c35061b8-d4fb4295.dmp`) had signal 11 with the exception instruction in `libatk-1.0.so.0` following accessibility warnings during close. Checking the GTK parent before attempting to dock eliminates the invalid GtkPlug attempt, **not** this shutdown fault. A generic-VCL diagnostic in a fresh profile did not reach a plugin handshake. No clean-exit claim for Date Picker or blanket 7.5 API compatibility.

### LibreOffice 7.5.3.2: both Linux packages refused at installation (2026-12-09)

Tested with the [official Linux x86_64 DEB archive](https://downloadarchive.documentfoundation.org/libreoffice/old/7.5.3.2/deb/x86_64/LibreOffice_7.5.3.2_Linux_x86-64_deb.tar.gz), build ID `9f56dff12ba03b9acd7730a5a481eea045e468f3`. Its own `unopkg` ran under Xvfb with a fresh user profile per package. Both unmodified OXTs declare `LibreOffice-minimal-version="7.6"` in `description.xml` (the dependency element's `value`).

| Package | SHA-256 | `unopkg add` on 7.5.3.2 |
|---|---|---|
| `dist/pluginhost-linux_x86_64.oxt` | `9c078c3b4fd21baedf075d65f6c48a97d23d053f26d027c09e157da8215ddda9` | Exit 1: `unsatisfied dependencies` |
| Text Highlighter demo candidate | `622897dc76e3a5440842c9b48e52f1ee0164b7e6b62232bc867500ca50af51ca` | Exit 1: `unsatisfied dependencies` |

After the first refusal, `unopkg list org.example.pluginhost` reported `There is no such extension deployed`. This is a package installation result: neither Writer nor Calc plugin actions were reached. The project's installer also specifies a minimum of 7.6 in source; the native refusals above do not depend on that wrapper.

To reproduce, set `LO_PROGRAM` to the extracted **7.5.3.2** `program` directory and `OXT` to the absolute package path. From the repository root:

```sh
profile=$(mktemp -d)
profile_url=$(python3 scripts/profile-uri.py "$profile")
xvfb-run -a "$LO_PROGRAM/unopkg" "-env:UserInstallation=$profile_url" add --suppress-license "$OXT"
xvfb-run -a "$LO_PROGRAM/unopkg" "-env:UserInstallation=$profile_url" list org.example.pluginhost
```

### Linux Calc: install and reuse a prebuilt extension

Two negative controls distinguished a launcher failure from an extension failure. On 25.8.7.3, `install-linux.sh` targeting a new directory named `profile %41` passed a raw path in a file URL; `unopkg add` reported a configuration-layer parse error and aborted (134). Percent-encoding the URI let the **same binary and OXT** install in the intended directory. Separately, on an already installed 25.2.3.2 profile, `PH_INSTALL=0` with a nonexistent `PH_OXT` exited 1 before calling Calc.

**After the fix:** one complete install → reuse → remove round trip passed on each of 25.2.3.2 and 25.8.7.3 (private X11, unchanged hooks-off OXT `1401abfd…a103`). With no package at the supplied `PH_OXT`, the running Calc model reported the exact expected `profile %41 #é/user` directory. Activating its sidebar deck via UNO produced a Hello handshake; after Calc exited, `unopkg list` confirmed removal. The first 25.8 trial verified the path and handshake but the controller vetoed close; the complete run included dismissing the first-run Welcome dialog when present. This checks profile and extension selection, not a physical click, document edit or timing.

`python3 tests/check_linux_packaging.py` separately checks relative paths, identical URI arguments on install/launch/remove, missing-package refusal for installs, and reuse without an available `unopkg`. The stage script passed its no-office checks (source-dependent checks and live stages skipped).

**Reproduce on Linux** (run from the repository root with `LO_PROGRAM` set to the chosen prebuilt program directory):

```bash
export LIBREOFFICE="$LO_PROGRAM/soffice" UNOPKG="$LO_PROGRAM/unopkg"
export LD_LIBRARY_PATH="$LO_PROGRAM${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
scratch=$(mktemp -d)
export PH_PROFILE_DIR="$scratch/profile %41 #é"
bash scripts/install-linux.sh --profile "$PH_PROFILE_DIR"
PH_INSTALL=0 PH_OXT="$scratch/nonexistent.oxt" ./run-calc.sh
# Open Plugin Host in Calc, then quit the office before removing:
bash scripts/uninstall-linux.sh --profile "$PH_PROFILE_DIR"
```

### Calc: Date Picker through the desktop Start Center

The desktop test uses a prebuilt office on private GTK3/X11 with the hooks-off OXT and pinned Date Picker described below. It opens only the **first** sheet through office IPC. The transition under test is **Ctrl+W → Don’t Save → Calc Spreadsheet** in the Start Center, not a second invocation of `soffice --calc` or a remote UNO factory call. The save prompt is expected because the test seeded formulas, formats and notes before inserting the date. Calc may reuse the title `Untitled 1`; the title alone does not prove a new document.

| Prebuilt Linux office | Fresh profiles passing `--desktop-cycle` | Captures |
|---|---:|---|
| 25.8.7.3 | 2/2 | `9SzZ`, `AIot` |
| 25.2.3.2 | 1/1 | `ZZV5` |

Each run physically clicked **Insert date** twice, once on each document. On each sheet the test read the date from the widget, checked the numeric date and format in B3:D3 and untouched E3, sent **Ctrl+Z** to Calc, and verified the original cell snapshots and an empty Undo stack. The original UNO desktop reported **no** Calc model after discard; it then exposed a sheet with empty B3:E3 before reseeding. Both panels handshook and both commands returned OK. UNO supplied setup, deck activation and the document oracle; it did not send the measured keys or create the second document. No new minidumps in these profiles.

**Reproduce:** use the existing `run_action` helper below, with the same pinned `PLUGINHOST_PLUGINS_DIR`, `PLUGINHOST_PLUGIN=datepicker`, test mode unset and a free port:

```bash
run_action tests/test_upstream_datepicker.py --desktop-cycle
```

The ordinary four-case IPC gate also passed on 25.8 (`RxXL`); the static stage script passed with its normal LO-source and live-stage skips. Local evidence: `build/calc-evidence/datepicker/desktop/` (filtered results, host logs, status, pins and stage output). During discovery a scratch probe (`pMBC`) opened a blank second sheet but took its handshake log mark **after** the Start Center click and timed out; it is not counted as a pass or as an office crash. The final gate sets the mark **before** the click. These small samples verify the gesture, not a crash rate or a fix for the remote-UNO abort.

### Calc: Date Picker failure before Ctrl+W

On Linux 25.8.7.3 we injected an assertion after the real Insert date and Undo, while the first scratch sheet was still modified. **Before:** teardown opened “Save Document?” and the 65 s outer timeout expired (124) without reporting the assertion. **After:** the same control reported the original assertion (intentional script exit 1); the private office exited 0. Its measured `Office.stop()` call took 0.17 s, with no observed save prompt or forced kill. This single teardown interval is not a startup or throughput benchmark.

The fix clears the modified flag only on an exception before Ctrl+W on that test-owned sheet. It does not dismiss dialogs that are already open. Shortening the shared wait would not unblock the preceding synchronous `desktop.terminate()`; restarting the host would bypass the desktop transition under test.

With the same hooks-off OXT (`1401abfd…a103`) and clean Date Picker pin (`82f3349`), the permanent regression passed on **25.2.3.2 and 25.8.7.3**: the exact injected exception escaped and the owned process exited 0. The ordinary desktop cycle passed on 25.8, including physical discard and the second Insert/Undo. A separate remote-UNO `--cycle action 1` passed once on 25.8; it does not resolve item 14. The no-office stage script passed (source-dependent checks and live stages skipped). Local captures: `/tmp/ph-cleanup.a0sVY0/` (before/after controls: `25.8.7.3.tR2d`, `25.8.7.3.Ot8q`).

Reproduce with the same prebuilt, pin and private-profile `run_action` setup as the desktop test above:

```bash
run_action tests/test_datepicker_cleanup.py
run_action tests/test_upstream_datepicker.py --desktop-cycle
```

### Calc: close and reopen after Date Picker

The original 25.8.7.3 failure was a native abort **after** the first Insert date and Undo passed. The host logged panel disposal and browser hide; the UNO client lost its connection during `loadComponentFromURL("private:factory/scalc", …)`, before the next panel handshake. We kept the prebuilt office, hooks-off OXT (`1401abfd…a103`) and clean marketplace revision (`82f3349`) unchanged.

| 25.8.7.3, GTK3 on private X11 | Successful close → new Calc | What distinguishes this control |
|---|---:|---|
| Plain sheet | 5/5 + 8/8 | Same selected fixture, no panel or command |
| Open panel | 5/5 + 8/8 | Fresh Date Picker session, no command |
| Insert date and Undo | 5/5 + 8/8 | Physical click, verified cell changes and restoration |
| First reopen after Insert date and Undo | 5/5 | Five additional independent office processes and profiles, one transition each |

Each arm reused one office and read blank B3 on every reopened sheet; the second round reversed arm order. No new dumps in these runs. Passing all three arms does **not** close the intermittent crash.

**What the saved dump identifies.** A private LLDB unwind of `LM5c` (dump SHA-256 `69d4089ac5f05503874b95216e24fc242060a467971895d0449a35c51be24ff9`) shows the binary UNO bridge thread loading the new frame. While Calc queried clipboard formats for menu state, GTK entered a nested GLib loop; that loop dispatched WebKit work. WebKitGTK 2.50.6 (ELF build ID `8cb776b2780fefedd21213352a82023581d7ea6b`) called `abort`. Its binary identifies the check at `Source/WebKit/Shared/SessionState.h:78`: `WebKit::FrameState::~FrameState()` requires `WTF::RunLoop::mainSingleton().isCurrent()`. The false branch calls the abort helper (caller return offset `0x83e625`). This identifies the immediate thread violation, not which host change would prevent it or whether a desktop user opening a sheet encounters it.

**Which opener to use.** In a separate pair of 25.8 runs, a test-only probe logged PID and Linux thread ID at entry to `gtk_clipboard_wait_for_targets`. From the new-sheet request to verified blank B3:

| How the same office opened the sheet | Verified reopens | Clipboard waits on main thread | Clipboard waits off main thread |
|---|---:|---:|---:|
| Remote UNO `loadComponentFromURL` (`CmHs`) | 3/3 | 3 | 6 (two per reopen) |
| Same-profile `soffice --calc` via office IPC (`wDYe`) | 3/3 | 9 | 0 |

Both runs passed, but only remote UNO exercised the off-main clipboard path from the dump. This probe measures thread identity, not latency or the probability of a crash. A separate uninstrumented IPC trial also passed 3/3. The first scratch IPC script failed before opening a sheet (Python name error); it is not counted.

**Decision and verification.** The normal four-case Date Picker test now asks the running office to open Calc through IPC, then gets the new spreadsheet from the same UNO desktop. It issues one launch request per sheet, without restarting Calc or retrying failed opens. All four cases passed without instrumentation on both 25.2.3.2 (`iuv1`) and 25.8.7.3 (`9ICG`); neither profile produced a dump. The explicit `--cycle` controls still exercise the original remote-UNO path. No product code or OXT changed.

**Alternatives ruled out.** Reading visible controls without clicking produced 5/5 successful transitions, no commands and 5,937 ATK warnings. Scoping discovery to the visible plugin frame still produced 4,419 warnings in a passing four-case run; the failed run had none. Warning counts are not a crash oracle. There is no evidence here for per-document browser restarts or retrying failed closes.

**Reproduce:** use the `run_action` helper below with the prebuilt 25.8 office, the pinned marketplace `sdkjs-plugins/content` directory, `PLUGINHOST_PLUGIN=datepicker`, test mode unset and a free UNO port. Each invocation gets a fresh profile:

```bash
run_action tests/test_upstream_datepicker.py    # functional gate, office IPC
run_action tests/test_upstream_datepicker.py --cycle plain 5
run_action tests/test_upstream_datepicker.py --cycle panel 5
run_action tests/test_upstream_datepicker.py --cycle action 5
# One independent first-reopen trial:
run_action tests/test_upstream_datepicker.py --cycle action 1
```

Local evidence: `build/calc-evidence/datepicker/cycle/` contains run captures or summaries, artifact pins, the stage-test log, `LM5c-stack.txt` and `LM5c-assertion.txt`. The latter two are derived locally; no dump upload is needed.

### Calc: remote reopen versus clean office exit

With the unchanged hooks-off OXT `173ba153…9bf72`, the 25.8.7.3 direct-UNO control (`--cycle action 3`) verified three physical insertions, Undo and blank-sheet reopens without instrumentation (`RqY3`). A second, traced control (`kxMf`) passed all three transitions but recorded two off-main GTK clipboard waits per reopen. Neither produced a minidump. This reproduces the risky path, not the original abort.

We tested a third opener instead of adding it to the host: remote `DispatchHelper.executeDispatch(desktop, "private:factory/scalc", "_blank", …)` with `OnMainThread=True`. It avoids launching a second `soffice` command. All three reopens returned a blank B3; within their dispatch windows the probe saw 7 main-thread clipboard waits and no off-main waits. **The run still failed qualification:** after the last PASS it printed a fatal glibc assertion and wrote a new minidump, although the old test script exited 0. LLDB shows `VCLXAccessibleComponent::getAccessibleStateSet` via the GTK accessibility bridge on thread 1, not the WebKit stack from `LM5c`. This does not establish that dispatch caused the shutdown failure, or that it is faster than office IPC. Keep the existing IPC functional gate; do not promote the experiment or restart the browser on every close.

Local evidence: `/tmp/ph-date-next/25.8.7.3.RqY3`, `/tmp/ph-remote-next.lMHDDa/25.8.7.3.kxMf`, and `/tmp/ph-uno-dispatch-try/25.8.7.3.fArV` (dispatch capture, GTK counts, status and private dump). The derived stack is `/tmp/ph-remote-next.lMHDDa/dispatch-exit-stack.txt`. No dump was uploaded.

A separate harness defect was reproducible without changing the opener: with only the profile basename changed to `profile %41 # café`, extension registration succeeded but the office connection timed out after 30 seconds; an unexpected regular file named `profile` appeared beside the intended profile directory (`/tmp/ph-remote-next.lMHDDa/25.8.7.3.EZt1`). Office startup and the `--calc` IPC request now share one `Path.resolve().as_uri()` argument, matching the installer. This fixes profile addressing, not the native crash.

With that same profile basename and the new shutdown check, the ordinary IPC gate passed **4/4 cases on each release** (default, keep formatting, over cap, date origin). The owned office exited 0 on each; neither produced a dump or a stray `profile` file. Local runs: `/tmp/ph-remote-next.lMHDDa/{25.8.7.3.CPr5,25.2.3.2.3dyo}`. These were fresh profiles, not retries. The check compares dump names before startup and after shutdown; an old dump alone is not a failure. `python3 -I tests/check_datepicker_exit.py` covers a new dump even on exit 0, abnormal or incomplete exit, and preservation of the first test failure.

A separate 25.8 direct-UNO run on the same profile basename passed three action/reopen transitions and the shutdown check (`/tmp/ph-remote-next.lMHDDa/25.8.7.3.ilc9`, `--cycle action 3`); it did not reproduce the original abort.

To repeat the IPC check, use the `run_action` helper below with `PH_PROFILE_BASENAME='profile %41 # café'`. For each prebuilt, set `LO_PROGRAM`, export `PLUGINHOST_PLUGIN=datepicker` and `PLUGINHOST_PLUGINS_DIR` pointing to the pinned marketplace checkout’s `sdkjs-plugins/content`, unset `PLUGINHOST_TEST_MODE`, select a free `PLUGINHOST_PORT`, then run `run_action tests/test_upstream_datepicker.py` with the hooks-off OXT. Use the script’s exit status, not its last per-case PASS line.

### Calc: does the off-main clipboard wait require Plugin Host?

**No, on the tested 25.8.7.3 prebuilt.** We ran `--cycle plain 3` on private GTK3/X11 displays with AT-SPI enabled, once without the OXT and once with the hooks-off OXT (`173ba153…9bf72`). Before launch, `unopkg list` showed Plugin Host absent from the user, shared and bundled inventories in the first arm, and registered only in the user profile in the second. Neither arm activated the panel or sent a plugin command.

| Private profile (manual probe) | Verified blank-sheet reopens | Off-main waits per reopen | Office exit / new dumps |
|---|---:|---|---|
| No Plugin Host (`DsvC`) | 3/3 | 2, 2, 2 | 0 / none |
| Plugin Host installed (`BaVC`) | 3/3 | 2, 2, 2 | 0 / none |

We counted entries to `gtk_clipboard_wait_for_targets` only from `soffice.bin`, with Linux TID different from PID, between each `cycle plain N/3: new` and its matching PASS. A preliminary pair with a timestamped probe (`3fSt`, `Ljr8`) gave the same off-main counts. The extension is not necessary for this **wait**. Neither arm reproduced the WebKit **abort**, and neither measures latency or a desktop-user crash rate. Keep office IPC for functional tests; retain direct UNO to diagnose the original failure.

**Reproduce the two arms.** From the repo root, set `LO_PROGRAM` to the prebuilt's program directory and `PLUGINHOST_PORT` to a free port. Use the same binaries and port sequentially. The probe is manual, not part of the OXT or CI.

```bash
set -e
export LO_PROGRAM PLUGINHOST_PORT
unset PLUGINHOST_TEST_MODE LO_EXECUTABLE
probe=$(mktemp -d)
cc -shared -fPIC $(pkg-config --cflags gtk+-3.0) tests/trace_clipboard_wait.c -ldl -o "$probe/trace.so"
for arm in absent present; do (
  run="$probe/$arm"; mkdir -p "$run"; export PLUGINHOST_PROFILE_DIR="$run/profile"
  export PLUGINHOST_LOG="$run/host.log" PLUGINHOST_DATA_DIR="$run/data"
  export XDG_CONFIG_HOME="$run/config" XDG_CACHE_HOME="$run/cache" XDG_DATA_HOME="$run/data"
  export LD_LIBRARY_PATH="$LO_PROGRAM" LIBREOFFICE="$LO_PROGRAM/soffice" UNOPKG="$LO_PROGRAM/unopkg"
  if [[ $arm == present ]]; then bash scripts/install-linux.sh --profile "$run/profile" --oxt dist/pluginhost-linux_x86_64.oxt; fi
  profile=$(python3 scripts/profile-uri.py "$run/profile")
  for scope in user shared bundled; do
    flags=(); if [[ $scope != user ]]; then flags=(--"$scope"); fi
    "$UNOPKG" "-env:UserInstallation=$profile" list "${flags[@]}" >"$run/$scope.list"
    if [[ $arm == present && $scope == user ]]; then
      grep -A5 '^Identifier: org.example.pluginhost$' "$run/$scope.list" | grep -F 'is registered: yes'
    elif grep -Fq org.example.pluginhost "$run/$scope.list"; then exit 1; fi
  done
  timeout -k 5s 175s xvfb-run -a dbus-run-session -- env LD_PRELOAD="$probe/trace.so" \
    SAL_USE_VCLPLUGIN=gtk3 GDK_BACKEND=x11 SAL_ACCESSIBILITY_ENABLED=1 NO_AT_BRIDGE=0 GTK_MODULES=gail:atk-bridge \
    "$LO_PROGRAM/python" -u tests/test_upstream_datepicker.py --cycle plain 3 >"$run/live.capture" 2>&1
); done
```

**Failed-test diagnostics.** In a separate uninstrumented 25.8 run (`qcRg`), the real upstream Date Picker completed Insert date and Ctrl+Z before the test injected its assertion. The shared harness reported `Office shutdown after test failure: status=0, new dumps=[]`; the caller caught the original assertion by identity. Reproduce with `run_action tests/test_datepicker_cleanup.py` using the pinned Date Picker environment above. `python3 -I tests/check_datepicker_exit.py` separately exercises abnormal exit, a fresh dump and failures collecting diagnostics; none replaces the original test exception. Local captures, inventories and pins: `build/calc-evidence/datepicker/plain-host-control/`.

### Calc: ISO date persistence and the next plugin

The earlier ISO gate stopped at Undo. The updated `--iso-format` gate saves a temporary `calc8` ODS **after** the physical Insert date and **before** Undo. Saving leaves the original URL and Undo titles alone. Undo restores the original; the test closes it, opens the copy via office IPC and verifies a distinct model at the expected URL.

| Fresh profile / same hooks-off OXT | Linux 25.2.3.2 | Linux 25.8.7.3 |
|---|---|---|
| Reopened B3:D3 retained numeric type and date serial, ISO display and exact `YYYY-MM-DD` format, fill and notes. E3 retained its formula, value, display, format, fill and note. Format strings are resolved in each model, not compared by format ID. | PASS `GVQL` | PASS `sezx` |
| Add comment save → physical Ctrl+Z → reopen (shared save-copy helper) | PASS `LTNX` | PASS `L5cx` |

Both gates required office exit 0 and no new dump. Neither tests the Save dialog or XLSX. The hooks-off OXT was unchanged: `c62aa5074f61a2035151413d117919d8e59545c05454ccb46650cb50921ca1d1`. Reproduce with `run_action tests/test_upstream_datepicker.py --iso-format` or `run_action tests/test_upstream_calc_comment.py`, using each plugin’s environment below. Only the ISO Date Picker case adds disk I/O. Separately, one 25.8 process completed three direct-UNO action reopens (`kdRe`); this does not establish that the intermittent abort is fixed.

**Chinese Formatter baseline** (`chineseautoformattool`, clean marketplace pin `82f3349aaa9d6baa7201a4bf309d0763afd23cb8`). On the earlier package, 25.8 run `DlzG` opened the plugin but reported `method-error|AddToolbarMenuItem|method not supported: AddToolbarMenuItem`. B3 was unchanged; no conversion was executed. The page references remote SDK assets; the pin covers plugin files, not those assets.

Local run evidence: `build/calc-evidence/datepicker/ods-roundtrip/` (filtered captures, exit status, office versions, hashes and host logs).

### Calc: Chinese Formatter toolbar and Undo

The same Linux x86_64 OXT runs the unmodified formatter on both prebuilts. The detached WebKitGTK page renders the plugin’s flat toolbar buttons, including its text labels, hints and keyboard navigation. A physical click invokes the plugin’s registered action ID; document edits still go through the native permission gate. A native ribbon would need additional registration and teardown; a context-menu shortcut would not exercise the requested button. No general ribbon, icon or child-window support is implied.

| Gate, using fresh profiles | 25.2.3.2 | 25.8.7.3 |
|---|---|---|
| Hooks off: physical **Force Full-width** converted B3:C3 from `你好,世界!`, `中文?` to `你好，世界！`, `中文？`. Text types, selected note and formatting survived; D3 retained its formula, value, note and format. Physical Ctrl+Z and Ctrl+Y restored exact snapshots, one history entry, office exit 0, no new dump. | PASS `fTP2`, `dei8` | PASS `Gw5r`, `K05I` |
| Hooks off: physical **Force Half-width** converted `你好，世界！`, `中文？` to `你好,世界!`, `中文?` in B3:C3. One Ctrl+Z restored both cells; Ctrl+Y reapplied the edit. The same text-type, note, formatting, adjacent D3 formula and clean-exit checks passed. | PASS `OIFr` | PASS `rEZ2` |
| Hooks on: 100×100 fill, Undo of blank/typed contents, 2×2 sentinel read before timeout, restored selection and rollback after callback error. Single page-reported fill time, **not** a throughput benchmark. | PASS `GwqB`, 24 ms | PASS `HblD`, 25 ms |
| Hooks off: Date Picker ISO save/Undo/reopen; ragged write, exactly 256 and over-limit refusal | Not repeated on this artifact | PASS `QZ20`; `gllg`, `zLs7`, `I4tb` |

**Why change the write path?** The baseline lacked the toolbar (`bNUT`). The UI-only package converted the text, but physical Undo aborted both offices (status 134 and fresh dumps, `ofgG`/`uTrO`). No crash stack was recovered; this is not evidence that the remote-UNO reopen issue has the same cause. Removing the custom Undo action but keeping `setDataArray` passed the earlier text-only gate, yet left a zero in previously blank A1 after Undo on both releases. A matched 25.2 native control tried a content clear and a same-range copy before writing: only the copy restored blanks, and **all** bulk variants erased selected notes on write and Redo.

The host instead preflights supplied cells, applies native number/text setters inside one command Undo context, and restores the Calc range selection if Undo moved it during failed-command rollback. No custom replay, scratch sheet or rectangular value snapshot. Ragged writes retain their 256-supplied-cell cap. Native validation and Undo storage scale with supplied cells; the one-million-cell address guard is **not** a measured performance envelope.

**Formula boundary, not a feature pass.** In two separate 25.8 runs the physical selection included D3. With punctuation to change, `=13+29` became the **value** 42; Ctrl+Z restored the formula and Ctrl+Y flattened it again (`UnFL`). With already-converted text, D3 stayed a formula and Undo history stayed empty (`ThR3`). The upstream action calls `SetValue(out)` on the entire selection only when any string changes. Select plain text; do not infer formula safety from the adjacent-cell gate or silently change the shared meaning of `SetValue`.

**Artifacts and reproduction.** Marketplace subtree `d07330d192b871549fa78e9b264a6089e70b9bbe` at the pin above. Hooks-off OXT SHA-256 `cb80a9f5f1c034889199876ef3e7ccbe86db25d9299d6267673fd59f20612ec3`; only `content/runtime.js` and `pluginhost.so` differ from baseline. Stage 5 test-only OXT `1a57d5ebaea03d3e0809b61102e08e8409bc46f187ea090f6f7985310253848f`. Neither office was rebuilt. With the GTK3/X11 `run_action` setup below and the hooks-off OXT:

```bash
export PLUGINHOST_PLUGINS_DIR=/path/to/sdkjs-plugins/content PLUGINHOST_PLUGIN=chineseautoformattool
unset PLUGINHOST_TEST_MODE
run_action tests/test_upstream_chinese_formatter.py               # Force Full-width
run_action tests/test_upstream_chinese_formatter.py --half-width  # Force Half-width
```

Local run captures, artifact hashes and diagnostic controls: `build/calc-evidence/chinese-formatter/`. Both width buttons used the same OXT with no rebuild. Each log records the Writer-only `GetSelectedText` probe failing in Calc, followed by a successful spreadsheet command; the cell and Undo checks establish the edit, not the log alone. Smart Convert is not qualified. The Settings regression and its fix are measured below.

#### Calc: Chinese Formatter Settings

**Pre-shutdown baseline:** `dist/pluginhost-linux_x86_64.oxt`, SHA-256 `ee0f2671513d48a43257aac08ac1ec33cd25b6ad0881b3093b52959d3d78d99e`. Only the extension was built (Release, hooks off); compared with the prior feedback-only OXT, only `pluginhost.so` and `content/runtime.js` changed. The upstream runs below used the unmodified Chinese Formatter pin above, fresh profiles, and WebKitGTK 2.50.6. That package still aborted during remote shutdown with Settings open; the fix and the promoted package are measured in [the next section](#calc-chinese-formatter-settings-shutdown-fix-2026-12-03).

| Action on the pre-shutdown baseline | LibreOffice 25.2.3.2 | LibreOffice 25.8.7.3 |
|---|---|---|
| Settings → Escape → Return → Save, no preference edits | PASS `SNjZ` | PASS `DA1H` |
| Width conversion on B3:C3, one physical Undo/Redo, D3 untouched | Full-width PASS `EOpX` | Half-width PASS `uzqD` |
| Uncheck Comma → Save → reopen → Force Full-width | PASS `WLdr` | PASS `AvfP` |
| Restart Calc → reopen same saved ODS → check Comma and Force Full-width (one release at a time) | PASS `kgXE` | PASS `cfHq` |

The Settings check found **Select all** and **Invert selection** in the child document and the native **Save** button. After Escape, Return alone reopened the form; clicking Save closed it. B3:D3, including the neighbor formula, notes and formatting, and the empty Undo/Redo stacks were unchanged. The offices exited cleanly. Reproduce the Settings check with the GTK3/X11 setup above: `run_action tests/test_upstream_chinese_formatter.py --settings`. Per-run captures: `build/calc-evidence/chinese-formatter/<version>.<id>/`.

**Changed preference, same open document.** Reproduce with `run_action tests/test_upstream_chinese_formatter.py --comma-off`. The physical test found Comma checked, clicked it, observed it unchecked, clicked Save, reopened with Return and observed it still unchecked. Closing Settings left the selected range, contents and Undo/Redo unchanged. Full-width then changed `你好,世界!`, `中文?` to `你好,世界！`, `中文？`; fresh-profile default controls on the same OXT converted the comma too (`EOpX` on 25.2 and `WPYA` on 25.8). The unchanged Settings lifecycle also passed again on 25.2 (`oUlD`). Each run preserved the selected notes and formatting and D3’s formula, added one reversible edit, and exited cleanly. Upstream writes on checkbox change; the native Save button closes the form. No rebuild or host-managed preference store was needed.

**Restart, same saved ODS.** With the GTK3/X11 `run_action` setup, the pinned `chineseautoformattool` and hooks off, run `PH_RUN_TIMEOUT=175s run_action tests/test_upstream_chinese_formatter.py --restart-comma-off` for one release at a time. Each test saved the seeded ODS before opening Plugin Host, unchecked Comma and exited. A new `soffice.bin` reopened the same URL with the same profile and plugin data directory (25.2 PIDs 763480 → 764887; 25.8 PIDs 757475 → 759139). Both handshakes named the same saved document within each run. Without toggling Comma again, Settings showed it unchecked. Force Full-width left the comma ASCII and converted `!` and `?`; one physical Undo/Redo restored and reapplied the edit while preserving notes, formatting and D3. All four office processes exited cleanly without a new dump. Neither the plugin nor the OXT changed.

**Failed controls retained.** When both releases ran concurrently in separate profiles and displays (`r9Vh`, `hQPv`), the first Settings probe saw only the native dialog and Save within its deadline. Neither run reached the preference change or restart. Both failure paths reported office status 134 and a new dump; this is not evidence that persistence failed or that concurrency caused the abort. LLDB shows SIGABRT in WebKitGTK on both dumps during modal teardown, with `WebHostLinux::finishModal`, `HostService::release` and sidebar disposal on the shutdown stack. This locates the abort, not the reason the form was missing. The same-session 25.8 Comma-off control (`NfIV`) and default 25.2 Full-width control (`JCi7`, comma converted) passed separately. The shutdown abort is addressed and re-measured in [the shutdown-fix section](#calc-chinese-formatter-settings-shutdown-fix-2026-12-03); the missing-form symptom itself was not reproduced there.

The host opens one local, one-button modal on demand. It shares the plugin's storage origin, not its document bridge. A **separate synthetic control** on 25.8.7.3 (`7UhK`) replaced only the child HTML in a disposable plugin copy. It exposed the test buttons only after checking the expected local URL, null opener, top-level view, translation stub, and absence of the document APIs and native message handlers. This checks that child at load time; it is not an upstream run or a general sandbox audit. Preferences in another document or profile, other window types and Smart Convert are not qualified.

#### Calc: Chinese Formatter Settings shutdown fix (2026-12-03)

**Package promoted:** `dist/pluginhost-linux_x86_64.oxt`, SHA-256 `73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f`, built from `pluginhost.so` `374ca2f4dc525c2728fa5ca13e22f07f31afa4283bb60deef9d88410d2ae2632` (Release, `PH_TEST_HOOKS=OFF`). It supersedes the pre-shutdown baseline `ee0f2671…`. The archives are byte-identical except `pluginhost.so`; the unmodified Chinese Formatter pin (`82f3349`, subtree `d07330d1…`) and the prebuilt offices were unchanged. Evidence: `build/calc-evidence/chinese-formatter/item33-candidate/`.

**Cause, restated from the retained dumps.** Thread #35 on both baseline dumps (`uWJM`, `3Xq9`) enters from the UNO disposal thread (`libbinaryurplo` → `Desktop::terminate` → sidebar `PluginPanel::disposing` → `HostService::release` → GTK hide → `WebHostLinux::finishModal` → GTK dispose) and takes SIGABRT in WebKitGTK while the GTK main loop (thread #1, blocked on the SolarMutex) is still alive. Releasing the WebKit/GTK objects from that remote thread is the defect; the form-opening path was not the prerequisite.

**Fix.** `HostService::release` now carries the per-attachment `attachmentId` and, off the UI thread on Linux, posts the hide/park request to the existing LibreOffice `AsyncCallback` executor instead of touching GTK inline. `parkAttachment` ignores a release whose id no longer matches the current attachment, so a late release cannot hide a reattached or recreated session; each acquire gets a fresh counter id across sessions. `webhost_linux.cxx` adds opt-in `modal-load-started`/`modal-load-finished` child `load-changed` events to the existing `logEvent`. No reload, no synchronous wait on the main thread (it already waits on the SolarMutex), no browser rewrite.

**New physical gate.** `tests/test_upstream_chinese_formatter.py --shutdown-with-settings` opens the full native Settings form (Select all/Invert selection in the child document plus the native Save), leaves it open while unmodified, then asks a remote `Desktop.terminate` to close the office. It requires a fresh handshake, the form before shutdown, office exit 0, and no new profile dump; it has no retries.

| Gate | LibreOffice 25.2.3.2 | LibreOffice 25.8.7.3 |
|---|---|---|
| `--shutdown-with-settings` (form open, remote terminate, clean exit, no dump) | PASS `kbsF` | PASS `wVXU` |
| `--restart-comma-off` (Comma persists across restart, Undo/Redo, notes, neighbor) | PASS `GlHh` | PASS `bVDg` |
| `--settings` (Escape → Return → Save, no edits) | PASS `Yp67` | PASS `Grlh` |
| `--restart-comma-off`, both releases concurrent (separate profiles/ports) | PASS `Bkke` | PASS `a6pe` |

Every serial gate logged `modal-load-started`/`modal-load-finished` and a `panel|disposed` → `webhost|hidden` order on shutdown, and both shutdown runs exited 0 with no minidump. The concurrent negative control now passes too, so this run set does not reproduce the earlier partial-form observation (`r9Vh`/`hQPv`). That partial form remains **unexplained by this evidence**: the fix addresses the shutdown abort (proven), not the earlier missing-form symptom (not reproduced, not claimed fixed). `modal-load-finished` is the child `load-changed` FINISHED event; alone it is not proof of DOM/AT-SPI readiness. Smart Convert, cross-document/profile preferences and item 14 (direct remote new-sheet/clipboard) remain out of scope.

Reproduce on the GTK3/X11 setup above with the promoted OXT: `run_action tests/test_upstream_chinese_formatter.py --shutdown-with-settings` (and `--restart-comma-off`, `--settings`). No upstream plugin file, office build or full LibreOffice build was touched; only the extension was rebuilt.

**Historical controls (before the modal fix).** A physical **Settings** click did not open the punctuation form in a fresh Calc profile on either prebuilt. The baseline log alone could not distinguish a missed click from a swallowed exception. A diagnostic-only OXT recorded entry into handler `setting`, `typeof window.Asc.PluginWindow === "undefined"`, then a TypeError at `new window.Asc.PluginWindow()` on both releases. The handler never reached `.show()`. The plugin references remote SDK assets; this identifies the first failing call in these runs, not why the constructor was absent everywhere.

| Physical control (fresh profiles; same upstream pin as above) | 25.2.3.2 | 25.8.7.3 |
|---|---|---|
| Baseline OXT: no visible form and no fresh log evidence of delivery | `kHey` | `lFAq` |
| Diagnostic OXT: handler entry and constructor exception | `QNDj` | `VFaF` |
| Repacked hooks-off OXT: visible **Settings could not complete.**; form still did not open | `pI8W` | `Q04T` |
| Successful edit on the repack, including physical Ctrl+Z/Ctrl+Y and clean exit | Full-width `iKJh` | Half-width `IePO` |

The Settings test looks for **Select all** and **Invert selection** in a visible WebKit document, not a window title. B3:C3 and neighboring D3 retained their snapshots (including the formula, notes and formats), Undo/Redo stayed empty and office exit was 0 with no new dump. The **test** exits 1 for the visible failure, 2 for an inconclusive observation, and 0 only for a verified open and close. A visible error is not a working Settings form.

The historical feedback-only OXT was SHA-256 `83de943aa25e02014fb98bb1473d426544726ad0300c12041aeb17eaec24047a`; the diagnostic-only SHA-256 was `15f22fb6f5aa2668aaf942f6afef1c69c1cc27920e9217484c09482698504fb2`. Only `content/runtime.js` differed from the original baseline in each of those two archives.

#### Upstream ONLYOFFICE reference: selected formula

The same unmodified marketplace plugin ran in the official Linux amd64 ONLYOFFICE Desktop Editors **10.0.0-169** (extracted prebuilt, no LibreOffice extension). The installed plugin directory matched the pinned subtree above. Package SHA-256: `2190edb4022a2ac2f6eee0f78815520f0e4ece1e8a1097c645a6f9b225c8b59c`.

In each fresh workbook, D3 started as `=13+29` with cached value 42. We selected **B3:D3**, clicked the actual **Chinese Formatter → Force Full-width** button and inspected the saved XLSX cells rather than their displayed values.

| B3:C3 before | B3:C3 after | D3 in saved XLSX | Upstream Undo check |
|---|---|---|---|
| `你好,世界!`, `中文?` | `你好，世界！`, `中文？` | Numeric **42**, no formula | Ctrl+Z restored original text and formula; Ctrl+Y reapplied converted text and numeric 42. Each state was saved and inspected. |
| `你好，世界！`, `中文？` | Unchanged | **Formula** `=13+29`, cache 42 | Undo stayed disabled after the click. Save As produced a new XLSX distinct from the input. |

Both cases match the earlier Calc **25.8.7.3** observations. Keep the shared value-write behavior and the plain-text warning. This comparison covers one numeric formula, one action and these editor versions; it does not establish formula safety or general SDK parity.

To repeat, use the pinned plugin in Desktop Editors, generate the input pair, and open each input separately. Select B3:D3, activate the plugin from **Plugins**, then click **Force Full-width** in its toolbar. Use **Save As** to the indicated new file; do not copy the input and call it a save.

```bash
ref=$(mktemp -d)
python3 tests/onlyoffice_formatter_reference.py create "$ref/inputs"
# Perform the two GUI actions and Save As $ref/changed-after.xlsx and $ref/no-change-after.xlsx.
for c in changed no-change; do
    python3 tests/onlyoffice_formatter_reference.py verify "$c" "$ref/inputs/$c.xlsx" "$ref/$c-after.xlsx"
done
```

Local evidence: `build/calc-evidence/chinese-formatter/onlyoffice-reference/` (inputs, saved XLSX including Undo/Redo, UI captures, provenance and SHA-256 manifest). The reference editor exited with status 0. No host change or rebuild for this comparison.

### Calc: Date Picker ISO format and failure cleanup

Using the clean marketplace Date Picker at `82f3349aaa9d6baa7201a4bf309d0763afd23cb8` and the existing hooks-off OXT (`c62aa5074f61a2035151413d117919d8e59545c05454ccb46650cb50921ca1d1`), each run used a fresh profile. Neither LibreOffice nor the extension was rebuilt.

| Gate | 25.2.3.2 run | 25.8.7.3 run |
|---|---|---|
| Physically select the fifth format, verify the preview changes to the same date in ISO form, then click **Insert date**. B3:D3 displayed `2026-12-02` with the expected numeric serial and exact `YYYY-MM-DD` format; E3 was unchanged. One UNO Undo restored values, formulas, formats, colors and notes. | PASS `w8S0` | PASS `DDOg` |
| Ordinary four Date Picker cases; separate 256/257 selection boundary | PASS `sd5O`, `LmDe` | PASS `1M1E`, `PN1C` |
| Inject an assertion after Insert and Undo on a still-modified direct-UNO cycle document. Require the caller to receive that same exception, office exit 0 and no new dump. | PASS `if0h` | PASS `hLHS` |

**Before the cleanup fix:** the same 25.8 injection reached the Date Picker command, never returned a shutdown result, and hit the 35-second timeout (124, `VPfQ`). The direct-UNO test now uses the desktop test’s failure guard: mark only the disposable fixture unmodified before teardown and re-raise. The desktop injection still passed on 25.8 (`JJxo`). Normal one-cycle direct-UNO probes passed before and after the edit (`BT20`, `JJH2`); neither reproduces nor resolves the intermittent item 14 abort.

**Decision:** use the plugin’s existing format selector and Calc’s existing format support rather than adding host APIs or calendar-navigation automation. Keep direct UNO for lifecycle diagnosis, without automatic retries or renderer restarts. No runtime optimization or speedup is claimed.

**Reproduce:** with the `run_action` helper below, the pinned marketplace `sdkjs-plugins/content` as `PLUGINHOST_PLUGINS_DIR`, `PLUGINHOST_PLUGIN=datepicker`, and `PLUGINHOST_TEST_MODE` unset:

```bash
run_action tests/test_upstream_datepicker.py --iso-format
PH_RUN_TIMEOUT=35s run_action tests/test_datepicker_cleanup.py --cycle-action
run_action tests/test_upstream_datepicker.py --cycle action 1
```

Local evidence (status, version, OXT hash, plugin pin, host log, filtered capture): `build/calc-evidence/datepicker/iso-cycle/`. Each directory is named for the release and run ID above.

### Calc: bounded ragged writes and Date Picker selection limits

The same hooks-off Linux OXT (`c62aa5074f61a2035151413d117919d8e59545c05454ccb46650cb50921ca1d1`) was installed into fresh profiles on two prebuilt offices. Only the extension was rebuilt. The two 256-cell limits below count **different things**: supplied cells in a ragged write versus selected cells in the upstream Date Picker.

| Action and document check | LO 25.2.3.2 | LO 25.8.7.3 |
|---|---|---|
| Synthetic `SetValue`: clipped uneven rows and an empty row; omitted formulas, text, numbers and neighbors unchanged. A string starting with `=` remained text, and explicit empty/null inputs cleared formulas. Ctrl+Z restored original types and contents, Ctrl+Y restored the edit. | PASS | PASS |
| Synthetic limits: exactly 256 supplied cells written and restored by one Undo/Redo; 257 refused inside the plugin before mutation, with all 512 cells of the target and both empty history stacks unchanged. | PASS | PASS |
| Unmodified marketplace Date Picker: one physical click wrote the widget date to all 256 selected cells with a date format; one Undo restored the selection, including seeded formulas, formats and notes. Adjacent sentinel unchanged. At 257 the command refused without mutation or history. | PASS | PASS |
| Same upstream plugin, four ordinary cases: default, keep formatting, oversized selection and non-default date origin. | PASS | PASS |

Passing cases required clean office exit and no new dump. Date Picker was pinned to `82f3349aaa9d6baa7201a4bf309d0763afd23cb8` (clean subtree). It does not use a ragged bulk write; the synthetic test is **not** another marketplace plugin pass.

**Why two write paths:** The previous OXT (`173ba153…bf72`) logged success but erased seven omitted cells on 25.8 (`muWV`). Grouping equal-width rows and adding one custom Undo action per block (`4fef085d…a3ff`) preserved omitted cells but physical Undo aborted both offices (`TjBZ`, `K7Cy`, status 134). Removing the custom actions (`59262eae…93be`) stopped that abort in the 25.8 control but Undo left seven new values behind (`lkxi`). Neither candidate shipped as the selected package. The final path preflights and edits only supplied cells using Calc's native cell setters inside the command Undo context. Above 256 it refuses rather than issuing unbounded per-cell calls. Equal-width inputs after clipping and scalar fills keep the existing rectangular path. This bounds sparse work; it is not a measured speedup. The rejected builds' Undo failure is separate from the open remote-reopen issue (plan item 14).

**Reproduce:** use the `run_action` helper below with `LO_PROGRAM` set to each chosen prebuilt, the hooks-off OXT installed by the helper, and `PLUGINHOST_TEST_MODE` unset. Each call creates a fresh profile. For Date Picker set `PLUGINHOST_PLUGINS_DIR` to the clean pin's `sdkjs-plugins/content` and export `PLUGINHOST_PLUGIN=datepicker`; the ragged fixture creates its own plugin.

```bash
run_action tests/test_calc_ragged_write.py
run_action tests/test_calc_ragged_write.py --at-limit
run_action tests/test_calc_ragged_write.py --cell-limit
run_action tests/test_upstream_datepicker.py --selection-boundary
run_action tests/test_upstream_datepicker.py
```

Local run records (capture, status, version, OXT hash and host log): `build/calc-evidence/ragged-boundary/`. Exact-limit sparse runs: `25.2.3.2.Hq0o`, `25.8.7.3.jZM3`; Date Picker boundary: `25.2.3.2.eHut`, `25.8.7.3.g8Ud`; ordinary Date Picker: `25.2.3.2.z8aM`, `25.8.7.3.dhJ3`.

### Calc: Date Picker physical insertion and rollback

On 2026-12-02, the unmodified [marketplace Date Picker 1.1.0 at 82f3349](https://github.com/ONLYOFFICE/onlyoffice.github.io/tree/82f3349aaa9d6baa7201a4bf309d0763afd23cb8/sdkjs-plugins/content/datepicker) wrote real dates on both **prebuilt Linux x86_64** offices. We rebuilt the extension, not LibreOffice. The default `dist/pluginhost-linux_x86_64.oxt` has **test hooks compiled out**, SHA-256 `1401abfdecb1e04daad72dc217ecf9b7018848df3c856df2f5cfc1f34601a103`. The stage-5 test OXT is distinct: `c06e321682ad5d8dfd761971a233cd52925bccf24f7825d01e8121c703b1cebd`.

| Gate | 25.2.3.2 | 25.8.7.3 |
|---|---|---|
| Physical **Insert date**, default: the widget showed 12/02/2026; B3:D3 became numeric 46358 with that display; old backgrounds and notes cleared | PASS | PASS |
| **Keep cell formatting** checked: B3 became the date, retaining background and note; C3 (currency) and D3 (percentage) were untouched | PASS | PASS |
| Both modes: neighboring E3 unchanged; a single Undo restored the exact original snapshots, including B3’s formula, number format, background and note | PASS | PASS |
| B3:D88 (258 cells): refused without a write or Undo entry; 1904 date origin: error **after Clear**, original fixture restored, neither Undo nor Redo left | PASS | PASS |
| Separate hook-enabled stage 5: caught callback failure after an earlier cell edit rolled back; watchdog, typed bulk Undo and selection checks passed | PASS, fill 16 ms | PASS, fill 16 ms |

The physical gate ran with test mode unset in private GTK3/X11 profiles on **both** artifacts. It reads the widget date through AT-SPI and checks the sheet through UNO, not just the command log. Negative control: the same gate on the selection-only OXT (`18f6d44a…ab04`, 25.2) logged success but left B3 at `=13+29` and exited 1.

**Open stability issue:** one 25.8 hooks-off run passed the first click and Undo, then LibreOffice crashed creating the next Calc document. The profile contains a minidump; a fresh run of the identical package passed all four cases. This is action-level evidence, not reliable document cycling or release sign-off. Earlier harness-only failures were a Python without pyatspi and waiting for movement when the X11 pointer was already over the button; neither established a sheet failure.

**Choice and limits:** native single-cell clear, date format and numeric write share Calc’s command Undo; no replay of UI commands, custom style snapshots, or patch to the upstream plugin. Per-cell iteration stops at 256; the existing bulk write path is separate (16 ms is a single sample for 10,000 cells, not a speedup claim). Default en-US display and the fixture’s currency/percent formats were exercised, not arbitrary locales, date formats or styles.

**Reproduce:** use the `run_action` helper below with `LO_PROGRAM` set to the chosen prebuilt, `PLUGINHOST_PLUGINS_DIR` to the pinned checkout’s `sdkjs-plugins/content`, `PLUGINHOST_PLUGIN=datepicker` exported, test mode unset and a free port; run `run_action tests/test_upstream_datepicker.py`. For stage 5 set `PH_OXT="$PWD/build/calc-evidence/datepicker/insert/test-hooks.oxt"` and use the bundled hello fixture and test mode as described below. Local captures under `build/calc-evidence/datepicker/insert/`: hooks-off `25.2.3.2.PfpA`, `25.8.7.3.XnHA`, failed `25.8.7.3.LM5c`; hooks-on `25.2.3.2.4CG1`, `25.8.7.3.6rub` and the two `*-undo.*` directories; old negative control `25.2.3.2.EzA0`.

### Calc: selected range and formatted Undo (2026-12-02)

The Linux **test OXT** (`18f6d44a1cee2026f4d3efb0c1eac8fc70c27c4f806073c46b64693c0bc4ab04`) adds `ApiWorksheet.GetSelection()`. Only the extension was rebuilt. The native operation returns four coordinates from the session document; it does not fetch cells to discover the rectangle. It uses the existing range limit and the existing `callCommand` permission gate.

| Gate | 25.2.3.2 | 25.8.7.3 |
|---|---|---|
| Stage 5: plugin reads the mixed 2×2 matrix selected at Z103:AA104; existing bulk fill, typed Undo and watchdog checks | PASS | PASS |
| Plugin reads Z13:AA14 on a sheet with punctuation in its name after a different document becomes active; rejects disjoint selection and a 1,000,002-cell rectangle without reading values | PASS | PASS |
| Direct UNO: write an ISO-formatted date, Undo to formula and original format, Redo to date | PASS | PASS |
| Direct UNO: clear B3's formula, decimal format, background and note; write serial 46358 (display 2026-12-02); one Undo restores all four and one Redo reapplies. Neighbor C3 unchanged | PASS | PASS |
| Unmodified Date Picker: physical **Insert date** click on the new OXT, test mode off | FAIL: B3 unchanged | FAIL: B3 unchanged |

The previous OXT reported `TypeError: not a function` on the same selection command on 25.2. The current negative checks return distinct rectangle/size errors. The direct UNO tests started with empty Undo history and used `NumberFormat` and `setValue` in one named context, not the plugin's bulk `setDataArray` path. The clear probe used `clearContents` mask 383 (contents, annotations, cell styles and direct formatting; not drawing objects). These results cover the tested cell, not arbitrary formatting, protection or plugin-side exception handling.

Reproduce the permanent plugin regression with `tests/test_stage5.py` and the existing stage-5 procedure below. Local captures and probe sources: `build/calc-evidence/selection/{stage5,bridge,uno,clear}/`. Date Picker click reruns on this OXT: `build/calc-evidence/datepicker/{25.2.3.2.KveQ,25.8.7.3.28mN}/`. Each click logged a new successful command, but B3 retained `=13+29`. Source now identifies missing `ForEach` on the selection path; the plugin catches exceptions, so the click log alone does not identify a thrown method.

### Calc: Date Picker's Insert date control (2026-12-02)

**FAIL on prebuilt 25.2.3.2 and 25.8.7.3.** Tested unmodified [marketplace Date Picker 1.1.0 at 82f3349](https://github.com/ONLYOFFICE/onlyoffice.github.io/tree/82f3349aaa9d6baa7201a4bf309d0763afd23cb8/sdkjs-plugins/content/datepicker) with the repacked OXT below, test mode off, private GTK3/X11 profiles. Selected B3 containing `=13+29` (42) through UNO. Opening the panel preserved it. On each release a physical click on the visible **Insert date** button logged a fresh `command|ok|datepicker`, but B3 remained FORMULA, `=13+29`, value 42, original number format. No write to undo. Corrected probe exits 1 on each release. Local captures: `build/calc-evidence/datepicker/{25.2.3.2.XC3T,25.8.7.3.HXPU}/`.

**Why the log and sheet disagree:** the pinned plugin's `scripts/code.js:812–889` catches command exceptions and returns false. On this earlier OXT its first unimplemented call was `oWorksheet.GetSelection()`; even with selection, the default (unchecked **Keep cell formatting**) path needs `ForEach`, `Clear`, `SetNumberFormat`, then `SetValue`. A fulfilled command is not evidence that these ran. Do not silently skip clearing, apply a date as plain text, or fall back to A1.

**Alternatives considered at the same pin:** Salesforce's `src/api/spreadsheet.ts:122–149` does call `GetRange(address).SetValue`, but active-sheet import first uses `Api.GetSelection()` and requires Salesforce data. Chinese AutoFormat's punctuation converter uses selection, GetValue and SetValue, but its user action also needs toolbar registration. Date Picker provides the more reproducible offline control. None of these source inspections establishes compatibility.

### Calc: explicit recalculation opt-out (2026-12-02)

With automatic calculation off, a plugin passing `false` as the third argument to `callCommand` still refreshed dirty formulas. The page sent `isCalc` but the native reader expects `recalc` and defaults to true. Fixed the sender; omitted and explicit true retain their old behavior. No native change or LibreOffice build. `bash scripts/pack.sh` produced OXT SHA-256 `2879250f4bd483bf943f504ea6f51af70ea45bbec1f8b97a19405da3d64f1112`; unpacked against `c8fb67aa…a742`, only `content/runtime.js` differed.

| Prebuilt Calc, fresh profile per OXT | Old: B1 after false / true | Fixed: B1 after false / true |
|---|---|---|
| 25.2.3.2 | 6 / 6 (FAIL) | 2 / 6 (PASS) |
| 25.8.7.3 | 6 / 6 (FAIL) | 2 / 6 (PASS) |

Oracle: set A1 to 1, B1 to `=A1+1`, calculate, disable AutoCalc, set A1 to 5 and verify B1 still reads 2. Run a no-op command with recalculation off. Read B1 in the next command with recalculation on, then read B1 again: recalculation runs **after** each successful command. This measures a formula result, not a timing improvement or third-party compatibility. The permanent wire regression is `node tests/test_runtime.js` (false, true, omitted); the Linux source gate also passed. Local live probe, per-run host logs and captures: `build/recalc-evidence/`.

### Calc actions: upstream control vs bundled range write (2026-12-02)

Fresh profiles on GTK3/X11, one prebuilt test OXT (`c8fb67aa3fd35c69c6532b0d0994b909f5982c56aafb284cdc1f97979688a742`). Installed native library, runtime and shim matched the package in all four profiles. No LibreOffice or extension rebuild.

| What was exercised | LO 25.2.3.2 | LO 25.8.7.3 |
|---|---|---|
| Unmodified **Add comment**, test mode off: open deck, physically click the plugin's button, inspect command result and sheet annotation count | FAIL: command TypeError; 0 → 0 annotations | FAIL: same error; 0 → 0 annotations |
| Bundled stage 5, test mode on: 100×100 fill, watchdog timeout, one Undo, typed cell readback | PASS; fill 10 ms | PASS; fill 9 ms |

Both upstream clicks reached `example_add_comment_in_cell` after a fresh handshake: `TypeError: cannot read property 'AddComment' of undefined`. The plugin calls `Api.GetActiveSheet().ActiveCell.AddComment(...)`; that build exposed neither member. A successful annotation would still not prove a cell-value edit.

**Candidate choice.** Reviewed [ONLYOFFICE/sdkjs-plugins at 06c4b85](https://github.com/ONLYOFFICE/sdkjs-plugins/tree/06c4b858e6f1f49b27257c707f0bf71884e141d5), including sources outside the sparse working tree. In `num2word/scripts/num2word.js` the edit runs on init, uses active-cell coordinates and `GetRangeByNumber`, then sends a script with `executeCommand('close', command)`; the host closes without evaluating that payload. `symboltable/scripts/symboltable.js` also needs numeric range lookup and font setting; `fixer/scripts/fixer.js` needs numeric range lookup, number formatting and an exchange-rate service. None is a drop-in for the existing address-based bulk write. This is a result for the candidates examined, not all third-party plugins.

**Earlier Undo decision (implementation superseded by the [physical formatter gate](#calc-chinese-formatter-toolbar-and-undo)).** The fixture filled A1:D1 with 0, 1, 2, 3 as part of the 10,000-cell write. One `.uno:Undo` cleared A1 and restored B1 as FORMULA `=2+3` (value 5), C1 as TEXT `=literal`, and D1 as VALUE 47. The watchdog reported `TimeoutError` and UNO remained responsive. The suspected loss of formula type did **not** reproduce through the actual command. Do not replace the current path with a whole-block formula-string snapshot: a separate scratch 25.2 UNO round trip changed literal `=literal` into a formula and rounded a numeric value. Timings are single page-reported samples, not benchmarks.

Reproduce the fixture with the `run_action` helper below: set `PLUGINHOST_PLUGINS_DIR="$PWD/tests/plugins"`, `PLUGINHOST_PLUGIN=hello`, `PLUGINHOST_TEST_MODE=1`, a free `PLUGINHOST_PORT` and the selected `LO_PROGRAM`, export them, then `run_action tests/test_stage5.py`. For the upstream check use the pinned sample directory, unset test mode, select `example_add_comment_in_cell` and click **Add comment** in a blank Calc sheet. Local logs and captures: `build/calc-evidence/{25.2.3.2-undo.puxe,25.8.7.3-undo.U9Mr,calc-comment.CGxq,calc-comment258.vg8i}/`.

### Calc: upstream Add comment button

The [unmodified sample](https://github.com/ONLYOFFICE/sdkjs-plugins/tree/06c4b858e6f1f49b27257c707f0bf71884e141d5/example_add_comment_in_cell) passed on prebuilt **25.2.3.2 and 25.8.7.3**, GTK3/X11, in separate fresh profiles. Both used the hooks-off OXT SHA-256 `173ba1533912bd2e605fdd07abe92550a016fc85061c12cc5bffd60ca0d9bf72`; the installed shim and native library matched the build. Only the extension was built.

The [physical test](../tests/test_upstream_calc_comment.py) entered text in the plugin textarea and verified it before each click. On C4, **Add comment** refused to overwrite the original note; cell contents and Undo history stayed unchanged. On D4 it added exactly the entered text, preserving D4’s formula, C4’s value and C4’s note. One physical Ctrl+Z restored the prior sheet. Both processes exited 0. With the preceding OXT (`1401abfd…a103`), a 25.8 click still failed at the missing `AddComment`; the 25.2 control missed the handshake and did not test the button.

**Scope:** the shared host implements the sample’s one-text-argument side effect. It captures one selected cell when `ActiveCell` is read and uses that address in the same command. Guessing from multi-cell bounds or dispatching to the current cursor later can target another cell. The native insert checks that one cell for an existing note and uses Calc’s Undo; it does not enumerate sheet notes. Multi-cell selections, custom authors, user IDs and an SDK comment return object are not supported. The upstream HTML references external assets; this is not an offline or marketplace-wide claim.

The [rollback fixture](../tests/test_calc_comment_rollback.py) inserted a note, then threw. Both releases restored the original notes and cell contents, preserved a prior Undo that still worked, and left no redo entry. A second command could not reuse the captured cell. A separate C4:D4 selection was refused before insertion. Reproduce in fresh profiles with `run_action tests/test_calc_comment_rollback.py` and `run_action tests/test_calc_comment_rollback.py --ambiguous`; the fixture sets its own plugin directory. The same OXT also passed the existing Date Picker four-case regression on both releases.

To repeat the physical gate with the `run_action` helper below, set `LO_PROGRAM` and an unused `PLUGINHOST_PORT`, export `PLUGINHOST_PLUGINS_DIR` pointing to the pinned sample’s **parent** and `PLUGINHOST_PLUGIN=example_add_comment_in_cell`, unset `PLUGINHOST_TEST_MODE`, then run `run_action tests/test_upstream_calc_comment.py`. Local physical logs: `/tmp/ph-comment.5yyabt/{25.2.3.2.0b9L,25.8.7.3.ptwQ}/`.

### Calc: Add comment save and reopen

The same unmodified Add comment sample and hooks-off OXT as above passed on prebuilt **25.2.3.2 and 25.8.7.3**. After refusing to overwrite C4, the physical button inserted a note on D4. Calc wrote a private `.ods` copy (`storeToURL`, `calc8`) **before** physical Ctrl+Z. Undo removed D4’s note from the original, leaving C4 untouched. The test closed the original and opened the saved file through the same office’s IPC. A distinct Calc model with the expected file URL contained exactly the C4 and D4 notes, D4 formula `=13+29` evaluating to 42, and C4 value 19.25. This verifies ODS persistence, not the Save dialog, other file formats or multi-cell targeting.

Both physical runs exited 0 with no new profile minidump; the final PASS is printed only after shutdown. The same opt-in `harness.checked_office()` now guards the rollback fixture and Date Picker. Fresh 25.8 controls passed for rollback/stale handles and all four ordinary Date Picker cases (encoded profile, `/tmp/ph-remote-next.lMHDDa/25.8.7.3.XudL`). `python3 -I tests/check_datepicker_exit.py` tests the shared check without UNO, including a new dump despite exit 0 and a cleanup failure during an earlier error.

Repeat with the physical `run_action tests/test_upstream_calc_comment.py` recipe above. Local captures under `/tmp/ph-comment.5yyabt/`: `25.2.3.2.pDoG` and `25.8.7.3.3YXE` (physical), `25.8.7.3.1zOn` (rollback). The OXT was not rebuilt. No conclusion about direct-UNO crash frequency or speed follows from these IPC runs.

### Calc: native active-cell comments

[Live test](../tests/test_calc_active_comment.py), no OXT installed. All three cases passed on Linux GTK3/X11 with prebuilt Calc **25.2.3.2 and 25.8.7.3**:

| Same range C4:D4 | Observed document effect |
|---|---|
| Start at D4, extend left; start at C4, extend right | A fixed `.uno:InsertAnnotation` on the document frame inserted the supplied text and author at D4 and C4 respectively. A neighbouring note and cell contents survived insertion and one native Undo. |
| D4 active in the first document, F8 selected in the frontmost second document | Dispatch to the first frame with no author argument (as in the plugin) wrote only at D4. One Undo in the first document removed it; the second document’s contents, notes and Undo history were untouched. |

**Choice:** let Calc resolve the active end for an immediate insertion. The bounds cannot distinguish the two ends. An explicit-address `XSheetAnnotations.insertNew` still needs the target and takes no author argument. The VBA active-cell lookup served as a single-document test oracle only: in a separate two-document control on both releases, even a previously obtained VBA globals object followed F8 in the frontmost document. No need to scan a selected range or create a custom Undo action for these native cases.

**Limit:** dispatch acts on the cursor *at dispatch time*. It is not a stable range object. On 25.8 dispatch to a cell already containing a note returned without changing it or creating an Undo action. Do not equate dispatch return with success. These native checks did not exercise the upstream button; see the [later host result](#calc-upstream-add-comment-button).

Reproduce from the repo root with `LO_PROGRAM` set to the selected prebuilt’s program directory and an unused UNO port (run once per release):

```sh
export LO_PROGRAM PLUGINHOST_PROFILE_DIR="$(mktemp -d)" PLUGINHOST_PORT=45421
timeout 60s xvfb-run -a dbus-run-session -- env LD_LIBRARY_PATH="$LO_PROGRAM" \
    SAL_USE_VCLPLUGIN=gtk3 GDK_BACKEND=x11 "$LO_PROGRAM/python" tests/test_calc_active_comment.py
```

Local captures: `/tmp/ph-note.VSQKmh/{25.2.3.2.uZ97,25.8.7.3.X1nx}/capture`; the existing-note control is in `25.8.7.3.jZTe/capture` under the same directory.

### Calc launcher: physical sidebar click (2026-12-02)

`run-calc.sh` installed the prebuilt OXT (`c8fb67aa…a742`) and opened a blank Calc on 25.2.3.2 and 25.8.7.3. Each ran with a fresh profile on private GTK3/X11 and D-Bus, plugin overrides and test mode unset. Before the click there was no plugin handshake. A physical click at the center of the showing **Plugin Host** sidebar control opened a visible floating X11 window titled **Plugin Host**; the host logged `created|hello`, a matching handshake, and `webhost|loaded`. Exit 0 on both. This proves the sidebar entry and default fixture startup, not the top menu, standard toolbar, or an edit to the sheet.

The first 25.8 click did nothing while **Welcome to LibreOffice** was open (no host log). Dismissing it with Escape before clicking passed. Local captures: `build/menu-evidence/25.2.3.2-launch.99Wf/`, `25.8.7.3-launch.KuZY/`, and failed first attempt `25.8.7.3-launch.gYV0/`. To try it from this workstation's graphical session while its extracted prebuilt is present:

```sh
LO_PROGRAM=/tmp/ph-search-resume/25.8.7.3/opt/libreoffice25.8/program ./run-calc.sh
```

### Linux interaction costs (2026-12-02)

Same test OXT as the search/replace run below (`c8fb67aa…a742`), installed in a fresh private profile per run. No LibreOffice or extension rebuild. Both GTK3/X11 offices ran sequentially under private Xvfb/D-Bus. Costs below are for the undocked host, not a docked sidebar.

**Writer menu.** Starting at the physical right-click command (`xdotool`) on the verified selected word, a warmed AT-SPI observer looked for the showing, visible **Replace text** item with screen bounds. Each trial required its absence before the click and after Escape. Inputs were spaced by at least 0.8 s outside the timed interval. Reported latencies include command launch and accessibility scanning; neither the host log nor this probe timestamps pixel presentation. p95 uses nearest rank.

| Prebuilt LO | Observed by 2 s | Misses / errors | Median / p95 / max (ms) | Separate menu click + exact Writer body |
|---|---:|---:|---:|---|
| 25.2.3.2 | 20/20 | 0 / 0 | 32.252 / 43.122 / 46.591 | PASS |
| 25.8.7.3 | 20/20 | 0 / 0 | 32.586 / 40.356 / 42.940 | PASS |

Both runs exited 0; each had 21 interceptor returns (20 trials + functional click), one session-matched `replace_text` click and the final text `before Hello World! after`. Individual trials and command durations: `build/menu-evidence/25.2.3.2-fixed-menu.q0CB/` and `25.8.7.3-fixed-menu.6g5Y/`.

**Why earlier observations were not pooled:** the initial 25.2 full-tree observer saw 20/20, median 303.049 ms (`7a9a`). Searching the transient popup before the document frame changed observer cost. With AT-SPI also generating input, earlier runs saw only 11/20 on 25.2 (`mppa`) and 6/20 on 25.8 (`89q6`; 5 misses, one scan error, 8 unattempted). Spacing alone did not fix delivery: `gZI9` and `2P6z` saw 0/20 on both releases, despite the separate physical action succeeding. Only the functional click reached the logged interceptor in each spaced run. The final probe uses the same X11 input route as the action itself, reserves AT-SPI for observation, and exits nonzero for incomplete measurements even if the action worked. No change to menu caching or dispatch.

**Panel costs.** Two blank Writer documents stayed open throughout. Both started with the Properties deck open. The probe activated the local `hello` plugin in each frame in turn (test mode off), required distinct creations and handshakes, settled for 3 seconds at each panel count, and summed `smaps_rollup:Pss` for the private `soffice.bin` and its descendants. At 0/1/2 ready panels the trees contained the office plus 0/1/2 pairs of WebKit network and web processes. Xvfb, D-Bus and external processes are excluded.

| Prebuilt LO | Total PSS, 0 → 1 → 2 panels (KiB) | First / additional panel delta (KiB) | First activation → observed handshake (ms, n=1) | Warm return median / p95 / max (ms, n=20) |
|---|---:|---:|---:|---:|
| 25.2.3.2 | 331,534 → 568,306 → 667,615 | +236,772 / +99,309 | 1,720.32 | 3.92 / 5.65 / 6.05 |
| 25.8.7.3 | 335,045 → 573,781 → 671,756 | +238,736 / +97,975 | 1,727.23 | 3.60 / 13.49 / 15.62 |

Cold starts included the logged 1.5 s document-load safety fallback (handshake polled at 20 ms). Warm returns switched Properties → Plugin Host in the first frame; the endpoint was UNO `XDeck.isActive()`, **not** first paint or plugin interactivity. No new session was created in those switches. PSS is one snapshot per state, not peak memory or a linear scaling law. The first attempt on each version timed out before baseline because the probe activated the already-visible Properties deck; it yielded no cost data. The corrected probe explicitly opens each sidebar and activates Properties only if inactive. Per-PID breakdowns, trial timings, hashes and exit codes: `build/menu-evidence/25.2.3.2-fixed-panel.c3sv/` and `25.8.7.3-fixed-panel.BqDz/` (both exit 0).

Reproduce the panel runs with the existing `run_action` below, using `PH_RUN_TIMEOUT=280s run_action tests/measure_panel_cost.py`; the probe selects the bundled plugin. For menu trials, point `PLUGINHOST_PLUGINS_DIR` at the pinned upstream samples and use `PH_RUN_TIMEOUT=280s run_action tests/test_stage15.py --measure-menu`. Select a free port and confirm the OXT hash before each run.

### Submitted Writer search/replace form (Linux, 2026-12-02)

On the previous insertion OXT (`e99a35d34dd4dc665ffa8102467a1d6c821b9592f5dd18d236f01e829ba502fa`), a fresh 25.2.3.2 run filled and read back the real form, clicked **OK**, and failed on the first command: `TypeError: not a function`. All three placeholders remained. A separate earlier attempt timed out before producing a host log; it is not evidence about the command.

On test OXT **`c8fb67aa3fd35c69c6532b0d0994b909f5982c56aafb284cdc1f97979688a742`**, the same unmodified form passed on **25.2.3.2 and 25.8.7.3**. Each run exited 0 with exactly three successful commands, one protocol close request, and the exact Writer body `Ada Lovelace 12 St James Square`. The close record proves the last callback ran, not that the floating window disappeared. The runtime unit test separately delivers a duplicate reply and a rejected command and verifies neither advances the chain.

The optional `example_search_replace-repeat` live case also exited 0 on both releases. It used the same form: both copies of the uppercase placeholders changed, the intervening `%first_name% %last_name% %address%` stayed intact, and each run still required three successful commands and one close request.

Six additional isolated regressions exited 0 on the same OXT: on each release, `helloworld-selection` restored the original body after one Undo, `test_stage12.py hello-deny` denied both operations, and `test_stage12.py hello-readonly` read `abc`, rejected both writes and left `abc` intact. The Node runtime/shim tests, Python compilation and `bash scripts/run_stage_tests.sh` passed. The consolidated script skips live UNO stages; the ten live results above came from separate runs.

The host uses one Writer `XReplaceable::replaceAll` per command, in the calling document. It does not rebuild document text, loop over paragraphs across the JS bridge, or modify the sample. Only nonempty literal search strings, string replacements and `matchCase: true` are supported here. This is not a general search SDK, a Calc action or a throughput measurement.

Reproduce with `PH_TEST_HOOKS=ON PH_JOBS=2 bash scripts/build.sh && bash scripts/pack.sh` (extension only), then use `run_action` below with `tests/test_upstream_writer.py example_search_replace`. The sample revision was `06c4b858e6f1f49b27257c707f0bf71884e141d5`; its online SDK assets are not pinned. Each run used a fresh profile, private Xvfb/D-Bus and UNO port; installed native, shim and runtime hashes matched the OXT. Local evidence is under `build/search-evidence/`: each run has `version`, `oxt.sha256`, `installed.sha256`, `host.log`, `live.capture` and `status`.

### Hello World insertion and Undo (Linux, 2026-12-01)

The previous OXT failed the new selection test on 25.2: after a command TypeError the body remained `before sample after`. The fix accumulates plain text in a detached paragraph. `InsertContent([paragraph])` writes once through the existing session-bound Writer `PasteText` operation inside the command's Undo context. Attached paragraphs still append to their own paragraph; multiple paragraphs, rich content and extra insertion options are not supported. No new UNO service, general-purpose dispatcher, or custom Undo action.

Test-only OXT SHA-256: `e99a35d34dd4dc665ffa8102467a1d6c821b9592f5dd18d236f01e829ba502fa`. `PH_TEST_HOOKS=ON PH_JOBS=4 bash scripts/build.sh` and `bash scripts/pack.sh` built only the extension. Each isolated install's `pluginhost.so`, `js/api_shim.js` and `content/runtime.js` matched the archive. The clean sample revision and online SDK caveat below apply here too.

| Action on this OXT | LO 25.2.3.2 | LO 25.8.7.3 | Required observation |
|---|---|---|---|
| Hello World, selected word | PASS | PASS | Exactly one successful command; `before sample after` → `before Hello world! after` → one Undo restores `before sample after`. |
| Hello World, empty Writer | PASS | PASS (retry) | Exactly one successful command; empty → `Hello world!` → one Undo restores empty. |
| Physical **Replace text** menu | PASS | PASS (retry) | `before sample after` → `before Hello World! after` (capital W in the menu action). |

Local evidence: `/tmp/ph-hello.MDVH5E/`, one directory per action with `status`, `live.capture`, `version`, `installed.sha256` and (if reached) `host.log`. On 25.8 the first blank-document run (`258-helloworld.l5Bz`) still had an empty body at the assertion deadline; the page logged `loaded` and a command error **after** disposal. A retry (`258-helloworld.EZNX`) timed out before panel evidence. The first menu run (`258-menu.LWTA`) timed out locating the selected word through AT-SPI, before any click. The Writer gate now waits for page load or a command result before starting the body check. With unchanged OXT bytes, `258-helloworld.Md1n` and `258-menu.ivgN` each passed and exited 0 in fresh profiles. This proves the actions can complete, not that startup is consistently fast.

The 25.2 combined Stage 12 run (`252-permission.x13l`) logged both empty-grant denials but timed out (exit 124) without a read-only result; it is not a full pass. Running `tests/test_stage12.py hello-deny` and `tests/test_stage12.py hello-readonly` separately in freshly installed profiles then passed on **both** releases (four exits 0). Both empty-grant denials were present; read-only returned `abc`, rejected both writes and left the Writer body `abc`. This verifies each permission contract, not combined-session restart reliability. Earlier builds' results below remain separate.

### Earlier baseline: three unmodified Writer actions (Linux, 2026-12-01)

Working tree based on `e95f3476`; extension-only test build, OXT SHA-256 `cd48665a037f5433ffe8c339b92f17c2e85a7cb1867179e02a2fb33315cf92b4`. Sample checkout: ONLYOFFICE/sdkjs-plugins `06c4b858e6f1f49b27257c707f0bf71884e141d5`. The unmodified pages reference remote SDK assets: the sample revision pins the packages, **not** those assets. These are online interaction tests, not offline compatibility guarantees.

The first menu build handshook but registered nothing. The page SDK had replaced the injected plugin object before initialization. Restoring host transport on that object preserves its registered callbacks; localized leaf labels go into the existing native cache. LibreOffice supplies its dispatch handler with the owner frame directly; the host now uses that frame and refuses a frameless click. No new backend, on-open web round trip, or active-document fallback. Menus are still flattened and precomputed for a selection, not rebuilt for each selection type.

| Unmodified Writer action | 25.2.3.2 | 25.8.7.3 | Document evidence |
|---|---|---|---|
| `context_menu_example`: right-click selected `sample`, click visible **Replace text** | PASS | PASS | `before sample after` → `before Hello World! after`. Each host log records `replace_text` for the session that handshook. |
| `helloworld`: activate the deck (insertion runs on init) | FAIL | Not run | Expected `Hello world!`; body remained empty. QuickJS reported `TypeError: not a function`. The active sample variant calls the unimplemented `Api.CreateParagraph()` before `AddText` and `InsertContent`. |
| `example_search_replace`: fill and read back all three fields, click visible **OK** | FAIL | Not run | Expected `Ada Lovelace 12 St James Square`; body remained `%FIRST_NAME% %LAST_NAME% %ADDRESS%`. QuickJS reported the same TypeError. Source calls the missing `SearchAndReplace`; subsequent callback-driven commands were not reached. |

Local evidence under `/tmp/ph-menu-stage/`: `confirmed252.UY27/live.out` and `recapture258.RqtI/live.capture` contain the exact Stage 15 output; each has a sibling `host.log`. The earlier 25.8 capture had a click but no saved body output, hence the repeat. See `helloworld.riaU/` and `search-ui.U1ED/` for the failed actions; an earlier form run failed in AT-SPI before submission and is **not** the command failure above. On 25.2 the separate bundled `hello` control (no external SDK) passed Stage 4 and read selected `abc` (`control252.soC0/`). These runs do not measure menu latency, certify Calc actions, or validate the sample's image action.

Reproduce sequentially from the repository root with `LO_PROGRAM` set to the desired prebuilt office and `PLUGINHOST_PLUGINS_DIR` to the clean sample checkout:

```bash
set -e
export LO_PROGRAM PLUGINHOST_PLUGINS_DIR
export SAL_USE_VCLPLUGIN=gtk3 GDK_BACKEND=x11 SAL_ACCESSIBILITY_ENABLED=1
export NO_AT_BRIDGE=0 GTK_MODULES=gail:atk-bridge LC_ALL=C.UTF-8
export PLUGINHOST_ATSPI_PYTHON=/usr/bin/python3.11  # distro interpreter with pyatspi
"$PLUGINHOST_ATSPI_PYTHON" -I -c 'import pyatspi'
run_action() {
  local run; run=$(mktemp -d)
  export PLUGINHOST_PROFILE_DIR="$run/${PH_PROFILE_BASENAME:-profile}" PLUGINHOST_LOG="$run/host.log" PLUGINHOST_DATA_DIR="$run/data"
  LD_LIBRARY_PATH="$LO_PROGRAM" LIBREOFFICE="$LO_PROGRAM/soffice" UNOPKG="$LO_PROGRAM/unopkg" \
    bash scripts/install-linux.sh --profile "$PLUGINHOST_PROFILE_DIR" --oxt "${PH_OXT:-$PWD/dist/pluginhost-linux_x86_64.oxt}"
  echo "Evidence: $run"
  (set -o pipefail; timeout -k 5s "${PH_RUN_TIMEOUT:-110s}" xvfb-run -a dbus-run-session -- env LD_LIBRARY_PATH="$LO_PROGRAM" "$LO_PROGRAM/python" -u "$@" 2>&1 | tee "$run/live.capture")
}
# Pick one action per invocation; failures exit nonzero. Use an unused UNO port.
export PLUGINHOST_PORT=32815
run_action tests/test_stage15.py
# run_action tests/test_upstream_writer.py helloworld
# run_action tests/test_upstream_writer.py helloworld-selection
# run_action tests/test_upstream_writer.py example_search_replace
```

### Focused recheck: same OXT, two prebuilt offices

Test-only OXT SHA-256: `f923075652ade562481e4b63bf0bc05d397ea86acebb5a328c7276f808416745`. The installed native library and runtime script matched the archive on both releases. No LibreOffice source build.

| Live gate (GTK3/Xvfb) | LO 25.2.3.2 | LO 25.8.7.3 | What passed, including process exit |
|---|---|---|---|
| 12: empty and read-only grants | PASS | PASS | Empty grant denied read and command. Read-only returned selected `abc`; both text writes rejected with `PermissionDenied`; Writer still contained `abc`. |
| 14: selected Writer graphic | PASS | PASS | After selection and a fresh handshake, one request returned a PNG data URL: 93 decoded bytes, 2 × 1 pixels matching IHDR. An earlier result in the log was ignored. |

Local run artifacts: `/tmp/ph-final-review.93hrYt/{solo-252-12,live-258-12,retry-252-14,retry-258-14}.{out,log}`. Earlier overlapping attempts exceeded time or tool limits; a subsequent 25.2 stage 12 attempt timed out after the empty-grant case, before a read-only result. The cause was not established; all four PASS entries above have independent completed runs. These are not measurements of startup speed or stability.

To reproduce from the repository root, set `LO_PROGRAM` to a prebuilt office's `program` directory and run the live checks sequentially. Use fresh profiles (no restored deck); do not distribute the test-hook build.

```bash
set -e
PH_TEST_HOOKS=ON bash scripts/build.sh
bash scripts/pack.sh
export LO_PROGRAM LD_LIBRARY_PATH="$LO_PROGRAM" SAL_USE_VCLPLUGIN=gtk3 GDK_BACKEND=x11
export PLUGINHOST_PLUGINS_DIR="$PWD/tests/plugins" PLUGINHOST_TEST_MODE=1
for stage in 12 14; do
  run=$(mktemp -d)
  export PLUGINHOST_PROFILE_DIR="$run/profile" PLUGINHOST_LOG="$run/host.log" PLUGINHOST_DATA_DIR="$run/data"
  PLUGINHOST_TEST_UNOPKG="$LO_PROGRAM/unopkg" bash scripts/install-linux.sh --profile "$PLUGINHOST_PROFILE_DIR"
  timeout -k 6s 105s xvfb-run -a "$LO_PROGRAM/python" "tests/test_stage$stage.py"
done
```

Status key: PASS = measured and within the threshold; FAIL = measured and not within it; NOT VERIFIED = not measured on this machine. No row may say PASS without a measurement. Native build, packaging, provisioning, install/uninstall, static runtime-hardening checks, and the undocked fallback below are measured. Sidebar docking remains unverified. Two-document isolation is now measured (see checklist).

| # | Criterion (plan P-1, section 11) | Threshold | Status | Measurement and log | LibreOffice | Date |
|---|---|---|---|---|---|---|
| 1 | Plugin shown in the sidebar on Windows, macOS and Linux (X11 and XWayland) | shown on all three | NOT VERIFIED (Windows draft only; Linux sidebar docking `FAIL (seam)`, undocked window shown) | | | |
| 2 | Switching tabs, context change, undocking: no plugin restart | `webhost|created` once per document | PASS (undocked only) | Same-document deck switch appends no second `webhost|created` line (`tests/test_stage13.py`, `stage13b.log` on 25.2, `lo258-stage13.log` on 25.8). Scope corrected 2026-12-01: closing a document parks its own session by design (`src/plugin_panel.cxx:448` releases that document's browser) and a new unsaved document gets a fresh session key — the old "reuse across document close" claim (2026-11-29) predates per-document session isolation (stage 8/9) and contradicted it. Sidebar docking remains unverified. | LibreOffice 25.2.3.2 + 25.8.7.3 | 2026-12-01 |
| 3 | `callCommand` writes 10 000 cells; one Undo reverts it | <= 1000 ms; A1 empty after Undo | PASS | `tests/test_stage5.py` on 25.2.3.2: `fill_ms=22` (also 26/56 in probes), `.uno:Undo` leaves A1 empty. That build recorded its own `XUndoAction` because LibreOffice 25.2 `setDataArray` leaves a no-op undo action (measured in isolation). | LibreOffice 25.2.3.2 | 2026-12-01 |
| 4 | Infinite loop stopped by the watchdog; LibreOffice still works | TimeoutError; UNO answers | PASS | `tests/test_stage5.py`: `cmd_timeout` reports `TimeoutError: command exceeded 5000 ms`; `uno_alive_after_timeout=true` (`stage5f.log`). | LibreOffice 25.2.3.2 | 2026-12-01 |
| 5 | Browser process failure does not stop LibreOffice; plugin restarts | alive; `count=2` after restart | PASS | `tests/test_stage7.py`: kill 1 → `process-terminated`+`renderer-reload`+`loaded`; kill 2 → `recovery-exhausted`+`failure-page`+`renderer_failed|failures=1`; `created=1`, UNO alive (`stage7r.log`). | LibreOffice 25.2.3.2 | 2026-12-01 |
| 6 | One OXT works on two LibreOffice releases without rebuilding | stage 1-7 tests pass on A and B | PASS | Same `pluginhost-linux_x86_64.oxt` (md5 `1e447928cfb4cc21daa9f32b416c1dd9`) installed into fresh profiles of LO 25.2.3.2 and LO 25.8.7.3 (provisioned from the official DEB tarball to `/tmp/lo258root`). Stages 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 all measured PASS on 25.8 (`/tmp/ph-run/lo258-stage*.log`) alongside the 25.2 PASS rows. Two transient harness connect failures on 25.8 (stages 6/12 first attempts) were stale-process cleanup; both passed on retry. | LibreOffice 25.8.7.3 + 25.2.3.2 | 2026-12-01 |
| 7 | Plugin menu item appears with no visible delay | <= 300 ms (median of 20) | AT-SPI endpoint met; pixel presentation NOT VERIFIED | Physical right-click to first AT-SPI observation: 32.252 / 32.586 ms medians, 20/20 each; separate real action passed. Stage 11 times interceptor attachment instead. | LO 25.2.3.2 / 25.8.7.3 | 2026-12-02 |
| 8 | No GTK conflict on Linux with the gtk3 VCL plugin | no `Gtk-ERROR` | PASS (undocked scope) | All 2026-12-01 live runs (`/tmp/ph-run/*.out`, stages 1-12 on 25.2.3.2 and 25.8.7.3) completed with zero `Gtk-ERROR`; the expected `GtkPlug` warning on the undocked path is logged as `webhost|plug-rejected` and handled by the floating fallback. Sidebar-docked runs remain out of scope (`FAIL (seam)`). | LibreOffice 25.8.7.3 + 25.2.3.2 | 2026-12-01 |

## Linux build and packaging measurements

| Check | Status | Measurement |
|---|---|---|
| QuickJS-ng input | PASS | `scripts/fetch_quickjs.sh`; SHA-256 `28bcd89aa3683fd2a946537e5ce3f11cc46b5cbf3383c7561aaef3df5ff9f1dd`; source remains ignored under `third_party/quickjs-ng`. |
| UNO header generation | PASS | `scripts/gen_uno_headers.sh`; `/usr/lib/libreoffice/sdk/bin/cppumaker -Gc -Obuild/gen /usr/lib/libreoffice/program/types.rdb /usr/lib/libreoffice/program/types/offapi.rdb`. |
| Linux native build | PASS | `cmake --build build -j2` is up to date and `build/bin/pluginhost.so` is present (1,856,752 bytes; SHA-256 `80ba226a0f19077067cc8682ea81cf8527794cdd9f319e39ebd5d8a7606863cb`). |
| Linux backend identity | PASS | The measured build compiles `src/webhost_linux.cxx`; the old WebKitGTK draft was removed (R12). |
| UNO factory export | PASS | `nm -D --defined-only build/bin/pluginhost.so` contains `component_getFactory`. |
| POSIX path/plugin smoke | PASS | `c++ -std=c++17 -DNDEBUG -Isrc tests/linux_paths_smoke.cxx src/paths.cxx src/plugin_config.cxx src/json_mini.cxx -ldl -o /tmp/linux_paths_smoke && /tmp/linux_paths_smoke`; explicit checks remain active under `NDEBUG`, including the saved-URL collision regression. |
| Permission parser smoke | PASS | The existing `tests/linux_paths_smoke.cxx` now checks missing, empty, restricted, and mixed-type `hostPermissions`; `scripts/run_stage_tests.sh` compiles and runs it. |
| Saved-URL identity collision reproduction | PASS (fixed) | `pathToken()` now produces a deterministic bounded key from the full saved URL; the focused POSIX smoke proves the two previously colliding URLs receive distinct stable keys. `legacyPathToken()` remains available for one-way data-directory migration; ambiguous old/new directories are preserved and logged. | |
| Linux WebHost readiness queue | PASS (source/static; live covered) | The compiled Linux owner now queues pre-ready navigation (last-wins) and messages (FIFO), resets readiness on load start, and flushes only after the queued navigation finishes. Live flush is exercised by every stage that sends page→host messages after attach (stage 4/5 handshakes + commands; stage 11 attach cycles). | |
| Linux OXT packaging | PASS | `scripts/pack.sh` produced `dist/pluginhost-linux_x86_64.oxt`; archive contains `pluginhost.so`, Linux component URI, and `platform=linux_x86_64`. |
| Linux prebuilt staging | PASS | `scripts/pack.sh` regenerated `dist/pluginhost-linux_x86_64.oxt`; archive contains 16 files including `pluginhost.so` (809,411 bytes; SHA-256 `11ccce5360b85fb5d02529c157436a50fc556da0d8b54ba3297f8ae91ffdedbc`). Note: the OXT zip hash changes on every repack (zip metadata) while `build/bin/pluginhost.so` is stable at `80ba226a0f19077067cc8682ea81cf8527794cdd9f319e39ebd5d8a7606863cb`; do not chase the zip hash across repacks. |
| Linux install/uninstall | PASS | `/tmp/lo25fullroot/opt/libreoffice25.2/program` is present. A fresh profile copy was installed with `scripts/install-linux.sh --profile ...` (LibreOffice `unopkg add --force`), the extension registered, and the panel logged `webhost|created` under LibreOffice 25.2.3.2; uninstall is covered by `scripts/uninstall-linux.sh` and the static packaging gate. |
| LibreOffice runtime provisioning/install | PASS | The 25.2.3.2 relocated runtime at `/tmp/lo25fullroot/opt/libreoffice25.2/program` starts, reports `LibreOffice 25.2.3.2`, and runs `tests/test_stage1.py` (Writer and Calc). |
| LibreOffice embedding seam | FAIL (seam) | The repaired probe reaches child-window creation but reports no X11 handle under both GTK3/Xvfb and GTK3/XWayland. This blocks sidebar-docked panel validation for the current backend; undocked fallback rendering/reuse is measured separately. It is not a universal incompatibility claim. |
| Embedding spike (gtk3/X11 via Xvfb) | FAIL (seam) | With one isolated 25.2.3.2 office, `SAL_USE_VCLPLUGIN=gtk3`, `GDK_BACKEND=x11`, and `DISPLAY=:110`, the probe resolved UNO, loaded Writer, reported `libvclplug_gtk3lo`, and measured `child XID none`. The earlier URP disposal was a probe path-order bug: fallback distro UNO paths were inserted ahead of the selected relocated runtime. This result is a measured no-handle outcome for this runtime/session, not a universal LibreOffice incompatibility claim. |
| Embedding spike (gtk3/XWayland) | FAIL (seam) | With Weston headless + XWayland (`DISPLAY=:2`), the same isolated 25.2.3.2 runtime and gtk3 backend resolved UNO, loaded Writer, reported `libvclplug_gtk3lo`, and measured `child XID none`. This independently reproduces the no-handle result on XWayland; it does not establish support for native Wayland or GTK4. |
| Temporary LibreOffice >=7.6 provisioning | PASS | Official LibreOffice 25.2.3.2 Debian bundle was downloaded from the Document Foundation archive, SHA-256 checked, and extracted into a self-contained `/tmp/lo25fullroot` tree. `soffice --version` reports `LibreOffice 25.2.3.2`; the tree is still present on 2026-12-01 (`program/soffice`, `program/python`, `program/unopkg`). No repository third-party artifact was added. |

| Runtime-hardening static checks | PASS | `tests/check_linux_runtime_hardening.py` and `tests/check_host_service_lifecycle.py` pass. The WebKit failure callback remains guarded, and `HostService` now posts `markFailed` through the guarded main-thread queue. Runtime behavior is not verified. | |
| Linux JavaScript message escaping | PASS | `src/webhost_linux.cxx` escapes JSON string control characters before embedding messages in JavaScript, including common escapes and remaining bytes below `0x20`; `tests/check_linux_runtime_hardening.py` asserts the control-character cases. | |
| Linux rebuild after escaping fix | PASS | `cmake --build build -j2` rebuilt and linked `build/bin/pluginhost.so`; only the existing WebKitGTK deprecation warning for `webkit_web_view_run_javascript` was emitted. | |
| Consolidated Linux stage gate | PASS | `bash scripts/run_stage_tests.sh` runs shell syntax checks, the backend identity assertion, JavaScript tests, Python syntax checks, Linux static lifecycle/packaging/runtime/prebuilt checks, and XML parsing in one command. Live office stages remain explicitly skipped. | |
| Linux harness executable selection | PASS | `tests/check_linux_harness.py` verifies `LO_EXECUTABLE` override plus `soffice`/`soffice.exe` selection; `tests/harness.py` now supports Linux process startup without changing Windows behavior. Live UNO execution measured via stages 1-12 on 25.2.3.2 and 25.8.7.3. | |
| Linux X11 host guard | PASS | `src/webhost_linux.cxx` refuses WebKit construction unless GTK is on an X11 or XWayland display. A missing child XID creates an undocked `GtkWindow` with the same view. Static checks do not prove that window is visible. | |
| Undocked window fallback | PASS (undocked) | Live Calc at 11:09 on display `:0` logged plug rejection, `mode=floating`, handshake, and `webhost|loaded`. `xwininfo` mapped `Plugin Host` at `960x720+10+45`. Sidebar resize no longer sets that size. The page is not inside the sidebar. | |
| Floating window reuse | PASS (undocked) | Re-measured on 25.2.3.2 at 14:22 (`stage3r.log`): over 20 sidebar deck switches the panel is never disposed — `created=1 reattached=0 destroyed=0 disposed=0` (an earlier 11:18 run reported `reattached` on deck switch; the 25.2.3.2 probe shows the plugin panel persists through switches, so reattach events do not fire there). Document close still hides the floating window and a new document reuses it. Sidebar docking remains unsolved. | |
| Linux harness display contract | PASS | `tests/harness.py` refuses Linux panel startup when `DISPLAY` is unset; `tests/check_linux_harness.py` passed. Live UNO execution measured via stages 1-12. | |
| Refactoring-plan verification | PASS | Current `src/webhost_linux.cxx` guards URI parsing, mapping lookup, URI unescaping, canonical filesystem operations, and stream creation inside one exception boundary; failures finish the request with an error and do not call the session failure callback. It preserves the WebKit view across reparent, and `src/protocol_adapter.cxx` follows ADR-002 defaults for absent versus declared `hostPermissions`; panel migration verifies the saved URL token matches the session key before touching legacy directories and logs filesystem query errors instead of treating them as absence. `python3 -I tests/check_linux_runtime_hardening.py`, the Linux path smoke, `cmake --build build -j2`, `bash scripts/run_stage_tests.sh`, and `git diff --check` passed on 2026-11-30. Live renderer/resource classification (stage 10 healthy, stage 10b forced bad resource) and two-document session isolation (stage 8) are now measured. | |

## Remaining runtime-hardening checklist
- [x] Browser reattach after panel/deck transitions (live, undocked window). Sidebar docking remains open.
- [x] Renderer-vs-resource failure classification — **both halves live PASS (2026-12-03)**. Normal-load half: a healthy `hello` load reaches `webhost|loaded` with zero `load-failed`, `renderer_failed`, or `process-terminated` lines and UNO responsive (`tests/test_stage10.py`, run `/tmp/ph-engine/runs/25.2.3.2.wKCI`). Forced bad-resource half: `tests/plugins/bad-resource` declares its only variation as `missing.html`, so the host navigates a main-frame `pluginhost://` path that `onUriSchemeRequest` finishes with `G_IO_ERROR_NOT_FOUND`; `tests/test_stage10b.py` asserts `webhost|load-failed` → `webhost|recovery-exhausted` → `webhost|failure-page` → `webhost|resource-failed`, **no** `webhost|renderer_failed`, and UNO responsive. Live PASS on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.NlTq`) and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.Nn8z`). **Three product defects found by this gate:** (1) `HostService::markFailed` logged `renderer_failed` for every failure, blaming the renderer for a missing resource — now `FailureKind` (`Resource`/`Renderer`) is threaded from `onLoadFailed`/`onWebProcessTerminated` through `reportFailure` to a `resource-failed`/`renderer_failed` log (`src/webhost.hxx`, `src/webhost_linux.cxx`, `src/host_service.cxx`); (2) `LoadState.loaded()` treated a `LOAD_FINISHED` of an attempt that never started as success (WebKitGTK reports a custom-scheme main-frame failure as `load-failed` during STARTED, then sends `LOAD_FINISHED`), so a 404 was logged `webhost|loaded` — fixed by a `started` flag (`src/load_state.hxx`, regression case `finishBeforeStartIsNotLoaded` in `tests/load_state_check.cxx`); (3) the recovery load itself also emits `LOAD_FINISHED` for the still-missing resource, so the recorded `GError` is now consumed at `LOAD_FINISHED` to spend the recovery budget instead of logging success (`src/webhost_linux.cxx`). Renderer path unchanged and re-measured: stage 7 double-kill still logs `renderer_failed` (`/tmp/ph-engine/runs/25.2.3.2.PoBp`).
- [x] **Per-document session isolation** (live PASS 2026-12-01). Two Calc documents in one LibreOffice run create two distinct webhost sessions: `unsaved-0x7fcb1410c0e0` and `unsaved-0x7fca480607b0`, one `webhost|created|...|count=1` each (`/tmp/ph-run/stage8c.log`, `tests/test_stage8.py` PASS). The log `count` is a per-session create counter, not a global counter. Panel disposal when a second document window takes focus hides (not destroys) the session view by design (`src/plugin_panel.cxx` stage-3 semantics); saved-URL data-directory migration is measured by stage 9. Plugin JS state no longer crosses documents (QuickJS realm per session, see [QuickJS realm isolation](#quickjs-realm-isolation-per-document-2026-12-03)).
- [x] **Saved-URL session + legacy data-dir migration** (live PASS 2026-12-01, `tests/test_stage9.py`, `/tmp/ph-run/stage9b.log`). Save → close → pre-create legacy dir (`legacyPathToken` key, marker file) → reopen → `webhost|created|hello|<32-char pathToken>|count=1`, `panel|data-dir-migrated|oldDir -> newDir`, marker file present in the new dir, old dir gone, no failed/collision lines. **Fixed product defect found by this test:** `std::filesystem::is_directory(p, ec)` sets `no_such_file_or_directory` for a missing path, which the migration guard misread as a query failure, so migration never ran and the next attach logged a false `collision` (measured in `stage9a.log`; probe: missing path → `r=0 ec=2`). `src/plugin_panel.cxx` now treats ENOENT as absence.
- [x] Callback exception safety (live PASS 2026-12-01). A page command that throws (`command|error|hello|TypeError: UNO error:` in `stage8b.log`, `mem3.log`) does not take down the GLib/UNO loop: subsequent commands (`cmd_timeout` watchdog, context menu), later stages, and `doc1_alive` assertions all continue in the same run. Renderer-failure posting through `postToMainThread` is exercised by stage 7 (double-kill → failure-page → UNO alive).
- [x] Permission policy enforcement (live PASS 2026-12-01). New `tests/plugins/hello-deny` fixture (`hostPermissions: []`) + `tests/test_stage12.py`: the deny plugin attaches (`webhost|created|hello-deny|`), handshakes, and both gated message types are refused — `protocol|denied|hello-deny|executeMethod|needs document.read` and `protocol|denied|hello-deny|callCommand|needs document.edit` (`stage12a.log`); no plain-hello session in the same run.
- [x] Context-menu attachment guard (live PASS 2026-12-01). `ctxmenu|attached` is logged at `src/plugin_panel.cxx:282` only when `m_attached && !m_sessionKey.empty()` — every stage log shows it strictly after that stage's `webhost|created|...` line, and the stage 9 failure run shows the error paths (`data-dir-migration-query-failed`) preceding a *missing* context-menu attach for that panel. The happy path (guard passes and interceptor attaches) is measured across stages 1-12; the negative early-exit paths remain source-level assertions in `tests/check_linux_runtime_hardening.py`.
- [x] Linux WebKit reparent ownership (source/build PASS; live undocked reattach measured). The active `src/webhost_linux.cxx` retains the view reference until plug/floating fallback completes; the uncompiled WebKitGTK draft was not changed. Sidebar docking remains unverified.
- [x] HostService lifecycle/isolation (live PASS 2026-12-01). Stage 3: `created=1 reattached=0 destroyed=0 disposed=0` over 20 deck switches. Stage 8: two documents → two distinct session keys, sessions survive panel disposal (`hidden`, not destroyed). Stage 9: saved-URL session token + legacy data-dir migration. Stage 5: undo and watchdog around the shared command path.
- [x] Prebuilt remote integrity gate: HTTPS downloads now require an explicit SHA-256; local `.so` staging may omit it.

## Earlier cost samples and outstanding UI coverage
- WebKit memory: `mem4.rss` sampled helpers around 242 and 215 MB RSS while `mem4.log` recorded two distinct sessions. The sampler also matched its own command lines. Use the controlled PSS comparison above rather than adding these RSS values.
- Startup (`created` to `loaded`): 233 / 252 / 523 / 633 ms; median 387.5 ms (n=4). The sample does not separate warm and cold starts or measure a deck switch.
- High DPI, IME, screen reader: NOT MEASURED (deferred Linux UI coverage)

Static runtime-hardening checks: PASS (`tests/check_linux_runtime_hardening.py`, `bash scripts/run_stage_tests.sh`). Linux WebKitGTK keeps ordinary `load-failed` events separate from `web-process-terminated` renderer failure callbacks. The URI callback guard now covers parsing, mapping, URI unescaping, filesystem lookup, and stream allocation after `g_free(unescapedPath)`, while its unexpected-exception completion remains separate from renderer failure. The failure callback is guarded in `src/webhost_linux.cxx`, and its session mutation is posted to the guarded main-thread queue in `src/host_service.cxx`. Live callback behavior: normal-load no-misclassification measured (stage 10); forced bad-resource classification measured (stage 10b: `resource-failed`, never `renderer_failed`); renderer double-kill measured (stage 7, `renderer_failed`).

Host mapping determinism: PASS. `WebHostLinux::mapFolder()` replaces an existing hostname mapping in place instead of allowing navigation to select the first root while URI serving selects the last. The static contract, consolidated Linux stage gate, and native build pass. Live panel behavior: every stage's page load is served through the mapped `hello.plugin.invalid` host (stage 4/5 handshakes prove navigation selected the mapped root).

Migration directory guard: PASS. `PluginPanel::attachPlugin()` now uses `std::filesystem::is_directory(..., ec)` for both legacy and current saved-URL roots, so regular files are not treated as migration sources and filesystem errors remain observable. Focused runtime hardening, consolidated stage tests, native build, and `git diff --check` pass. Live migration measured (stage 9 PASS, including the ENOENT-is-absence fix).

## Next decision gate

Saved-URL identity is fixed in source and smoke-tested with a bounded dual-lane stable non-cryptographic hash. Migration is conservative: rename only when the legacy directory exists and the new one does not; preserve and log both directories when both exist. ADR-001 remains the separate product go/no-go decision and is not implied by this identity fix.

Session-key boundary hardening: PASS. `HostService::splitSessionKey()` rejects empty, missing, and repeated delimiters before protocol permission/configuration or command dispatch. Context-menu command URLs use the validated plugin id, and `sendEvent()` now names its full session-key contract explicitly. Verified by `python3 -I tests/check_linux_runtime_hardening.py`, `cmake --build build -j2`, `bash scripts/run_stage_tests.sh`, and `git diff --check` on 2026-11-30. This is a source/build gate; live malformed-key injection is not separately claimed.

## Consolidated next-task decision (2026-12-01)

Historical runs exercised the undocked Linux stage matrix and restore-crash reproducer; they are not a full rerun on the insertion OXT above. Earlier startup and RSS samples do not establish cold/warm deck-switch latency or per-panel memory cost. Sidebar docking stays `FAIL (seam)`. No backend redesign or new browser backend is authorized.

## Real ONLYOFFICE plugin load matrix (2026-12-01, Phase 5 first slice)

Three unmodified plugins from ONLYOFFICE/sdkjs-plugins were installed into the live plugins root and loaded on LibreOffice 25.2.3.2 via the UNO harness (Writer + Calc each, log `/tmp/ph-run/realplug.log`):

| Plugin | Category | Writer | Calc | Protocol/command failures at load |
|---|---|---|---|---|
| `helloworld` | simple | PASS | PASS | none (`protocol\|handshake`, panel/webhost created, page hidden cleanly on doc close) |
| `context_menu_example` | context menu | PASS | PASS | none at load; see Writer action results above for the click |
| `example_search_replace` | callCommand-heavy | PASS | PASS | none at load; see Writer action results above for submission |

Load-path compatibility measured clean: config.json parsing (real ONLYOFFICE keys like `isViewer`, `EditorsSupport`, `variations` tolerated), handshake, panel/browser lifecycle, and session isolation all behaved identically to the hello fixture. Interaction-path gaps (context-menu click, executeMethod calls from plugin buttons) remain the follow-up slice of Phase 5 and must be measured before any API-shim growth.

Phase 6 gap re-check: the native "plugin stopped" failure page already exists (`WebHostLinux::showFailurePage`, `src/webhost_linux.cxx:477`) with two renderer restarts before it appears — recorded as DONE, not open. QuickJS JSON replacement and shared browser process remain deferred (no measured failure / gated on Windows stage 7 respectively).

## Real-method interaction probe (2026-12-01, Phase 5 second slice)

`tests/plugins/probe-real/` calls selected `executeMethod` names. It is a synthetic probe, not the unmodified plugins' actions. Original observations on 25.2.3.2, Writer + Calc (`/tmp/ph-run/probe-real.log`):

| Method | Result | Meaning |
|---|---|---|
| `GetCurrentWord` | undefined (error path) | not implemented in `document_bridge.cxx` — shim gap |
| `ReplaceCurrentWord` | undefined (error path) | shim gap |
| `GetImageDataFromSelection` | undefined (error path) | shim gap |
| `UpdateContextMenuItem` | undefined (error path) | shim gap |
| `AddContextMenuItem` | `true` | supported via context-menu path |

These synthetic calls identified shim candidates, not working plugin features. The unmodified sample's **Replace text** calls `PasteText`, not `ReplaceCurrentWord`. An accepted `AddContextMenuItem` proves neither a visible native entry nor a document edit.

## Shim growth slice 1 (2026-12-01): GetCurrentWord / ReplaceCurrentWord

Implemented in `src/document_bridge.cxx` via a caret-anchored `XWordCursor` cloned from the view cursor (the user's selection is not hijacked). Measured live on 25.2.3.2 with `tests/plugins/probe-real` after rebuild/repack/reinstall (`.so` md5 `d33e1b17…` verified in the installed OXT cache): `current_word` `""` on an empty Writer doc (success, no crash), `replace_word` `true`, and Calc/stage1 PASS both. `GetImageDataFromSelection` and `UpdateContextMenuItem` remain the measured gaps for slice 2. Static gate `scripts/run_stage_tests.sh` PASS.

## Shim growth slice 2 (2026-12-01): UpdateContextMenuItem

Implemented in `extension/content/runtime.js`: `UpdateContextMenuItem` now maps to the same replace-semantics `contextMenu` message path as `AddContextMenuItem` (host cache is replaced on the next context-menu request; no host-side change needed). Measured live on 25.2.3.2 with `tests/plugins/probe-real` after rebuild/repack/reinstall: `update_menu` → `true` on Writer AND Calc, `add_menu` → `true`, `current_word` correctly errors on Calc (Writer-only contract), `replace_word` → `true` on Writer. Gates: `node tests/test_runtime.js` PASS, `scripts/run_stage_tests.sh` PASS.

At the end of slice 2 the probe still lacked selected-image extraction. See the corrected contract below.

## Regression certification after shim commits (2026-12-01)

Full live stage matrix re-run after shim slices 1-2 (`GetCurrentWord`, `ReplaceCurrentWord`, `UpdateContextMenuItem`):

- LibreOffice 25.2.3.2: stages 1,3,4,5,7,8,9,10,12,13 were recorded as passing. Stage 11 twice reported `Binary URP bridge already disposed`, then passed on retry. The failure cause is unresolved.
- LibreOffice 25.8.7.3: all 11 stages PASS on the first run (`/tmp/ph-run/matrix-258.log`, per-stage `.out` files).

Operational note: the stage tests depend on `PLUGINHOST_PLUGIN=hello` because `scanPlugins()` picks the first package alphabetically when the variable is unset — with the new real-plugin folders in the shared runtime plugins root, that would be `context_menu_example`. `tests/test_stage12.py` already self-pins `hello-deny`; the matrix runner pins `hello` for all other stages. No source change needed.

## Shim growth slice 3 (2026-12-01): GetImageDataFromSelection + method-error logging

The original gate accepted an old log line and returned a bare base64 string, not the object the plugin consumes. Its reported PASS is withdrawn. The revised bridge reads the selected PNG transferable and returns `{src, width, height}` (PNG data URL, pixel dimensions). Stage 14 selects a graphic and checks a new, one-shot reply. No image selection still returns an error; this host does not implement the upstream blank-image fallback or `PutImageDataToSelection`.

The sample plugin source (`ONLYOFFICE/sdkjs-plugins` at `06c4b858e6f1f49b27257c707f0bf71884e141d5`) also calls `AddContentControl` and `PutImageDataToSelection` in `context_menu_example/scripts/context_menu.js`. Three successful loads do not establish three working plugins. See the unmodified Writer actions above for the narrower feature results.

## QuickJS realm isolation per document (2026-12-03)

**Defect.** `CommandEngine` keyed its `JSRuntime`/`JSContext` by `pluginId` only, so two documents that used the
same plugin shared one JS realm (`globalThis`, shim module state) while `g_sessionKey` decided which document the
next native call would edit. The realm was never disposed: `CommandEngine::dispose()` had no callers.

**Fix.** The realm map is keyed by the full session key (`pluginId|documentToken`), so each document gets its own
realm, and the session-closed path in `HostService::acquire` disposes that realm before erasing the session.
`g_sessionKey` still selects the bound document, as before. Files: `src/command_engine.cxx`,
`src/command_engine.hxx`, `src/host_service.cxx`. Contract pinned in `tests/check_linux_runtime_hardening.py`.

**Live oracle.** New fixture `tests/plugins/engine-isolation` runs one `callCommand` on plugin init:
`A1` = the realm token that existed before the command (`absent` only in a fresh realm), `B1` = the page's own
token. Two Calc documents in one office; each must report `absent` with distinct page tokens. This is real document
state, so the gate runs on a release build (`PH_TEST_HOOKS=OFF`).

| Artifact | LO | doc1 A1 | doc2 A1 | Result |
|---|---|---|---|---|
| candidate `119519ac…` | 25.2.3.2 | `absent` | `absent` | PASS (`/tmp/ph-engine/runs/25.2.3.2.MJhr`, exit 0) |
| candidate `119519ac…` | 25.8.7.3 | `absent` | `absent` | PASS (`/tmp/ph-engine/runs/25.8.7.3.MKCc`, exit 0) |
| control `29cc0023…` (previous `dist`) | 25.2.3.2 | `absent` | `page-21v3rjwz4ee…` | **FAIL as expected** (`/tmp/ph-engine/runs/25.2.3.2.VCzB`, exit 1) |

The negative control is the important evidence: the old build returns doc1's page token from doc2's command, and the
new build does not. Gates: `bash scripts/run_stage_tests.sh` PASS, `git diff --check` clean. The candidate OXT was
built and packed in isolation (`/tmp/ph-engine/release`, `/tmp/ph-engine-pack`); `dist/` was **not** promoted and
remains `73e56d7c…`. The realm memory cost is now measured (~6 MiB per realm; see
[realm memory cost](#quickjs-realm-memory-cost-per-open-document-2026-12-03)). Not measured: reclamation while a
document stays open but its panel is parked (parking intentionally keeps the session and its realm).

## Per-document preference (localStorage) isolation (2026-12-03)

**Claim.** Each browser session creates its own `WebKitWebsiteDataManager` rooted at its own
per-document data directory (`src/webhost_linux.cxx:132-134`, `src/plugin_panel.cxx:387-389`). localStorage
is origin-scoped inside that directory, so two documents using the same plugin must not share a stored
preference.

**Live oracle.** New fixture `tests/plugins/pref-isolation` runs one `callCommand` on plugin init:
`A1` = the stored preference before this page wrote it (`absent` when the store was empty), `B1` = this
page's own token, `C1` = the store read back right after the write (`store-broken` when the write was not
visible). The gate (`tests/test_pref_isolation.py`) requires, per document, `A1=absent` AND `C1=B1`: the
`C1` positive control proves the store is writable and readable, so `A1=absent` cannot pass vacuously.

| Artifact | LO | doc1 A1 / C1=B1 | doc2 A1 / C1=B1 | Result |
|---|---|---|---|---|
| candidate `119519ac…` | 25.2.3.2 | `absent` / true | `absent` / true | PASS (`/tmp/ph-engine/runs/25.2.3.2.a8vj`, exit 0) |
| candidate `119519ac…` | 25.8.7.3 | `absent` / true | `absent` / true | PASS (`/tmp/ph-engine/runs/25.8.7.3.0lB4`, exit 0) |

Disk evidence in both runs: two separate `localstorage/pluginhost_pref-isolation.plugin.invalid_0.localstorage`
databases, one per document data directory, each containing the `ph.pref` key (WebKit stores it in the WAL,
not in the 4 KiB main file). The gate is non-vacuous on both releases. Static contract pinned in
`tests/check_linux_runtime_hardening.py` (per-session data manager creation). No host change or rebuild;
the candidate OXT `119519ac…` is **not promoted** and `dist` remains `73e56d7c…`.
Not measured: cross-profile isolation across two LibreOffice user profiles in separate processes, and
IndexedDB/CacheStorage isolation (different stores from localStorage, same per-session data-manager root).

## QuickJS realm memory cost per open document (2026-12-03)

**Question left open by the realm-isolation slice:** does one realm per document scale acceptably?

**Method.** `tests/measure_realm_cost.py` opens five Calc documents in one office, attaches the plugin,
settles, and samples the PSS of the whole office process tree after each document. The 256 MiB
`JS_SetMemoryLimit` is a ceiling, not an allocation, so only a measurement answers this. A/B control: the
same probe against `hello`, which does not run a `callCommand` outside test mode and therefore never creates
a realm.

| Plugin | Realms | Total PSS at 5 docs | Mean marginal per document |
|---|---|---|---|
| `engine-isolation` (runs a command) | 5 | 960 400 KiB | 164 575 KiB |
| `hello` (control, no realm) | 0 | 929 934 KiB | 158 539 KiB |

Marginal cost of one realm ≈ **6 MiB**; the other ~113 MiB per document is the WebKit browser session, which
predates the realm change. Realms are created lazily (`engineFor` is reached only from `run`), so a document
that never runs a command pays nothing. Runs: `/tmp/ph-engine/runs/25.2.3.2.tb5z` (fixture),
`/tmp/ph-engine/runs/25.2.3.2.UeUS` (control). Conclusion: no host change and no pooling work is justified;
"realm memory cost with many open documents" is closed. Remaining, unmeasured: reclamation when a parked
session's realm outlives its panel (parking keeps it by design).

## Forced bad-resource failure classification (2026-12-03)

**Question.** A missing main-frame resource must be reported as a resource failure, not a renderer
failure, and a 404 must never be logged as a healthy page load.

**Trigger.** `tests/plugins/bad-resource/config.json` declares its only variation as `missing.html`.
`loadPluginConfig` uses `variations[].url` verbatim and only requires it to be non-empty
(`src/plugin_config.cxx`), so the panel builds `https://bad-resource.plugin.invalid/missing.html`,
`mappedUrl` rewrites it to `pluginhost://…/missing.html`, and `onUriSchemeRequest` finishes the missing
file with `G_IO_ERROR_NOT_FOUND`. This is a *main-frame* navigation; a failed subresource emits only
`WebKitWebResource::failed`, which the host does not connect, so a subresource could not drive this gate.

**Measured sequence (25.2.3.2, run `25.2.3.2.NlTq`; identical on 25.8.7.3 `25.8.7.3.Nn8z`):**

```
webhost|created|bad-resource|…|count=1
webhost|load-failed|event=0 uri=pluginhost://bad-resource.plugin.invalid/missing.html error=plugin resource not found
webhost|recovery-exhausted|https://bad-resource.plugin.invalid/missing.html
webhost|failure-page|https://bad-resource.plugin.invalid/missing.html
webhost|resource-failed|bad-resource|…|failures=1
```

`tests/test_stage10b.py` PASS on both trees; it forbids `webhost|renderer_failed`, requires
`webhost|resource-failed`, and asserts UNO still answers (`doc.getSheets().getCount() >= 1`).

**Three product defects the gate exposed (each fixed, each guarded):**

1. `HostService::markFailed` logged `webhost|renderer_failed` for every failure. A missing resource is
   not a renderer crash. Fix: a `FailureKind { Resource, Renderer }` value is raised by `onLoadFailed`
   (`Resource`) and `onWebProcessTerminated` (`Renderer`), carried through `reportFailure`/`setFailureHandler`
   and the main-thread post into `markFailed(sessionKey, kind)`, which logs `resource-failed` or
   `renderer_failed`. Windows parity: `webhost_win.cxx` passes `FailureKind::Renderer`.
2. `LoadState.loaded()` reported `LOAD_FINISHED` as success even for an attempt that had never started.
   WebKitGTK delivers a custom-scheme main-frame failure as `load-failed` during STARTED (attempt 1) and
   then sends `LOAD_FINISHED`; the recovery load is requested synchronously inside the failure handler,
   so the old attempt's finish arrived numbered as the recovery attempt and a 404 was logged
   `webhost|loaded`. Fix: a `started` flag; `loaded()` ignores a finish before its attempt started.
   Regression case `finishBeforeStartIsNotLoaded` in `tests/load_state_check.cxx`.
3. The recovery load for the still-missing resource *also* emits `LOAD_FINISHED`, which would again read
   as success. Fix: `onLoadFailed` records the `GError` in `m_pendingLoadError`; `onLoadChanged` consumes
   it at `LOAD_FINISHED` and spends the remaining recovery budget (fails when spent) instead of logging
   `loaded`. Cleared on `navigate()` and on the next `LOAD_STARTED`.

**Non-regression.** Healthy path unchanged: stage 10 PASS, `webhost|loaded`, no `load-failed`
(`25.2.3.2.wKCI`). Renderer path unchanged: stage 7 double-kill still reloads once then logs
`recovery-exhausted` + `failure-page` + `renderer_failed|failures=1` (`25.2.3.2.PoBp`). Static gates:
`tests/load_state_check.cxx`, `tests/check_linux_runtime_hardening.py`, `tests/check_host_service_lifecycle.py`
all PASS; `bash scripts/run_stage_tests.sh` PASS; `git diff --check` clean. Promoted artifact `dist` is
unchanged at `73e56d7c…`; the candidate build lives only under `/tmp/ph-10b-pack`.

**Independent re-confirmation (2026-12-03, rebuilt from the on-disk source).** To rule out a stale build,
`build/bin/pluginhost.so` was rebuilt from the item-38 source (`cmake --build build -j2`, only pre-existing
WebKit deprecation warnings), packed to candidate `8fd5129d…` (promoted `dist` restored to `73e56d7c…`
untouched), and the gate re-run cold on both prebuilts: stage 10b PASS — `load-failed` → `recovery-exhausted`
→ `failure-page` → `resource-failed`, zero `renderer_failed`, UNO responsive — on 25.2.3.2
(`/tmp/ph-engine/runs/25.2.3.2.PWnR`) and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.N7ta`); healthy path stage 10
also PASS (`webhost|loaded`, no `load-failed`, `/tmp/ph-engine/runs/25.2.3.2.SxVI`).

## Calc: Smart Convert plugin-window command forwarding (2026-12-03)

The unmodified Chinese Formatter Smart Convert flow (select two cells, toolbar -> Smart Convert, Apply in the
report window) now edits the open document on both prebuilts:

```
B3:C3 ('你好,世界!', '中文?') -> ('你好，世界！', '中文？') via Smart Convert,
one Undo/Redo, D3 preserved
PASS Smart Convert end to end with one physical Undo and a clean office exit
```

Runs: 25.2.3.2 `/tmp/ph-engine/runs/25.2.3.2.5k1C`, 25.8.7.3 `/tmp/ph-engine/runs/25.8.7.3.DNfX`
(artifact `dcdd9e8bf71e9c33c0f5462b65da67bda69f072c0ac318af614931313688a5b9`). The host log shows the full
two-modal seam: `modal-load-started`/`modal-load-finished` twice, then exactly one
`command|ok|chineseautoformattool` after the Apply click, then `panel|disposed` -> `webhost|hidden` with a
clean exit. The test polls until both child loads finish, re-anchors the log mark after that, and treats the
edit as proven only by the cell readback: the formatting invariant is
`(type, NumberFormat, CellBackColor, note)`, and D3's `=13+29` is compared byte-for-byte. For a `TEXT`-typed
cell `getFormula()` returns the text itself, so the earlier `getFormula()` comparison would have wrongly
rejected a correct conversion; that is why the oracle changed.

Three seam defects found and fixed (candidate `dcdd9e8b…`, not promoted; `dist` stays `73e56d7c…`):

1. The report child page never ran its `init`. `WebHostLinux` now calls `postModalInit` (a synthetic
   `{type:'init',data:{}}`) on the child's `WEBKIT_LOAD_FINISHED`.
2. `protocol_adapter.cxx` `handleReady` omitted `editorType`; the plugin's dialog branches on it, so it now
   sends `"editorType":"cell"|"word"` from `editorTypeFor(model)`.
3. The blocking bug: `onModalMessage` capped `action` at 5 bytes. `"command"` is 7 bytes, so every
   parent-to-child command was rejected and returned empty, and `onReportPageData` never bound the Apply
   handler. `"show"` (4) and `"close"` (5) fit, which is exactly why window open/close and Settings worked.
   The cap is now 16 bytes. Separately, commands that omit `data` (upstream
   `winReport.command("onReportWindowClosed")` posts `{action:"command",id:5,name:...}` with no `data`,
   57 bytes) were dropped by a `!inner.empty()` guard; they are now forwarded as JSON `null`.

Regression on the same candidate: Settings form open/Escape/reopen-Return/Save still passes on both releases
(`/tmp/ph-engine/runs/25.2.3.2.mo5K`, `/tmp/ph-engine/runs/25.8.7.3.kEcq`) with B3:C3 and D3 unchanged.
`scripts/run_stage_tests.sh` PASS, `node tests/test_runtime.js` PASS, `node tests/test_api_shim.js` PASS,
`git diff --check` clean. Still open: cross-document preferences and item 14's direct-UNO diagnostic.

## Shim growth slice 4: GetSelectedContent on Writer and Calc (2026-12-03)

`executeMethod("GetSelectedContent", [{type:"text"}])` is the second step of the Chinese Formatter Smart
Convert path (`GetSelectedText` -> `GetSelectedContent` -> `Api.GetSelection()` fallback) and is also used
by the AI plugin's `GetSelectedContent("text")`. It is now implemented and gated on both editors:

```
{"calc": "content=calc-sel-1\tcalc-sel-2\n",
 "writer": "content=Hello selected content 123 got=true"}
selected_content: PASS
```

Runs: 25.2.3.2 `/tmp/ph-engine/runs/25.2.3.2.4V4h`, 25.8.7.3 `/tmp/ph-engine/runs/25.8.7.3.34gK`.
Candidate `e8051082f2ebdcaca102c41fec02ba742724ba3609e253695e95837e39f79793`; **not promoted**, `dist`
stays `73e56d7c…`. The gate runs on a `scripts/build.sh` release artifact with no test hooks; the fixture
reports through document cells and the Writer selection, so no `LogTest` is needed.

The two editors need different UNO reads, found by running both:

  `selection contains no text` (`/tmp/ph-engine/runs/25.2.3.2.QhAF`). The Writer branch reads
1. **Writer has no `text/plain` transferable flavor**; the earlier transferable-only implementation threw
   `selection contains no text` (`/tmp/ph-engine/runs/25.2.3.2.QhAF`). The Writer branch reads
   `writerCursor()->getString()`, matching `GetSelectedText`. *(Slice 63 corrected the endpoint arithmetic in
   that shared walk — see "Slice 63" below; the flavor conclusion here is unchanged.)*
2. **Calc has no text cursor.** Its selection only exists as the controller transferable's `text/plain*`
   flavor, which delivers rows separated by newlines, cells by tabs, and a trailing newline after the last
   row. The first expectation without that trailing `\n` failed on `/tmp/ph-engine/runs/25.2.3.2.el1B`;
   the gate now asserts the measured wire format.
3. `writer.insertText` replaces the live selection, not the caret, so `gotoEnd(False)` alone (collapsed)
   reported `'Hello selected content 123content= got=true'` (`/tmp/ph-engine/runs/25.2.3.2.kOyp`). The
   gate selects with `gotoStart(False)` + `gotoEnd(True)`.

`isReadOnlyMethod` now includes `GetSelectedContent`, so a plugin with only `document.read` may call it.
Regressions on the same candidate: Smart Convert PASS on both prebuilts
(`/tmp/ph-engine/runs/25.2.3.2.SP1K`, `/tmp/ph-engine/runs/25.8.7.3.H1wQ`), Settings form PASS on both
(`/tmp/ph-engine/runs/25.2.3.2.NDLN`, `/tmp/ph-engine/runs/25.8.7.3.VUMQ`), `scripts/run_stage_tests.sh`
PASS, `node tests/test_runtime.js` PASS, `node tests/test_api_shim.js` PASS, `git diff --check` clean.

### Two drifts recorded, not fixed (YAGNI)

- *(Corrected 2026-12-04; slice 15 changed the counts again.)* `docs/API_COVERAGE.csv` is now **2116** data rows
  (2084 `TODO`, 19 `DONE`, 13 `MAPPED-LIMITED`) and **is** read by a gate: `tests/check_coverage.py`, wired at
  `scripts/run_stage_tests.sh:137`. The original "2114 rows, all `TODO`, no gate reads it" statement above is
  stale and kept only as history. `cards/` and `docs/recipes/` still do not exist, so `scripts/check_card.py`
  and `tests/run_member.py` remain unwired; `extension/js/api_shim.js` is still the shim authority.
- *(Regenerated 2026-12-04 from the local 66-plugin corpus.)* `docs/API_USAGE.csv` now lists **541**
  members over **56** distinct plugins, **140** of them absent from `docs/API_INVENTORY.csv` and **173**
  flagged `in_api_examples=no`. Most used
  unimplemented names are `Event` (10 plugins), `Callbacks` (8), `Deferred` (8), the content-control group
  (`AddContentControl`, `SelectContentControl`, `GetContentControls`, 3 each), `GetData` (5) and `GetRow`
  (4). **Correction (slice 7):** `Event`/`Callbacks`/`Deferred`/`Tween`/`Decorate`/`Extend`/`GetData` are
  vendored-library false positives (jQuery, select2), not ONLYOFFICE API work — measured at 22/22/24/22/17/17/17
  plugins before the `scripts/inventory.py` vendor-skip fix and **0** after (see deviation #5 in
  `FULL_API_STATUS.md`). Do **not** rank them as candidates. The genuine remaining candidates from that
  list are the content-control group and `GetRow`/`GetData` *call sites that survive the vendor skip* in the
  corpus that produced this file; `API_USAGE.csv` was built from a 34-plugin corpus that is not locally
  reproducible and must be regenerated from that corpus before its counts are trusted again.
- A release build has no `PH_TEST_HOOKS`, so `LogTest` returns `method not supported: LogTest`
  (`/tmp/ph-engine/runs/25.2.3.2.8tdi`). Any gate that needs `LogTest` must use a hooks-enabled build;
  the new gates deliberately avoid it.

`GetSelectedText` also throws for a Calc selection (`active document is not a text document`), which is why
Smart Convert falls through to `GetSelectedContent` and then to the `Api` shim. That fallback chain is now
covered on both editors.

## Shim growth slice 5: GetVersion, GetSelectionType and Writer ReplaceTextSmart (2026-12-03)

The smallest real plugin that proves this slice is the **unmodified upstream Typograf**. Its
"Correct text" button runs the exact decision chain six translator plugins share:

```
GetSelectedText -> GetVersion -> (string?) -> GetSelectionType -> "text"? -> Api.ReplaceTextSmart : PasteText
```

Before this slice only `GetSelectedText` existed. `GetVersion` was `method not supported` (so the
plugin kept the `PasteText` fallback), `GetSelectionType` was missing, and `Api.ReplaceTextSmart`
was Calc-only — it reached `calc.activeSheetName` and threw in Writer. A physical click on the
shipped baseline therefore changed nothing.

**Proof on the real plugin (physical click, Writer document effect):**

```
"Hello \"world\"" -> "Hello ‘world’"    (Typograf default locale en-GB quotes rule), one Undo
```

| Run | OXT | Editor | Result |
|---|---|---|---|
| `/tmp/ph-engine/runs/25.2.3.2.WjET` | candidate `260d2b4d…` | Writer 25.2.3.2 | PASS |
| `/tmp/ph-engine/runs/25.8.7.3.KlXc` | candidate | Writer 25.8.7.3 | PASS |
| `/tmp/ph-engine/runs/25.2.3.2.DDTz` | baseline `73e56d7c…` | Writer 25.2.3.2 | FAIL, text unchanged |
| `/tmp/ph-engine/runs/25.2.3.2.QXvW` | baseline | Writer 25.2.3.2 | FAIL, text unchanged (2/2 control) |

**Implementation (three small, shared changes):**

1. `src/document_bridge.cxx` `callDocumentMethod`: `GetVersion` returns the host API level `"1.0.0"`,
   deliberately not a LibreOffice release number — a plugin that reads a *low* version takes its
   conservative branch, which is what an incompletely covered host should advertise. `GetSelectionType`
   returns `"text"` for a non-empty Writer selection and any Calc cell selection, `"none"` otherwise;
   graphical selections are `"none"` (the supported image path remains `GetImageDataFromSelection`).
2. `src/protocol_adapter.cxx` `isReadOnlyMethod`: both new methods are read-only (a `document.read`
   grant may call them).
3. `extension/js/api_shim.js` `Api.ReplaceTextSmart`: a Writer branch, reached when `calc.activeSheetName`
   is absent (a Writer session has no active sheet). It writes once through the existing native
   `writer.insertText` over the live selection, joining the supplied strings with the caller's
   `newLine`, so the whole replacement is a single Undo action. Calc keeps its per-cell row-major write.
   **Superseded by slice 63 (MLR-73):** the join is gone — the Writer branch now delegates to
   `writer.replaceTextSmart`. The initial formatting claim was too broad; see the
   [run-level checks and limits](#writer-smart-replacement-on-linux).
   The join destroyed paragraph marks, so a two-paragraph selection collapsed into one.

**Synthetic gate, both editors:** `tests/test_version_probe.py` + `tests/plugins/version-probe` reports
the two method answers through document state (`version=1.0.0 sel=text`) and, on Calc, replaces the
selected B3:C3 with `SMART-1`/`SMART-2` in one Undo; on Writer the selection becomes the report text.
PASS on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.MPG6`) and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.m2x7`).

**Regressions on the same candidate** (the shim change touches the Smart Convert path):

- Smart Convert end to end, one physical Undo/Redo: PASS `/tmp/ph-engine/runs/25.2.3.2.Zs0V`,
  `/tmp/ph-engine/runs/25.8.7.3.t6dR`.
- `ReplaceTextSmart` Calc gate: PASS `/tmp/ph-engine/runs/25.2.3.2.HNjL`, `/tmp/ph-engine/runs/25.8.7.3.i9ql`.
- Settings form (open/Escape/reopen/Save): PASS `/tmp/ph-engine/runs/25.2.3.2.HTwd`, `/tmp/ph-engine/runs/25.8.7.3.8oya`.
- `GetSelectedContent` both editors: PASS `/tmp/ph-engine/runs/25.2.3.2.4sNU`.
- `node tests/test_api_shim.js` and `node tests/test_runtime.js` PASS (the shim test now pins the Writer
  branch: probe attempted, then a single `writer.insertText`, never `calc.selection`).
- `scripts/run_stage_tests.sh` PASS, `git diff --check` clean.

Candidate OXT `260d2b4d9f8203e8011dffa32349ee314b5320508e63b0983cdd1564f3de1917`; **not promoted**,
`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…`.

### Limits and the one thing not claimed

- `GetVersion` is the host API level, not a LibreOffice version. A plugin that compares it against a
  real editor version (e.g. Mendeley's `editorVersion` gating of `StartAction`) will see `1.0.0` and take
  its oldest path. That is honest, not compatibility: nothing here claims version-specific behavior.
- ~~Writer `ReplaceTextSmart` joins the strings into one paragraph run; it does not restore per-paragraph
  structure with mixed formatting.~~ **Withdrawn by slice 63 (MLR-73).** This was not an upstream-compatible
  limitation: sdkjs writes one paragraph per entry, and the Serbian Text Converter splits on `\r` precisely
  so the host restores them. The join merged paragraphs. The one-Undo contract is kept.
- Only the `"text"` and `"none"` selection types are distinct. `"drawing"` is reported as `"none"`.

### Shim growth slice 6: Calc PasteText, the spreadsheet insert path (2026-12-03)

The unmodified **Quick Translator** plugin declares `EditorsSupport: ["word","cell","slide"]` and its
physical **Insert** button calls `executeMethod("PasteText", [text])` directly, with no `GetVersion` or
`GetSelectionType` gate (`quicktranslator/plugin.js:693,712`); **Thesaurus** does the same on a synonym
click (`thesaurus/scripts/synonim.js:60`). The host implemented `PasteText` only for Writer through a
view cursor, so on a Calc session it threw `active document is not a text document` and the insert
silently did nothing. Eleven to twenty upstream files call `PasteText`; the two above are reachable in a
spreadsheet without any version/selection branch.

**Fix — a native Calc branch, one Undo, literal text.** `document_bridge.cxx` now detects a Calc model
and routes `PasteText` to a new bounded writer `callCalcPasteText` in `api_bridge.cxx` instead of the
Writer cursor. The writer resolves the selection's top-left, splits the payload (rows on `\n`, normalising
`\r\n`/`\r`; columns on `\t`; a trailing newline is a terminator, not an empty row), and writes the block
that the *payload* defines — so a multi-line paste can extend past the selection, matching the ONLYOFFICE
spreadsheet clipboard. It reuses the existing per-cell guards (`requireCommandUndo`, `requireUnprotected`,
`requireRangeOnSheet`, `requireStandaloneCell`), keeps the 1,000,000-cell bound, and preflights every
supplied cell (merged/array/protection) before editing. Because `executeMethod` does not open an Undo
context, the paste owns one via `beginUndoContext`/`endUndoContext`, so it is exactly one Undo action with
rollback on error and no entry for empty input. Text is written with `XTextRange::setString`, so a leading
`=` stays literal text (recorded limit: a pasted formula-like string does not become a formula).

**Synthetic gate, Calc:** `tests/test_paste_text.py` + `tests/plugins/paste-text` selects B2, seeds B2/C2,
pastes the 2x3 payload from the fixture's page-side `init`, and asserts B2:D3 == the payload block, B2's
cell type is `TEXT` (not `FORMULA`), the paste plus the fixture's report `callCommand` are exactly two Undo
actions (proving the paste is one step), and undoing restores the seeds. PASS on 25.2.3.2
(`/tmp/ph-engine/runs/25.2.3.2.rFyJ`) and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.j53N`).

**Negative control:** the promoted `dist` OXT `73e56d7c…` fails the same gate — `result=false`, nothing
written, only the fixture's report action remains (`/tmp/ph-engine/runs/25.2.3.2.TaUS`). So the gate
measures the fix, not the ordering.

**Regressions on the candidate** (the change touches `document_bridge.cxx` and `api_bridge.cxx`):

- `version_probe` both editors: PASS `/tmp/ph-engine/runs/25.2.3.2.zfn3`, `/tmp/ph-engine/runs/25.8.7.3.Ox8A`
  (the first 25.8 attempt hit the known intermittent opener hang at 88% CPU; a clean retry passed).
- `GetSelectedContent` both editors: PASS `/tmp/ph-engine/runs/25.2.3.2.x1BL`, `/tmp/ph-engine/runs/25.8.7.3.0tl9`.
- Smart Convert end to end, one physical Undo/Redo: PASS `/tmp/ph-engine/runs/25.2.3.2.15YI`,
  `/tmp/ph-engine/runs/25.8.7.3.ADvJ`.
- Settings form (open/Escape/reopen/Save): PASS `/tmp/ph-engine/runs/25.2.3.2.ysxn`,
  `/tmp/ph-engine/runs/25.8.7.3.tpa3`.
- Unmodified Typograf physical click in Writer: PASS `/tmp/ph-engine/runs/25.2.3.2.zZUV`,
  `/tmp/ph-engine/runs/25.8.7.3.m6kh`.
- `node tests/test_api_shim.js`, `node tests/test_runtime.js`, `scripts/run_stage_tests.sh` PASS;
  `git diff --check` clean.

Candidate OXT `76f4b1e99d37c2d59952f2755ae1134dba710c46c38bfcb9b3060c23566cd57c`; **not promoted**,
`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (restored from the guard copy after the pack step).

### Limits and the one thing not claimed

- Paste is literal text: a leading `=` is stored as TEXT, not evaluated. ONLYOFFICE's own value setter
  would coerce it to a formula; the host's narrower literal contract is deliberate and recorded.
- `GetSelectionType` still reports `"text"` for any Calc cell selection. This is correct for Calc (a sheet
  always has an active cell) and pinned by `test_version_probe.py`; changing it to `"none"` for an empty
  selection would not unlock any additional plugin (the six translators already take `ReplaceTextSmart`
  with a cell selected) and would regress that measured pass, so it was left unchanged.

### Defect fixes and coverage cleanup, slice 7 (2026-12-03)

This slice was review-driven: it re-verified earlier claims, fixed what failed that check, and removed
duplicated test code. It does not add a plugin-visible method; the plugin-visible candidate changes are
the same as slice 6 plus the honesty fixes below.

**The inherited "compiles clean" claim was false.** `scripts/build.sh` failed with
`src/document_bridge.cxx:214/234: 'args' was not declared in this scope`: the earlier duplicate-parse
removal had deleted the only top-level `parseJson(argsJson, args)` in `callDocumentMethod` while three
branches still used `args`. The fix parses once at the top of the function-try-block; the redundant local
parse inside the `GetSelectedContent` branch was removed. Build now succeeds and `component_getFactory`
is exported.

**Regression caught in the first version of that fix, and corrected.** The first repair also rejected a
non-array argument at the top of the function. That is wrong: the unmodified marketplace corpus calls
`executeMethod("PasteHtml", argsObject)`, `ResizeWindow(argsObject)`, `GetAllAddinFields(undefined)` and
`Undo(null)` (measured with a `grep` over `/tmp/onlyoffice-marketplace-research/sdkjs-plugins/content`).
Those must reach the trailing `method not supported: <name>` throw, not a bogus "arguments must be a JSON
array". The top-level check is now only `arguments are not valid JSON`; `GetSelectedContent` alone
requires an array and reports `GetSelectedContent arguments must be a JSON array`. Candidate
`1bfefcc5…` is the corrected build.

**Honesty fixes in the same seam (all compiled in):**

- `executeMethod` arguments are echoed back losslessly via `pluginhost::encodeJson` instead of a lossy
  hand-rolled JSON string (`src/protocol_adapter.cxx`).
- `endUndoContext` returns false and logs `command|undo-failed` when the undo context could not be
  closed or the rollback could not be proven; callers do not report success on a false return.
- `beginUndoContext` no longer swallows its failure silently: a thrown UNO error logs
  `command|undo-begin-failed` and the command continues without a grouped Undo context, so a later
  "one Undo did not revert this" report has a host-side cause.
- `GetSelectedContent` refuses a non-string or non-`"text"` `type` explicitly instead of answering a
  text request for any format. Upstream contract: `/tmp/sdkjs_full/common/apiBase_plugins.js:1351-1364`
  accepts `"text"`/`"html"`; only `"text"` is implemented.
- The new `tests/json_roundtrip_check.cxx` gate compiles in `scripts/run_stage_tests.sh` and proves the
  JSON encode/parse path used by the fix.

**Coverage rows corrected:** the Calc literal-paste and selection-refusal rows cited `MLR-5`
(generated identifiers), which does not describe them. ADR-003 gained amendment round 3 with three
scoped rules — `MLR-16` (Calc shared-write value coercion and bounds), `MLR-17` (literal-text paste),
`MLR-18` (an unsupported selection format is refused, not faked) — and `docs/API_COVERAGE.csv` rows
`M0010`/`M2071`/`M2097` now cite those rules. `scripts/check_card.py` parses `MLR-1…MLR-18`.

**Inventory false positives fixed:** `scripts/inventory.py` `SKIP_DIRS` did not exclude vendored
libraries, so unminified upstream plugin trees counted vendored identifiers (`Callbacks`, `Deferred`,
`Tween`, `Decorate`, `Extend`, `GetData`) as plugin usage. With `vendor` and `bower_components` added,
a measured run on the unminified 66-plugin clone
(`/tmp/onlyoffice-marketplace-research/sdkjs-plugins`) removed **282 phantom names** (`Callbacks`
22→0, `Deferred` 22→0, `Event` 24→0, `Tween` 22→0, `Decorate`/`Extend`/`GetData` 17→0) while real
members (`GetDocument`, `AddText`, `PasteText`) stayed unchanged. Recorded as deviation **#5** in
`docs/FULL_API_STATUS.md` (following items renumbered 6/7). The committed `docs/API_USAGE.csv` was
built from a 34-plugin corpus that is **not** locally reproducible from the 66-plugin clone; it was
**not** blindly regenerated.

**Historical card factory marked as such:** `templates/README.md` carries a banner and the
`FULL_API_STATUS.md` F7/F9 rows now say "historical, not wired into any gate", so the factory cannot be
mistaken for an active inventory source.

**Test-harness dedup (previously deferred in the 2026-12-01 review):** `tests/harness.py` gained `sheet()`
and `wait_cell()` (prefix match by default, `exact=True` for equality), and the seven duplicated
`_sheet`/`_cell`/`_wait_cell` copies were removed from `test_paste_text.py`,
`test_selected_content.py`, `test_version_probe.py`, `test_engine_isolation.py`,
`test_pref_isolation.py`, `measure_realm_cost.py` and `test_replace_text_smart.py`. All affected files
pass `py_compile` and an AST import check; live gates below re-run the changed tests.

**Static gates:** `bash scripts/run_stage_tests.sh` → PASS (no failures), including the new JSON
round-trip gate; `node tests/test_api_shim.js` and `node tests/test_runtime.js` PASS;
`git diff --check` clean.

**Live regressions on candidate `de7208b4f929a546caeb4e474d6c017d37930a723a46432e44fd9a5aff8d1c97`**
(built hooks-off from `build/bin/pluginhost.so`, 2026384 bytes):

- `selected_content` PASS on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.UgCY`) and 25.8.7.3
  (`/tmp/ph-engine/runs/25.8.7.3.13o9`; the first 25.8 attempt `…ek13` exited 134 in the known
  WebKitGTK shutdown abort, with no assertion failure and no dump attributed to the source change).
- `version_probe` PASS on 25.2.3.2 (`25.2.3.2.QzrK`) and 25.8.7.3 (`25.8.7.3.dXky`; the earlier
  `…u1Sr` attempt completed its command (`command|ok|version-probe` in `host.log`) but hit the known
  teardown `X IO Error` hang, exit 124 — recorded as the intermittent, not a product failure).
- `paste_text` PASS on 25.2.3.2 (`25.2.3.2.diHs`) and 25.8.7.3 (`25.8.7.3.nVY0`).

**Final candidate `1bfefcc51069b4d58c600c1cca5d21bd33098bc27246e9b88a461426eb03e147`** (corrected
argument check + the `undo-begin-failed` log) re-passed every touched gate on **both** releases:
`selected_content` (`25.2.3.2.y4pC`, `25.8.7.3.rSMH`), `paste_text` (`25.2.3.2.s9HM`,
`25.8.7.3.6Yyi`) and `version_probe` (`25.2.3.2.JSqo`, `25.8.7.3.ISnC`) — all exit 0 with the PASS
line. An earlier interim candidate `33d8bc5b…` (before the argument-check correction) had also passed
`paste_text` (`25.2.3.2.lA4b`, `25.8.7.3.Tdfw`) and `version_probe` (`25.2.3.2.HC8B`); it is superseded
by `1bfefcc5…`.

**Not run, and why:** the Writer upstream-form gate `test_upstream_writer.py example_search_replace`
failed fast because its pinned upstream sample directory is absent from the local corpus (the run
loaded the panel but found no plugin package: `/tmp/ph-engine/runs/25.2.3.2.rh5m`). The search/replace
slice-6-era evidence stands on the earlier runs recorded above; re-running this gate requires the
pinned sample plugin, not a fabricated fixture.

Candidate OXT `1bfefcc5…` is **not promoted**; `dist/pluginhost-linux_x86_64.oxt` remains the
promoted `73e56d7c…` (restored from the guard copy after each pack step).

## Shim growth slice 8: Calc GetSelectedText and executeMethod CloseWindow (2026-12-03)

Two plugin-visible gaps, then a review-driven correction pass on the first.

**CloseWindow (M2070).** Upstream ai/insertQR/videoembedder/zhipu/doc2md call
`executeMethod("CloseWindow", ...)` to hide their panel; it reached the document bridge and threw
`method not supported: CloseWindow`. `extension/content/runtime.js` now intercepts it before the native
round trip and calls the existing `executeCommand("close")` path (`src/protocol_adapter.cxx` hides the view,
session retained for reopen), reporting a truthy callback. Gate `tests/test_close_window.py` passes on both
prebuilts (`25.2.3.2.kCTQ`, `25.8.7.3.pEHQ`): A10=`closewindow=true`, a fresh `protocol|close|` line.
"Hidden" is the view; the session is not destroyed, so a later open reuses it without a reload.

**GetSelectedText (M1030) on Calc.** Upstream translation/typography/converter plugins call
`executeMethod("GetSelectedText",[props])` on a spreadsheet and split the reply on
`TableCellSeparator`/`TableRowSeparator`. The host routed it only to a Writer view cursor, so Calc threw
"active document is not a text document". It now reads the controller transferable for a Calc selection.

**Two defects the first cut shipped, found by a read-only challenge and re-verified live, then fixed:**

- *Data corruption on a single-cell selection.* The first cut split the transferable on raw `\t`/`\n` and
  re-joined with the requested separators. A 1x1 selection is **not** escaped by Calc, so a cell containing a
  tab became `a|b` when the plugin asked for `"|"` (ONLYOFFICE returns `a\tb`), and a cell of just `"\n"`
  returned `""` (total loss). Measured on the first candidate (`25.8.7.3.6mir`, `25.8.7.3.2HLL`,
  `25.8.7.3.S6ak`). Fix: re-join only when the selection is one rectangular range spanning more than one cell
  (`isMultiCellRectangle`); otherwise return the transferable verbatim. Multi-cell ranges are safe because LO
  flattens embedded separators when copying (`25.8.7.3.pyv9` confirmed).
- *Empty selection was an error, not `""`.* An empty cell advertises `text/plain` but throws
  `UnsupportedFlavorException`; the host turned that into a method error and the callback got `undefined`.
  Upstream guards `if (data == '')` (typograf, deepl, apertium, bergamot, ...) then take neither branch, and
  `insertQR` calls `.trim()` on `undefined` and throws. Fix: catch the flavor exception and return `""`
  (ONLYOFFICE's reply), including when no text flavor exists at all.

Two misleading comments were also corrected (a trailing newline exists only for multi-row selections; the SDK
forwards unset separators as `undefined`, so the host is the real defaulting site).

**Contract note (correct, not changed).** Calc returns each cell's **displayed text** (formatted number, computed
formula), matching ONLYOFFICE. Recorded as ADR-003 round-4 rule MLR-19; M1030 states MAPPED-LIMITED/MLR-19, M2070
states DONE.

**Gate.** `tests/test_get_selected_text.py` now covers, in one hooks-off artifact: a multi-cell range of
text/number(`0.00`)/percent(`0.0%`)/formula cells with three separator requests; a single cell containing a tab;
a single cell containing a newline; an empty cell; and the unchanged Writer path. It asserts display text
(`42.00`, `37.5%`, `3`), single-cell verbatim, and `""` for empty.

| Gate (hooks off, fresh profiles) | 25.2.3.2 | 25.8.7.3 |
|---|---|---|
| `test_get_selected_text.py` (multi-cell display text + separators, single-cell tab/newline verbatim, empty `""`, Writer) | PASS `YcQE` | PASS `2YUw` |
| `test_close_window.py` | PASS `kCTQ` | PASS `pEHQ` |
| `test_selected_content.py` (raw clipboard layout unchanged) | PASS `mbNR` | PASS `iUg5` |
| `scripts/run_stage_tests.sh`, `node tests/test_runtime.js`, `node tests/test_api_shim.js`, `git diff --check` | PASS | PASS |

The first 25.2 attempt (`RfNW`) produced no test output before the runner killed it (exit 124, no `host.log`);
the clean rerun `YcQE` passed. Recorded as the known teardown/startup intermittent, not a product failure.

Candidate OXT `db17eb35…` (`/tmp/ph-candidate-slice8b.oxt`) is **not promoted**;
`dist/pluginhost-linux_x86_64.oxt` remains the promoted `73e56d7c…` (restored from the guard copy after the pack
step and re-hashed).

## Shim growth slice 9: `executeMethod("Undo"/"Redo"/"CanUndo"/"CanRedo")` (2026-12-04)

**Gap.** Upstream Text Cleaner reverts a batch by calling `executeMethod("Undo")` once per applied step
(`textcleaner/scripts/textcleaner.js:498`) and gates its revert button on `executeMethod("CanRedo")`
(`:517`); Text Highlighter uses the same undo loop (`texthighlighter/scripts/code.js:228`). The host had no
branch for these four names, so every call reached `throw std::runtime_error("method not supported: " + name)`
(`src/document_bridge.cxx`). The ONLYOFFICE-style callback therefore received `undefined`
(`extension/content/runtime.js:58-62`), the undo recursion counted down and finished, and **nothing was
reverted** — the plugin reported success while the document stayed edited. That is a silent data-integrity
defect, not a missing nicety.

**Fix.** `src/document_bridge.cxx` maps the four names onto the document's own `XUndoManager`
(`sessionUndoManager()`). `CanUndo`/`CanRedo` answer `isUndoPossible()`/`isRedoPossible()`; `Undo`/`Redo`
refuse a locked stack and otherwise return whether the action happened. There is no host-side undo store.
`src/protocol_adapter.cxx` classifies `CanUndo`/`CanRedo` as read-only and keeps `Undo`/`Redo` on
`document.edit`. Contract recorded as ADR-003 **MLR-20**; coverage rows `M2081/M2089/M2090/M2106` move
`TODO` → `DONE`.

**Measured.** Fixture `tests/plugins/undo-redo` + gate `tests/test_undo_redo.py` prove the document effect in
Calc: seed C2, one `SetValue`, `CanUndo=true`, `Undo=true` (C2 back to its seed), `CanRedo=true` immediately
after, `Redo=true` (C2 = `before`), `CanRedo=false` once the redo stack drains. The test also refuses the
tempting wrong sequence: a new edit between `Undo` and `Redo` legitimately clears the redo stack, so the
fixture makes no such edit (an earlier cut did, and the gate correctly failed).

| Gate | 25.2.3.2 | 25.8.7.3 |
|---|---|---|
| `test_undo_redo.py` | PASS `tPZS` | PASS `jPbb`, `9z0o` |
| Negative control (promoted `73e56d7c…`) | — | FAIL `s1yd` (`canUndo=false`, `undo=false`, `canRedoBefore=false`, `redo=false`; host log `method not supported: CanUndo/Undo/CanRedo`) |
| `test_get_selected_text.py` | — | PASS `HNiu` |
| `test_selected_content.py` | — | PASS `g6PQ` |
| `scripts/run_stage_tests.sh`, `node tests/test_runtime.js`, `node tests/test_api_shim.js`, `git diff --check` | PASS | PASS |

The negative control is what makes this gate non-vacuous: on the baseline all four replies are `false`, so a
callback that ignored the value would still "complete" while the document stayed edited.

Candidate OXT `af6f82a5…` (`/tmp/ph-candidate-slice9-undo.oxt`) is **not promoted**;
`dist/pluginhost-linux_x86_64.oxt` remains the promoted `73e56d7c…` (restored from the guard copy after the
pack step and re-hashed).

## Shim growth slice 10: top-frame-only bridge injection (2026-12-04)

**Gap (review item 2.14).** `src/webhost_linux.cxx` injected both the `bridgeScript()` shim and
`runtime.js` with `WEBKIT_USER_CONTENT_INJECT_ALL_FRAMES`. Any same-origin subframe of a plugin page
therefore received `window.chrome.webview.postMessage` and the whole `Asc.plugin` surface, so an
`<iframe>` could issue `callCommand`/`executeMethod` **as that plugin session** — a confused-deputy
hole. Four marketplace pages embed iframes (`telegram/index.html:44`, `naqsha/index.html:19`,
`ai/hyperlink.html:48`, `videoembedder/deprecated/html/index.html:80`); none of their subframe
documents uses `Asc`, so no plugin needs the shim below the top frame.

**Why not a frame check in C++.** WebKitGTK 4.1 exposes no frame identity on
`script-message-received` — `WebKitJavascriptResult` has only `ref/unref/get_global_context/get_value`
(`/usr/include/webkitgtk-4.1/webkit/WebKitJavascriptResult.h:44-57`), and
`webkit_web_view_get_main_frame` does not exist in 4.1 (only the deprecated WebProcess-side
`webkit_web_page_get_main_frame`). Dropping non-main-frame messages is not implementable from the UI
process, so the boundary must be enforced at injection time.

**Fix.** Both injection sites now use `WEBKIT_USER_CONTENT_INJECT_TOP_FRAME`, and `send()`
(`extension/content/runtime.js`) additionally drops every message when `window.top !== window`
(defense in depth; the modal child view already used `TOP_FRAME`). No behaviour change for the top
frame, so all existing fixtures are unaffected — none contains an `iframe`.

**Measured.**

| Gate | Result |
|---|---|
| `node tests/test_runtime.js` (new non-top-frame stub: zero `ready`, zero `callCommand`/`executeMethod` sends) | PASS |
| Negative control: remove the `send()` guard | FAIL `subframe must not send ready` |
| `tests/check_linux_runtime_hardening.py` (static: no `ALL_FRAMES` in `webhost_linux.cxx`; three `TOP_FRAME` sites) | PASS |
| Negative control: revert `bridgeScript()` to `ALL_FRAMES` | FAIL `the plugin shim must never be injected into subframes` |
| `scripts/run_stage_tests.sh` | PASS |
| `node tests/test_api_shim.js`, `git diff --check` | PASS |
| `test_undo_redo.py` on 25.8.7.3 | PASS `d75I` |
| `test_paste_text.py` on 25.2.3.2 | PASS `NK82` |
| `test_selected_content.py` on 25.8.7.3 | PASS `h2BQ` |

Candidate OXT `49bd9285…` (`/tmp/ph-candidate-slice10-topframe.oxt`) is **not promoted**;
`dist/pluginhost-linux_x86_64.oxt` remains the promoted `73e56d7c…` (restored from the guard copy
after the pack step and re-hashed). Residual: an upstream plugin that deliberately shares `Asc` with a
same-origin subframe would now break; the documented dialog path already uses a separate top-frame
view, and the corpus shows no such plugin.

## Shim growth slice 11: `executeMethod("PasteHtml")` and `executeMethod("GetDocumentLang")` (2026-12-04)

**The gap.** Two names every measured plugin corpus uses had no branch in
`src/document_bridge.cxx` and reached `throw "method not supported: " + name`:

* `GetDocumentLang` — Speech Recognition (`speechrecognition/scripts/code.js:161`) and the AI
  summarization default (`ai/scripts/summarization.js:114`) compare the reply against literal
  option values (`en-US`, `fr-FR`). Every call returned `undefined`.
* `PasteHtml` — `html/scripts/code.js:77`, `highlightcode/scripts/highlight.js:643`,
  `ocr/scripts/ocr.js:404`, `mariner`/`marinamoji` handoff (`composerHandoff.js:105`), Zotero
  (`paste-html.js:52`) and the AI library (`library.js:439/478/510`) paste generated HTML. The
  call threw.

**Fix 1 — `GetDocumentLang`.** `documentLanguage()` reads the document's default style
`CharLocale` (`CellStyles/Default` for Calc, then `Default` / `Default Paragraph Style` /
`Standard` for Writer) and formats it as an exact BCP-47 reply (`Language-Country`, or the bare
language when no country is set, `en-US` when nothing is set). It is declared read-only in
`isReadOnlyMethod()`, so a read-only grant sufficed.

**Fix 2 — `PasteHtml` (Writer).** `insertHtmlAtCaret()` clones a model-level `XTextCursor` at the
caret and calls `XDocumentInsertable::insertDocumentFromURL("private:stream",
{InputStream: <SequenceInputStream>, FilterName: "HTML (StarWriter)"})`. Writer's
`SwUnoCursorHelper::InsertFile` reads `MediaDescriptor::InputStream` and skips the URL fetch
entirely, so the URL is a label only; the whole insert runs inside one `UnoActionContext`. There
is **no clipboard** path: item-14's nested `g_main_loop_run` from `gtk_clipboard_wait_*` is not
reachable. Calc refuses explicitly with `PasteHtml is Writer-only`.

**Measured.**

| Gate | Result |
|---|---|
| `test_get_document_lang.py` 25.8.7.3 (`qSG4`) | PASS `{"A10": "lang=fr-FR"}` |
| `test_get_document_lang.py` 25.2.3.2 (`TLZu`) | PASS `lang=fr-FR` |
| Defect found by the first gate run (`p8qN`) | fixture used `callCommand` without `document.edit`; host correctly logged `protocol|denied|callCommand|needs document.edit`; fixture grant fixed |
| `test_paste_html.py` 25.8.7.3 (`NTAC`) | PASS body `seed Hello world`, bold run `Hello` `CharWeight=150.0`, `undoTitles=1`, after Undo `seed ` |
| `test_paste_html.py` 25.2.3.2 (`nvIU`) | PASS same assertions (`GxLk` was an infra hang with no `host.log`; clean rerun passed) |
| Negative control: promoted `73e56d7c…` on `test_paste_html.py` (`Po3w`) | FAIL `status=1` |
| `test_close_window.py` 25.8.7.3 (`Yj3o`) / 25.2.3.2 (`JhLw`) | PASS `closewindow=true` + `protocol|close` |
| `test_undo_redo.py` (`gETo`), `test_paste_text.py` (`sBuQ`/`uhml`), `test_get_selected_text.py` (`tjND`), `test_selected_content.py` (`g7QC`) | PASS |
| `node tests/test_runtime.js`, `node tests/test_api_shim.js`, `check_linux_runtime_hardening.py`, `scripts/run_stage_tests.sh`, `git diff --check` | PASS |

Contract recorded as ADR-003 **MLR-22**; coverage `M2079` (`GetDocumentLang`) → `DONE` and a new
`M2115` (`PasteHtml`) → `MAPPED-LIMITED` (MLR-22, `tests/test_paste_html.py`).

### Limits and the one thing not claimed

* Calc `PasteHtml` is refused, not emulated. No marketplace plugin in the measured corpus calls
  `PasteHtml` on a Calc document; if a future one does it will get an explicit failure.
* Only inline text and run formatting are asserted. HTML referencing images, CSS or external
  resources keeps LibreOffice's own HTML import behaviour and is not covered by this gate.
* `GetDocumentLang` reports the document's **default style** `CharLocale`, not the locale of the
  character at the caret. A document mixing languages answers its default, which is what the
  upstream option lists compare against.

Candidate OXT `79651ec2…` (`/tmp/ph-candidate-slice11-lang-pastehtml.oxt`) is **not promoted**;
`dist/pluginhost-linux_x86_64.oxt` remains the promoted `73e56d7c…` (restored from the guard after
each pack and re-hashed).

## Shim growth slice 12: `attachEditorEvent("onTargetPositionChanged")` (2026-12-04)

**The gap.** `runtime.js` already posted `{type:"attachEditorEvent", name}` when a plugin subscribed, and
`Asc.plugin.attachEditorEvent` existed, but `ProtocolAdapter::onPageMessage` had no `attachEditorEvent`
branch, so the message fell through to `protocol|unknown` and no UNO listener was ever wired. Plugins that
watch the editor selection therefore never fired: Quick Translator (`quicktranslator/plugin.js:818`) and
Originality (`originality/scripts/editor/selection-watcher.js:63-64`) both call this and then re-read the
selection inside the handler. Text Highlighter uses `onSelectionChanged`.

**Fix.** `src/selection_listener.cxx` holds one `SelectionListener` per session
(`cppu::WeakImplHelper1<css::view::XSelectionChangeListener>`), attached to the current controller's
`css::view::XSelectionSupplier` on the first `attachEditorEvent` for a selection-event name. `selectionChanged`
posts to the main thread and calls `ProtocolAdapter::sendEvent(key, "onTargetPositionChanged", "{}")`. The
branch in `src/protocol_adapter.cxx` logs `protocol|attachEditorEvent` and refuses any other name as
`attachEditorEvent-unsupported` rather than silently accepting it. `runtime.js` needed no change beyond
`attachEditorEvent` itself, which was already present.

**The timing gotcha (this is the real finding).** LibreOffice does *not* raise the selection change inline
with `controller.select()`. Calc coalesces selection broadcasts on a ~4 s timer that runs on the **main
thread**. A gate that polls the destination cell tightly over URP (every 0.25 s) starves that main loop and
holds the flush until the poll deadline expires — the first run (`OcKD`) attached the listener and logged
nothing for 45 s, then flushed both events only when the test gave up. The fix in the gate is to move the
selection, sleep untouched, and read the cell sparsely (every 2 s). Measured directly with a PyUNO probe:
a `select()` at t=0 produced its callbacks at t=4.0 s, exactly the coalescing interval.

**Measured.**

| Gate | Result |
|---|---|
| `test_target_position.py` 25.8.7.3 (`2jHX`, final candidate `99ecac93…`) | PASS `{"events": 5}` |
| `test_target_position.py` 25.2.3.2 (`Y9IX`, final candidate `99ecac93…`) | PASS `{"events": 5}` |
| `test_target_position.py` 25.8.7.3 (`EkOP`, pre-double-dispatch-fix `8e9ec140…`) | PASS `{"events": 10}` — *5 real events delivered twice* |
| Regression `test_undo_redo.py` 25.8.7.3 (`JxJc`) | PASS |
| Negative control: promoted `73e56d7c…` on `test_target_position.py` (`ea83`) | FAIL `attachEditorEvent not received` (no `protocol|attachEditorEvent` line at all) |
| Boundary log probe (`OcKD`, `CKf0`) | listener attaches, `selection|event` fires in bursts after the timer |

Contract recorded as ADR-003 **MLR-23**; coverage `M2116` (`attachEditorEvent`/`onTargetPositionChanged`) →
`MAPPED-LIMITED` naming `tests/test_target_position.py`.

### Limits and the one thing not claimed

* The payload is `{}`. The two measured callers ignore the payload and re-read the selection, so this is honest
  for them; a plugin that expects a target-position object in the event data is **not** covered.
* `onSelectionChanged` is accepted by the same listener but is not separately gated end-to-end here; the same
  code path delivers it, but only `onTargetPositionChanged` is asserted by `test_target_position.py`.
* The listener is attached to the controller that exists at first `attachEditorEvent`; a document swap that
  replaces the controller without a fresh `attachEditorEvent` is not re-wired by this slice.
* Delivery is **not** synchronous with `controller.select()`. The ~4 s coalescing timer is a LibreOffice
  behaviour the host does not change; a plugin relying on same-tick delivery would need a different contract.

Candidate OXT `99ecac9392187dbdc4220cf409e95df331accb9a8db141ac4dd6171b7312c2ce`
(`/tmp/ph-candidate-slice12-final.oxt`) is **not promoted**;
`dist/pluginhost-linux_x86_64.oxt` remains the promoted `73e56d7c…` (restored from the guard after each pack
and re-hashed).

## Slice 12 review pass: two defects found and fixed before promotion (2026-12-04)

An independent review of the slice-12 working tree caught two real defects that the first live PASS had
hidden. Both are fixed and re-measured; the slice-12 candidate in this section is the fixed one
(`99ecac93…`), not the one that produced the earlier `events: 10` line.

**Defect 1 — the page fired every editor event twice.** `Asc.plugin.attachEditorEvent` registered the
handler in `listeners[name]` **and** set `Asc.plugin["event_"+name]`, while `fireEvent` builds its list
from `listeners[name]` and then appends the direct `event_<name>` handler. Every delivery ran the handler
twice. The original gate read `events: 10`, which looked like "10 selection changes"; it was **5** real
LibreOffice selection events, each counted twice. Fix (`extension/content/runtime.js`):
`attachEditorEvent` now registers only through `listeners`, and `detachEvent` also clears the matching
`event_<name>` property so a detached handler cannot still fire. Proven by a new assertion in
`tests/test_runtime.js` (fails first with `2 !== 1`, passes after) and by the live count dropping to a
truthful `5` on both prebuilts (`2jHX`, `Y9IX`).

**Defect 2 — the listener kept closed documents alive and went silent after reopen.** The session key is
`pluginId|document`, and `HostService` intentionally keeps sessions for the life of the process, so the
static `SelectionListener` registry held a **strong** `Reference<XSelectionSupplier>` to a closed
document's controller (leak) and, because the key stayed present, a reopen with the same saved file made
`installSelectionListener` a silent no-op (no events). Fix (`src/selection_listener.cxx`): the supplier is
now a `WeakReference`; the registry entry is bound to a `WeakReference<XModel>`; `installSelectionListener`
prunes entries whose model is gone and re-attaches when the model changed. `disposing()` still removes the
UNO listener from the supplier.

**Simplification found but deliberately not applied:** the reviewer also flagged `toolbarTabs` vs
`renderToolbar` double-validation and a third `plugin.onEvent` dispatch entry point. The `onEvent` branch is
**not** dead — `tests/test_runtime.js:545` exercises it for an SDK-rebound plugin — so removing it would
regress real behaviour; left in place.

**Also found, not fixed (documentation debt, next slice):** `scripts/check_card.py` is orphaned (no
`cards/` directory, invoked by no workflow); several "Still open" notes in `PLAN_NEXT.md` (realm-cost,
cross-document preferences) are stale because later items already closed them.

## Shim growth slice 13: Writer text runs and character properties (2026-12-04)

**Gap measured before code:** `extension/js/api_shim.js` had no run/text-property object at all. `ApiParagraph`
was `{_index}` plus a detached plain string, `ApiDocument.InsertContent([p])` flattened it to one string, and no
native command applied `CharWeight`/`CharPosture`/`CharHeight` (`grep` over `src/` and `extension/`: 0 hits). Any
Writer plugin that built formatted text with `Api.CreateRun()` degraded to plain text.

**Model (matches the locally vendored sdkjs):** `ApiRun` extends `ApiTextPr` with **one** `_text` and **one**
`_props`, as sdkjs `ParaRun` carries a single `Pr`. `AddText` appends to that run and refuses after insertion;
`GetTextPr()` returns the run itself; `GetClassType()` is `"run"`. `ApiParagraph` now holds an ordered part list
(`{text}` | `{run}`), so `AddText`/`AddElement` keep call order and `GetText()` concatenates. `SetBold`, `SetItalic`,
`SetFontSize` (finite, `0 < n <= 96`), `SetFontFamily`, `SetColor(r,g,b)` (integer `0..255`) validate and return
`this`. A paragraph with runs sends one `writer.insertRuns` call; a plain paragraph keeps the original
`writer.insertText` path unchanged.

**Native contract (`src/api_bridge.cxx`, `insertRunsAtCaret`):** resolves the caret from the controller's
`XTextViewCursorSupplier`, clones a **model** cursor (so the visible selection is not hijacked), inserts every
segment's text in order, then steps back over the total inserted length and formats each run's exact character
range (`CharWeight` 150/100, `CharPosture` `FontSlant_ITALIC/NONE`, `CharHeight`, `CharFontName`, `CharColor` as
`0xRRGGBB`). Unknown property keys throw instead of silently dropping. A Calc session is refused explicitly
(`text runs are Writer-only`). One `CommandEngine::run` Undo context covers the whole call.

**Defect found by the live gate, not by the unit test (first run `/tmp/ph-engine/runs/25.8.7.3.cdzM`).** The
original implementation applied properties immediately after inserting each segment. Measured result:
`body=seed RANTAIL` but portions were `seed RAN` `100/NONE/12` and `TAIL` `150/ITALIC/20` — the formatting landed
on the *following* text. Writer applies character properties set on an at-caret (empty) range to the text typed
**after** it. A direct UNO probe (`/tmp/probe_two_pass.py`) confirmed the fix: insert all text, then format by
character offset yields `seed ` / `RAN 150/ITALIC/20` / `TAIL 100/NONE/12`. The native function was rewritten to
two passes; the leak is now a gate assertion (`TAIL` must not inherit weight/posture), not just a comment.

**Gate** `tests/test_text_runs.py` + `tests/plugins/text-runs` (hooks-off; no `LogTest` reply is used, the fixture
was corrected after the first run revealed `method not supported: LogTest` in a release build). It seeds `seed `,
clears Undo, shows `PluginHostDeck`, waits for the handshake, then asserts through UNO:

- body exactly `seed RANTAIL`;
- portion `RAN`: `CharWeight >= 150`, `CharPosture` name starts with `ITALIC`, `CharHeight == 20`;
- portion `TAIL`: weight `< 150`, posture `NONE` (no leak), default height;
- exactly one Undo title, and one `Undo` restores `seed `.

| Run | Release / artifact | Result |
|---|---|---|
| `/tmp/ph-engine/runs/25.8.7.3.ixfH` | 25.8.7.3, candidate `a49e388c…` | **PASS** — body `seed RANTAIL`, `RAN 150/ITALIC/20`, `TAIL 100/NONE/12`, 1 undo title |
| `/tmp/ph-engine/runs/25.2.3.2.6xU8` | 25.2.3.2, candidate `a49e388c…` | **PASS** — identical report |
| `/tmp/ph-engine/runs/25.8.7.3.aXLp` | 25.8.7.3, promoted `73e56d7c…` | **FAIL (negative control)** — `command|error|text-runs|TypeError: not a function` (no `Api.CreateRun`) |

Artifact: `/tmp/ph-candidate-slice13.oxt`, sha256 `a49e388c71b49dd90c8b757fa8fc269c11b4328fcd934492be56679ed4867760`.
It is **not promoted**; `dist/pluginhost-linux_x86_64.oxt` remains `73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f`.

**Coverage truth, deliberately not over-claimed:** object construction/introspection
(`M0024 CreateRun`, `M0108 CreateTextPr`, `M0046 GetTextPr`) are `DONE` (shim gate). The property setters are
`MAPPED-LIMITED` under **MLR-24** because they exist only for Writer runs, while their inventory rows also list
`cell`/`slide`/`pdf` editors. `M0055 GetText` stays `TODO`: coverage is keyed by member *name*, so flipping it
would claim the Calc `ApiRange.GetText` from a Writer-only implementation. *(Slice 14 closed the next gap: `M0101
SetTextPr` is now `MAPPED-LIMITED` under MLR-25 — `ApiRange.SetTextPr` formats the live Writer selection in place.)*
`python3 tests/check_coverage.py` at slice 13 was `PASS; states: DONE=19 MAPPED-LIMITED=11 TODO=2086`.

## Shim growth slice 14: Writer `GetRangeBySelect` and in-place `SetTextPr` (2026-12-04)

**Gap measured before code:** slice 13 built `ApiTextPr`/`ApiRun`, but nothing could format **existing** selected
text. `docs/API_USAGE.csv` shows `GetRangeBySelect` used by **6** plugins (`ai`, `antidote`, `mendeley`,
`textcleaner`, `texthighlighter`, `zotero`) and `GetTextPr` by 20 directories. The canonical shape is
`r = Api.GetDocument().GetRangeBySelect(); if (r.GetText() !== "") r.SetTextPr(Api.CreateTextPr()…)`. The shim had
no Writer range object, and `ApiRange.SetTextPr` did not exist, so every such formatting plugin threw.

**Model:** new `ApiTextRange` — `GetClassType() == "range"`, `GetText()` → `writer.selectionText` (the live
selection string), `SetTextPr(textPr)` → `writer.setTextPr`, which requires an `ApiTextPr` instance (a bare object is
refused with zero native calls) and returns `this`. `ApiDocument.GetRangeBySelect()` probes `calc.activeSheetName`:
on Calc it returns the existing `ApiWorksheet.GetSelection()` (an `ApiRange`), on Writer the new `ApiTextRange`.
`ApiRange.SetTextPr` throws `"SetTextPr is not supported on Calc ranges"` — Calc cell formatting needs that range's
own cell writer, not this at-selection character path, so this row stays Writer-only.

**Native contract (`src/api_bridge.cxx`):** `writerSelection(key)` clones the **view** cursor **without**
`collapseToEnd()`, so the selected span is preserved (the slice-13 caret helper collapses and would format an empty
range); it refuses Calc explicitly (`the Writer selection is not available in Calc`). `writer.selectionText` returns
the quoted selection string; `writer.setTextPr` applies the same mapped subset as slice 13 (`bold`/`italic`/
`fontSize`/`fontFamily`/`color`, via the shared `applyTextProperties`) to that live span inside one
`CommandEngine::run` Undo context.

**Gate** `tests/test_text_pr_range.py` + `tests/plugins/text-pr-range` (hooks-off; the fixture reports through
document cells and the Writer selection, so no `LogTest` is needed). It seeds `seed ALPHA beta`, selects `ALPHA`
through UNO, shows `PluginHostDeck`, waits for the handshake, and asserts through UNO:

- body text is exactly `seed ALPHA beta` — **unchanged**, so the format is in-place, not a replacement;
- portion `ALPHA`: exactly `CharWeight 150`, `CharHeight 20`, `CharPosture NONE` (a `>= 150` check
  would also accept a bold-italic-24pt superset, so the oracle asserts the exact values);
- `seed ` and ` beta`: exactly `100 / 12` (no leak to neighbours);
- exactly one Undo title, and after one Undo **no portion keeps** the applied properties. The gate
  skips `undo()` when the Undo stack is empty, so a no-op run fails on assertions ("no edit was
  applied") instead of crashing with `EmptyUndoStackException`.

| Run | Release / artifact | Result |
|---|---|---|
| `/tmp/ph-engine/runs/25.8.7.3.dKLW` | 25.8.7.3, candidate `f2af8c04…` | **PASS** — body `seed ALPHA beta`, `ALPHA 150/20`, neighbours `100/12`, 1 undo title |
| `/tmp/ph-engine/runs/25.2.3.2.VZlJ` | 25.2.3.2, candidate `f2af8c04…` | **PASS** — identical report |
| `/tmp/ph-engine/runs/25.2.3.2.0jiT` | 25.2.3.2, candidate `f2af8c04…` (repeat) | **PASS** — confirms both releases |
| `/tmp/ph-engine/runs/25.8.7.3.lHW1` | 25.8.7.3, candidate `321f5ec0…` (after a dead duplicate `ApiTextRange` was removed) | **PASS** — identical report |
| `/tmp/ph-engine/runs/25.8.7.3.eU8Q` | 25.8.7.3, candidate `321f5ec0…`, strengthened gate | **PASS** — exact `150/NONE/20`, neighbours `100/12`, 1 undo title |
| `/tmp/ph-engine/runs/25.8.7.3.cBrm` | 25.8.7.3, candidate | **FAIL (test bug, not product)** — gate demanded an `ALPHA` portion after Undo; Writer merges the reverted run into neighbours, so the assertion was rewritten to "no portion kept the properties" |
| `/tmp/ph-engine/runs/25.8.7.3.0nql` | 25.8.7.3, promoted `73e56d7c…`, strengthened gate | **FAIL (clean negative control)** — assertion text `no edit was applied (SetTextPr did not reach the document)` + `expected exactly one Undo action, got ()`, and `host.log` has `TypeError: not a function`; no crash |
| `/tmp/ph-engine/runs/25.8.7.3.jXSX` | 25.8.7.3, promoted `73e56d7c…`, first-cut gate | **FAIL (negative control, unclean)** — real failure but the first-cut gate called `undo()` on an empty stack (`EmptyUndoStackException`); superseded by `0nql` |

Artifact: `/tmp/ph-candidate-slice14.oxt`, sha256 `f2af8c04e13d0bd28abfe9449764223105ec4a4430d35c803ccd0f3a27c2f78c`.
It is **not promoted**; `dist/pluginhost-linux_x86_64.oxt` remains
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f`.

**Regressions on the candidate (25.8.7.3):** `text_runs` (`25.8.7.3.BJyQ`), `paste_html` (`25.8.7.3.VNzW`),
`undo_redo` (`25.8.7.3.ktW7`), `selected_content` (`25.8.7.3.zhlh`), `version_probe` (`25.8.7.3.rVvo`) all
**PASS**; `scripts/run_stage_tests.sh` `RESULT: PASS`; `node tests/test_api_shim.js` PASS.

**Coverage truth:** `M0821 GetRangeBySelect` → `DONE` (Writer shim gate); `M0101 SetTextPr` → `MAPPED-LIMITED`
under **MLR-25** (mapped character subset `bold`/`italic`/`fontSize`/`fontFamily`/`color`, Writer-selection only,
in-place, one Undo). No `ApiTextRange`-specific inventory rows exist (the inventory tracks `ApiTextRange` members
like `SetHighlight`/`GetStartPos`, none of which this slice implements), so no further rows are flipped.
`python3 tests/check_coverage.py` → `PASS; states: DONE=20 MAPPED-LIMITED=12 TODO=2084`.

**API_USAGE regeneration (same turn, defect B):** `scripts/inventory.py` `--examples` is now optional; without it the
existing `docs/API_INVENTORY.csv` is kept and reused. Regenerated `docs/API_USAGE.csv` from the local 66-plugin
corpus: 541 members over 56 distinct plugins, 140 absent from the inventory, 173 `in_api_examples=no`;
`API_INVENTORY.csv` was byte-identical after the run (`cmp` OK).

## Slice 15: InsertContent signature, dead bridge removal, and class-keyed coverage (2026-12-04)

Three changes, one theme: **stop claiming more than the host does.** The shim rejected the 2nd argument of a real
plugin API, the repository carried ~1000 lines of bridge code no build compiled and no runtime loaded, and the
coverage table could not express "Writer only".

### 1. `ApiDocument.InsertContent(content, isInline)` — real defect, real plugins affected

**Defect.** Upstream's signature is `InsertContent(content, isInline, pr)` (`/tmp/sdkjs_full/word/apiBuilder.js:8088`,
JSDoc `:8074-8087`). The shim took exactly one argument, so `doc.InsertContent([paragraph], true)` threw `TypeError`
before touching the document. Two unmodified plugins in the 66-plugin corpus call it that way:
`ai/scripts/engine/library.js:531` and `marinamoji/scripts/composerHandoff.js:180,269` (five call sites total;
all pass a literal `true`).

**What `isInline` actually does upstream.** It only forces the collected content to be inserted inline
(`ForceInlineInsert`, `SelectedContent.js:145-147`). Every corpus caller passes a **non-empty** paragraph, and for
a non-empty paragraph the inline path is already the default (`private_IsInlineInsert`,
`SelectedContent.js:892-895`). The flag is therefore a **no-op for every observed caller** — so accepting and
ignoring it is faithful, not a shortcut.

**Fix** (`extension/js/api_shim.js:260-276`): the optional 2nd argument is validated as a boolean, **accepted and
ignored**, and documented above the function. Arity 3 is **refused** (`insert options are not supported`) because
`pr.KeepTextOnly` / `pr.OverwriteTableCells` cannot be silently dropped; a non-boolean 2nd argument is refused.
The `ApiDocument.InsertContent` header comment now reads `InsertContent([one detached paragraph], isInline?)`.

**Gate** `tests/test_inline_insert.py` + `tests/plugins/inline-insert` (guid
`asc.{7C1A2E4B-0000-4000-8000-000000000017}`; hooks-off, no `LogTest` reply used). It seeds `seed `, drives the exact
upstream shape `doc.InsertContent([paragraph], true)` with a bold run, and asserts through UNO:

- body is exactly `seed INLINE`;
- the `INLINE` portion is `CharWeight >= 150` (bold survived the insert);
- exactly one Undo action exists, and one Undo restores `seed ` exactly.

| Run | Release / artifact | Result |
|---|---|---|
| `/tmp/ph-engine/runs/25.8.7.3.3H1g` | 25.8.7.3, candidate `8a7729cc…` | **PASS** — body `seed INLINE`, run `150/NONE/12`, 1 undo title |
| `/tmp/ph-engine/runs/25.2.3.2.RAfk` | 25.2.3.2, candidate `8a7729cc…` | **PASS** — identical report |
| `/tmp/ph-engine/runs/25.2.3.2.abaD` | 25.2.3.2, candidate `8a7729cc…` | **INCONCLUSIVE** — exit 124, no `host.log` (host under memory pressure); superseded by `RAfk` |
| `/tmp/ph-engine/runs/25.8.7.3.jYNH` | 25.8.7.3, promoted `73e56d7c…` | **FAIL (clean negative control)** — `command\|error\|inline-insert\|TypeError: not a function`; body stayed `seed `, no undo action, no crash |

Artifact `/tmp/ph-candidate-slice15.oxt`, sha256 `8a7729cc3aa546360c6ff84f0b5820c72f0b05d2cee1ed1c0a64d18c5dde5272`.
It is **not promoted**; `dist/pluginhost-linux_x86_64.oxt` remains
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f`.

**Scope limit, stated plainly:** the gate proves the *host* handles the upstream call shape. It does **not** prove
the `ai` or `marinamoji` plugin as a whole works — both need drawing/image fetching the host does not model. No
plugin-level pass is claimed.

### 2. Dead generic bridge deleted

`src/bridge_native.cxx` and `src/bridge_convert.cxx` were never in the compiled source list; `extension/js/bridge.js`,
`bridge_boot.js` and `bridge_allowlist.json` were packed into the OXT but never loaded (`src/command_engine.cxx`
evaluates only `js/api_shim.js`). No compiled code and no test called their entry points. The result was a
"security model" — an allowlist plus a denylist — guarding a path nothing invokes, while `scripts/check_card.py`
still protected those files as if they were truth.

Deleted: `src/bridge_native.cxx`, `src/bridge_convert.cxx`, `src/bridge_native.hxx`, `extension/js/bridge.js`,
`extension/js/bridge_boot.js`, `extension/js/bridge_allowlist.json`, `tests/test_bridge.js`,
`tests/test_bridge_boot.js`, `tests/test_allowlist.js`. The one live dependency of the deleted header —
`utf8ToOUString` — moved to a new `src/utf8.hxx`; four includes updated (`src/api_bridge.cxx:23`,
`src/context_menu.cxx:3`, `src/document_bridge.cxx:3`, `src/test_runner.cxx:3`). `scripts/check_card.py` no longer
protects/watches the bridge paths and its stale denylist comment now names `src/command_engine.cxx` as the real
barrier. `tests/run_member.py`, `README.md`, `docs/LINUX_BUILD.md`, `docs/FULL_API_STATUS.md` (F3 row →
"Removed 2026-12-04 (dead surface)"), `docs/UNO_MAPPING.md` and `templates/README.md` were corrected.

Native rebuild: `PH_BUILD_DIR=/tmp/ph-build-relocated PH_TEST_HOOKS=OFF bash scripts/build.sh` →
`/tmp/ph-build-relocated/bin/pluginhost.so` (2 105 008 bytes, `component_getFactory` exported).
`PH_BUILD_DIR=/tmp/ph-build-relocated bash scripts/run_stage_tests.sh` → `RESULT: PASS (no failures)`.

### 3. Class-keyed coverage

`docs/API_COVERAGE.csv` gains an optional 9th column `class`: `*` means "no claim" (every `TODO` row), a concrete
`Api*` class on every finished row, `n/a` for executeMethod/event paths. All 2116 ids and the 8 existing columns
are unchanged. `tests/check_coverage.py` now **rejects** a `DONE`/`MAPPED-LIMITED` row whose class is `*`, empty or
unknown, and `scripts/init_coverage.py` writes the column.

Proven **non-vacuously**: patching `M0101`'s class back to `*` makes the gate FAIL
(`MAPPED-LIMITED row must name a class, not '*'`); restoring the CSV returns it to PASS. The gate therefore reads
the new column, not just the file's shape.

`M0361 InsertContent` honesty fix: `editors` `plugin;word` → `word` (only Writer is mapped), `DONE` →
`MAPPED-LIMITED` under **MLR-26** (`docs/adr/ADR-003-mapped-limited-rules.md`, Writer-only, accepts and ignores
`isInline`, refuses `pr`/tables/drawings), test `test_api_shim.js` → the live `tests/test_inline_insert.py`.

### Combined candidate and regressions

Combined candidate `/tmp/ph-candidate-slice16.oxt`, sha256
`a4f7b27336b719db4320e97375df2ad5f39a39981e38ca1d59a14febd4fa0a40` (insert-content fix + bridge deletion +
class column). **Not promoted**; `dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` and
`/tmp/ph-promoted-guard.oxt` matches it.

Live regress on the combined candidate (25.8.7.3): `inline_insert` `/tmp/ph-engine/runs/25.8.7.3.Zft3` **PASS**,
`text_runs` `/tmp/ph-engine/runs/25.8.7.3.uSEq` **PASS**. The packed OXT now lists only `js/api_shim.js` under
`js/` — the three bridge JS files are gone from the package.

Coverage after this slice: `python3 tests/check_coverage.py` → `coverage: PASS; states: DONE=19
MAPPED-LIMITED=13 TODO=2084`.

## Slice 17: `ApiTextPr` character getters and `SetUnderline` (2026-12-04)

Formatting plugins read a run's properties back (`marinamoji` copies font per split part, `vn-document-format`
reads bold) and toggle underline (`texthighlighter`, `zotero`, `styletemplates`). The shim had **only setters**, so
`GetBold()` threw `TypeError` and `SetUnderline` did not exist — those plugins degraded or failed.

**Getter model (no native op).** `ApiTextPr`/`ApiRun` keep their character properties in the detached object's
`_props`; the getters report that object, not the document's live, inherited properties:
`GetBold/GetItalic/GetFontSize/GetFontFamily/GetUnderline` return the last value set and an upstream default
(`false` / `0` / `""`) when unset. `ApiRun` inherits them (`ApiRun.prototype = Object.create(ApiTextPr.prototype)`).
This is honest but **partial**: `Api.GetDocument().GetElement(n).GetTextPr()` is still not implemented, and a run read
after insertion reports its own last-set values rather than inherited ones (recorded as **MLR-27**).

**`SetUnderline` model (one native branch).** `ApiTextPr.prototype.SetUnderline(bool)` stores `underline`; the native
`applyTextProperties` maps it to Writer's `CharUnderline` = `FontUnderline.SINGLE` (1) / `NONE` (0). Verified against
`/usr/lib/libreoffice/sdk/idl/com/sun/star/awt/FontUnderline.idl:36,41`. There is no Calc cell character model, so a
Calc range still refuses.

**Gates.** `tests/test_api_shim.js` asserts every getter's default and set value, the `expected no arguments` arity
guard, `SetUnderline` type guard, `ApiRun` inheritance, and that `SetUnderline(true)` travels as
`["writer.insertRuns", [[{text:"U", props:{underline:true}}]]]`. `tests/test_text_underline.py` +
`tests/plugins/text-underline` (guid `asc.{7C1A2E4B-0000-4000-8000-000000000018}`, hooks-off) seeds `seed ALPHA beta`,
selects `ALPHA`, runs `GetRangeBySelect().SetTextPr(Api.CreateTextPr().SetUnderline(true))`, and asserts through UNO:
body unchanged, `ALPHA CharUnderline = 1` with `CharWeight = 100` (underline must not bold), neighbours `CharUnderline
= 0`, exactly one Undo, one Undo clears it.

| Run | Release / artifact | Result |
|---|---|---|
| `/tmp/ph-engine/runs/25.8.7.3.BHDT` | 25.8.7.3, candidate `af34826c…` | **PASS** — `ALPHA [1, 100]`, neighbours `[0,100]`, 1 undo title |
| `/tmp/ph-engine/runs/25.2.3.2.S2H5` | 25.2.3.2, candidate `af34826c…` | **PASS** — identical report |
| `/tmp/ph-engine/runs/25.8.7.3.JHmi` | 25.8.7.3, promoted `73e56d7c…` | **FAIL (clean negative control)** — `command\|error\|text-underline\|TypeError: not a function`; body unchanged, no undo action, no crash |

Regressions on the same candidate (25.8.7.3): `text_runs` `/tmp/ph-engine/runs/25.8.7.3.Air7` **PASS**,
`text_pr_range` `/tmp/ph-engine/runs/25.8.7.3.HHGI` **PASS**; `scripts/run_stage_tests.sh` `RESULT: PASS`;
`node tests/test_api_shim.js` PASS.

Artifact `/tmp/ph-candidate-slice17.oxt`, sha256
`af34826ca20b0b22516e581ce2908967a2663ff5686cd3b56ded24c566c89069`. **Not promoted**;
`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (`/tmp/ph-promoted-guard.oxt` matches).

**Coverage truth:** `M0128 SetUnderline` → `MAPPED-LIMITED`/MLR-27 (Writer only, live) with the live gate;
`M0351 GetBold`, `M0431 GetItalic`, `M0446 GetUnderline`, `M0483 GetFontFamily`, `M0484 GetFontSize` → `MAPPED-LIMITED`/
MLR-27 (detached-object getter, shim gate) — all narrowed to `editors=word` because none has a Calc/PDF/Slide path.
`python3 tests/check_coverage.py` → `PASS; states: DONE=19 MAPPED-LIMITED=19 TODO=2078`.

## Slice 16: `ApiParagraph.AddElement(element, nPos)` — index-position insert on a live paragraph (2026-12-04)

Upstream is `AddElement(oElement, nPos)` (`word/apiBuilder.js:11484`): `nPos` undefined appends before the paragraph
end, a numeric `nPos` splices **before** the child at that index (`Add_ToContent`, `:11494-11501`), and the valid
range is `0..GetElementsCount()` (`Content.length - 1`, `:11312`). The 66-plugin corpus has ~1596 one-arg calls
(`cvbuilder` 1571, plus `marinamoji`, `onlydraw`, `easybib`, `textcleaner`, `zhipu`, `ai`, `onlymath`) and **8 two-arg**
call sites (`ai/scripts/generate.js:60`, `marinamoji/scripts/kaeriten.js:626/707/953`,
`zotero/src/app/services/citation-doc-service.js:544`, `mendeley/.../citation-doc-service.js:760`, `onlymath`
minified). Every two-arg site passes a **non-append** index, so clamping to append would silently corrupt those
plugins. Before this slice the shim accepted one argument only, was **detached-only** (it threw
`can only add a run to a detached paragraph` on an indexed paragraph) and returned `this` instead of a boolean.

**Contract corrections against upstream (this is what the slice actually changed).**
- `AddElement` returns a **boolean** (`true`/`false`), not `this` (upstream `:11505`).
- Upstream **never throws** here: an unsupported element type, a run already in the document and an out-of-range or
  negative `nPos` all return `false` with no edit (`:11487`, `IsUseInDocument`, `private_IsSupportedParaElement`
  `:36501-36511`). The old shim threw `TypeError`/`Error`; it now returns `false` for exactly those three cases.
- Accepted element types upstream are `ApiRun | ApiInlineLvlSdt | ApiHyperlink | ApiFormBase | ApiMath`. Only
  `ApiRun` is modelled, so the other four return `false` (recorded under **MLR-28**).

**Shim.** `extension/js/api_shim.js` — `AddElement(element, nPos)` accepts arity 1–2. A **detached** paragraph splices
the run into its part list (`parts.splice(nPos, 0, …)`; `nPos === length` appends) and refuses an index above the
part count with `false`. A **live** paragraph (`this._index !== undefined`) sends the new op
`writer.insertRunAt(paragraphIndex, nPos | null, [{text, props}])`; `null` means "append at the paragraph end".

**Native.** `src/api_bridge.cxx` — new op `writer.insertRunAt`, Writer-only (a Calc session is refused with
`text runs are Writer-only`). The two-pass insert-then-format logic of `insertRunsAtCaret` was **factored out** into
`insertSegmentsAt(body, cursor, segments)` so both the caret path and the index path use one implementation (no
duplicated format logic, no second Undo context). The index path enumerates the paragraph's children
(`XEnumerationAccess`), takes the child at `nPos` as the anchor, `collapseToStart()`s a model cursor on it and
reuses the same two-pass insert; `nPos == childCount` anchors at the paragraph end instead. An out-of-range index
returns `false` (no edit) instead of throwing, so the shim can pass upstream's boolean contract through.

**Measured native behaviour (live UNO probe, not guessed).** Writer **merges adjacent same-format text into one
portion**, so a "child" here is a *portion*, not a logical content object. Probe results: seeding plain `AB` + plain
`CD` yields **one** portion `ABCD`; seeding plain `AB` + underlined `CD` yields two portions `["AB","CD"]`;
`createTextCursorByRange(child)` selects the whole portion, and `collapseToStart()` then inserting `XY` gives
`ABXYCD`. This is recorded as an explicit limit of MLR-28 (indexes count portions).

**Gates.** `tests/test_api_shim.js` asserts the boolean return, the `false` answers (unsupported type, already-added
run, negative / fractional / out-of-range index) with the paragraph left unchanged, the detached splice order
(`"XYAB"` after `AddElement(run, 0)`), and that a live paragraph emits exactly
`["writer.insertRunAt", [0, 1, [{text:"XY", props:{bold:true}}]]]` (and `[0, null, …]` for an append).
`tests/test_paragraph_index_insert.py` + `tests/plugins/paragraph-index-insert` (guid
`asc.{7C1A2E4B-0000-4000-8000-000000000019}`, hooks-off) seeds one paragraph of two differently-formatted portions
(`AB` plain, `CD` underlined), inserts a bold `XY` at child index 1 through the **real plugin shape**
`paragraph.AddElement(run, 1)`, and asserts through UNO.

| Run | Release / artifact | Result |
|---|---|---|
| `/tmp/ph-engine/runs/25.8.7.3.msOO` | 25.8.7.3, candidate `fd4e0b95…` | **PASS** — body `ABXYCD`, portions `AB=100 / XY=150 / CD=100`, 1 undo title, one Undo → `ABCD` |
| `/tmp/ph-engine/runs/25.2.3.2.DYcE` | 25.2.3.2, candidate `fd4e0b95…` | **PASS** — identical report |
| `/tmp/ph-engine/runs/25.8.7.3.M4Fa` | 25.8.7.3, promoted `73e56d7c…` | **FAIL (clean negative control)** — `command\|error\|paragraph-index-insert\|TypeError: not a function`; body unchanged (`ABCD`), no undo action, no crash |

Regressions on the same candidate (25.8.7.3): `text_runs` `/tmp/ph-engine/runs/25.8.7.3.A7qT` **PASS**,
`text_underline` `/tmp/ph-engine/runs/25.8.7.3.BWr6` **PASS** (after one spurious exit-124 retry on
`/tmp/ph-engine/runs/25.8.7.3.G2b3`, the known retry-once condition),
`text_pr_range` `/tmp/ph-engine/runs/25.8.7.3.Q8W8` **PASS**,
`inline_insert` `/tmp/ph-engine/runs/25.8.7.3.eN0S` **PASS**; `scripts/run_stage_tests.sh` `RESULT: PASS`;
`node tests/test_api_shim.js` PASS. Native rebuild OK (`/tmp/ph-build-relocated/bin/pluginhost.so`, 2 109 752 bytes,
`component_getFactory` exported).

Artifact `/tmp/ph-candidate-slice18.oxt`, sha256
`fd4e0b950801da558c4cabde56346e154d7da214df3310282fe188f4d513361d`. **Not promoted**;
`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (`/tmp/ph-promoted-guard.oxt` matches).

**Coverage truth:** `M0019 AddElement` → `MAPPED-LIMITED`/MLR-28, `editors` narrowed to `word` (only Writer is
mapped), test `tests/test_paragraph_index_insert.py`, class `ApiParagraph`.
`python3 tests/check_coverage.py` → `PASS; states: DONE=19 MAPPED-LIMITED=20 TODO=2077`.

## Slice 19: live character-property read (2026-12-04)

`ApiTextPr`/`ApiRun` getters used to answer for the **detached** object they were called on, so a plugin that read
formatting from the document got `false`/`0` defaults. Slice 19 adds one native read, `writer.getTextPr(target)`,
and wires `ApiParagraph.GetElementsCount()` / `GetElement(i)` / `GetTextPr()`, `ApiRun.GetText()` / `GetTextPr()` for a
live child, and `ApiTextRange.GetTextPr()` to it.

**Targets.** `null` = the current Writer selection; `{kind:"paragraph",index}` = the paragraph **mark**;
`{kind:"child",index,child}` = one Writer text portion. A `XPropertyState::getPropertyState` of `AMBIGUOUS_VALUE`
(mixed formatting across the covered text) reads as JSON `null` for that key; a Calc session is refused.

**Two defects found by a standalone UNO probe before the gate was written** (probe script, LibreOffice 25.8.7.3,
plain `AB` + bold/20pt `CD` in one paragraph):

| target | CharWeight | CharHeight | note |
| --- | --- | --- | --- |
| portion `AB` | `100.0` (DEFAULT) | `12.0` (DEFAULT) | |
| portion `CD` | `150.0` (DIRECT) | `20.0` (DIRECT) | |
| paragraph enumeration range | `100.0` (DEFAULT) | `12.0` (DEFAULT) | **range-start**, not the mark |
| `paragraph->getEnd()` | `150.0` (DIRECT) | `20.0` (DIRECT) | the paragraph mark |
| whole-paragraph selection | `None` (**AMBIGUOUS**) | `None` (**AMBIGUOUS**) | confirms `null` for mixed |

1. The paragraph target first returned the enumeration range, which reports the **first portion's** properties
   (`100.0`/`12.0`), not the paragraph mark upstream `ApiParagraph.GetTextPr` returns (`Paragraph.TextPr.Value`).
   Fixed to `paras[i]->getEnd()`, verified bold/20pt above.
2. Unset `CharColor` is `-1` (no colour / auto). The decoder turned that into `[255,255,255]` (white). Fixed to read
   `null` for any negative value.

**Gate.** `tests/plugins/text-pr-read` (hooks-off; there is no LogTest reply). The fixture asserts every read
in-command and throws on any mismatch; only after all pass does it append the marker `PASSED`. `tests/test_text_pr_read.py`
seeds plain `AB` + bold/20pt `CD`, selects the whole paragraph (mixed read), clears Undo, opens the deck and asserts
through UNO: body `ABCDPASSED`, `AB` at `100.0`/`12.0`, `CDPASSED` at `150.0`/`20.0`, and **exactly one** Undo action
(the marker edit) — so the reads themselves opened no Undo context and did not reformat the seed.

**Runs (candidate, not promoted).** Candidate `/tmp/ph-candidate-slice19.oxt` = `deac16f23a8bb8bc7ad5cc1e106c65ea9d319bc37be9a59412b3239d7cfaa07e`.

| release | run | status | result |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.5OjJ` | 0 | `ABCDPASSED`, one Undo, `command\|ok\|text-pr-read` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.1TlC` | 0 | `ABCDPASSED`, one Undo, `command\|ok\|text-pr-read` |
| 25.8.7.3 on `73e56d7c…` | `/tmp/ph-engine/runs/25.8.7.3.MmeZ` | 1 | `TypeError: not a function`, `ABCD` unchanged, zero Undo |

Regressions PASS on the same candidate (25.8.7.3): `text_runs` (`25.8.7.3.ceus`), `text_pr_range`
(`25.8.7.3.v3mZ`), `text_underline` (`25.8.7.3.d12q`), `paragraph_index_insert` (`25.8.7.3.bEbu`), `inline_insert`
(`25.8.7.3.v3F7`). `bash scripts/run_stage_tests.sh` → `RESULT: PASS (no failures)`; `node tests/test_api_shim.js` →
`PASS`.

`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (`/tmp/ph-promoted-guard.oxt` matches; re-hashed after the
pack/restore).

**Coverage truth.** `M0046 GetTextPr` was `DONE`/`ApiRun`/`tests/test_api_shim.js` over `cell;pdf;slide;word` — a
shim-only claim promoted to product coverage. It is now `DONE` over `word` only, class `ApiTextRange`, test
`tests/test_text_pr_read.py`, rule MLR-29. Getters `M0351/M0431/M0446/M0483/M0484` now cite the live gate under
MLR-29 (`editors=word`). New ADR rule MLR-29 records the Writer-only snapshot limit, mixed → `null`, and that a
"child" is a Writer portion (MLR-28), not an ONLYOFFICE logical child. `tests/check_coverage.py` gained `MLR-29:
{word}` in `SCOPED_MLRS`; negative control (temporarily widening `M0351` to `word;cell`) fails with
`MLR-29 is word-only but editors lists cell` (rc=1), restored → PASS.
`python3 tests/check_coverage.py` → `PASS; states: DONE=19 MAPPED-LIMITED=20 TODO=2077`.

## Slice 20: paragraph list and current paragraph (2026-12-04)

Upstream `ApiDocument.GetAllParagraphs()` (`word/apiBuilder.js:6978`) returns the content tree's paragraphs and
`ApiDocument.GetCurrentParagraph()` (`:7080`) returns the one the cursor is in, resolved from the **selection start**
(`Editor/Document.js:12190`, `Controller.GetCurrentParagraph`). The host needed no new enumeration: `writer.paragraphCount`
already walks the Writer body and skips tables (filtering on the `com.sun.star.text.Paragraph` service), so the shim's
`GetAllParagraphs()` is just `writer.paragraphCount` → `new ApiParagraph(i)`. The one new native op is the read
`writer.currentParagraph`, which resolves the caret paragraph and returns its index, or `null`.

**Probe (native UNO, 25.8.7.3; `/tmp/probe_curr2.py`, `/tmp/probe_cmp.py`, runs `fWuR`/`fTLG`, all exit 0).**
Two findings shaped the implementation:

1. `text.insertString(cursor, "...\n")` inserts a **line break**, not a paragraph. Seeding real paragraphs needs
   `insertControlCharacter(cursor, 0, False)` (`com.sun.star.text.ControlCharacter.PARAGRAPH_BREAK`). The first probe
   seed was wrong for exactly this reason.
2. For paragraph `P` and caret `C`, `XTextRangeCompare.compareRegionStarts(P->getStart(), C)` is `1` when `P` starts
   before `C`, `0` when equal, `-1` when after. The enclosing paragraph is therefore the **last** paragraph whose start
   is at/before the caret; a caret on a paragraph's end mark belongs to that paragraph. This held at document start,
   inside a paragraph, on a paragraph start, and on an end mark, and it matches upstream's selection-start rule. A caret
   at end-of-document after a text table maps to the paragraph *after* the table.

`doc.createInstance("com.sun.star.text.Paragraph")` + `insertTextContent` throws, so the gate seeds paragraphs with
`insertControlCharacter` only.

**Implementation.** `src/api_bridge.cxx`: op-list header documents `writer.currentParagraph () -> n | null`; new
`currentParagraphIndex(sessionKey)` takes `writerSelection()` (selection start), queries `XTextRangeCompare` on
`writerBody()`, scans `writerParagraphs()` keeping the last `compareRegionStarts(p->getStart(), caret) >= 0`, and returns
the index or `"null"`. The dispatch arm refuses any arguments and refuses a Calc session
(`the current paragraph is not available in Calc`). No edit, so no Undo action. `extension/js/api_shim.js` adds
`ApiDocument.GetAllParagraphs()` and `GetCurrentParagraph()` over the existing `ApiParagraph`; both reject arguments.

**Gate.** `tests/plugins/paragraph-list` (hooks-off) asserts every read inside the command — `GetAllParagraphs()` is an
array of length `GetElementsCount()` == 3, each `class === "paragraph"`, each text equals `GetElement(i).GetText()`
(`ALPHA`/`BETA`/`GAMMA`), and `GetCurrentParagraph().GetText() === "BETA"` because the selection starts in `BETA` and
ends in `GAMMA` — then makes the single deliberate edit `current.AddText("PASSED")`. `tests/test_paragraph_list.py`
seeds the three paragraphs, selects `BETA`+2 → `GAMMA`+2, clears Undo, opens the deck and, through UNO, asserts the body
becomes `ALPHA`/`BETAPASSED`/`GAMMA` with exactly **one** Undo action. A second native check (`_table_pass`, same
document) seeds `before`¶`1×1 TextTable(cell)`¶`after`, requires the body paragraph list to start `before` and end
`after` with the cell text absent, then replicates the containment rule with `XTextRangeCompare` and a `gotoEnd` caret
to prove end-of-document maps to `after`.

**Runs (candidate, not promoted).** Candidate `/tmp/ph-candidate-slice20.oxt` =
`4d5b122c12f10b180892fa50c40f44b226fbc360f2cbf8310e93c6c85a399f08`.

| release | run | status | result |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.qTKW` | 0 | `paragraph_list: PASS`, `ALPHA`/`BETAPASSED`/`GAMMA`, table check ok |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.lrKh` | 0 | `paragraph_list: PASS` (after spurious `ojzR` produced no output) |
| 25.8.7.3 on `73e56d7c…` | `/tmp/ph-engine/runs/25.8.7.3.oLGp` | 1 | negative control: `TypeError: not a function`, body unchanged, zero Undo |

Regressions PASS on the same candidate (25.8.7.3): `text_pr_read` (`25.8.7.3.I0my`), `paragraph_index_insert`
(`25.8.7.3.Bwsb`), `text_runs` (`25.8.7.3.RUdH`). `bash scripts/run_stage_tests.sh` → `RESULT: PASS (no failures)`;
`node tests/test_api_shim.js` → `PASS`.

`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (`/tmp/ph-promoted-guard.oxt` matches; re-hashed after the
pack/restore).

**Coverage truth.** `M0349 GetAllParagraphs` and `M0352 GetCurrentParagraph` were `cell;pdf;slide;word`/`TODO`; both
are now `word`/`MAPPED-LIMITED`/MLR-30/`ApiDocument`, gate `tests/test_paragraph_list.py`. New ADR rule MLR-30 records
the three limits: body paragraphs only (tables and their cell paragraphs are neither counted nor returned, unlike
upstream's content tree), Writer only (`writer.currentParagraph` refuses Calc), and `null` when the cursor is not in an
enumerated body paragraph, with the measured `compareRegionStarts` containment rule. `tests/check_coverage.py` gained
`MLR-30: {word}` in `SCOPED_MLRS`. `python3 tests/check_coverage.py` → `PASS; states: DONE=19 MAPPED-LIMITED=22
TODO=2075` (was `19/20/2077`).

## Slice 21: paragraph element removal (2026-12-04)

Upstream `ApiParagraph.RemoveElement(nPos)` (`word/apiBuilder.js:11359`) returns `false` when
`nPos < 0 || nPos >= Content.length - 1`, otherwise removes one content element, calls `CorrectContent()` and returns
`true`; `RemoveAllElements()` (`:11380`) removes every content element, calls `CorrectContent()` and returns `true`.
`CorrectContent()` re-adds an empty run, so a paragraph never becomes zero-element. The corpus calls these through
textcleaner and zhipu (read every run, `RemoveAllElements()`, rebuild with their formatting) and zotero
(`RemoveElement(n)` on a stale `link.element`).

**Measured Writer behaviour (native UNO probes on 25.8.7.3, `25.8.7.3.probe*`).** Deleting a portion's text
(`createTextCursorByRange(portion)->setString("")`) leaves exactly **one empty portion**; the paragraph count is
unchanged and a repeat delete of already-empty text is a no-op. That is the same observable shape as upstream's
"one empty run", so the host models removal as an in-place empty-text delete rather than a structural child delete.
One probe (`probe_del3`) crashed the office at `setPropertyValue` from raw Python — a probe-harness artifact only; the
plugin path formats through `text_runs` and never takes that call.

**Implementation.** `src/api_bridge.cxx`: op-list header documents `writer.removeChild (paragraphIndex, childIndex) ->
true | false` and `writer.clearParagraphChildren (paragraphIndex) -> true`; `paragraphIndexArg` validates the
paragraph, `removeParagraphChild` returns `false` with no edit for a negative/fractional/out-of-range child index and
otherwise empties that portion's text, `clearParagraphChildren` re-enumerates and empties every non-empty portion until
none remain. Both dispatch arms refuse a Calc session (`text runs are Writer-only`). `extension/js/api_shim.js` adds
`ApiParagraph.RemoveElement(nPos)` (arity throw; non-number/fractional/negative → `false` with no native call;
detached paragraphs splice locally and keep one empty part; live calls `writer.removeChild`) and
`ApiParagraph.RemoveAllElements()` (arity throw; detached → one empty part; live calls `writer.clearParagraphChildren`).

**Gate.** `tests/plugins/paragraph-remove` (hooks-off) asserts every step in-command: the seed is exactly two portions
`AB` (plain) + `CD` (bold), `RemoveAllElements()` returns `true` and leaves `GetElementsCount() === 1` with
`GetText() === ""`, the rebuild gives `XYCD`, a refused `RemoveElement(99)` returns `false` and edits nothing,
`RemoveElement(0)` leaves `CD`, then the single deliberate edit `AddText("PASSED")`.
`tests/test_paragraph_remove.py` seeds `AB` + bold `CD` 150, clears Undo, opens `PluginHostDeck`, waits for the marker
and asserts through UNO: body `CDPASSED`, exactly one remaining portion at `CharWeight 150`, exactly one Undo action.
The body is `CDPASSED` rather than a plain `PASSED` because Writer coalesces adjacent same-format text: the appended
marker merges into the bold `CD` portion, exactly as upstream would.

**Runs (candidate, not promoted).** Candidate `/tmp/ph-candidate-slice21.oxt` =
`0ac64142490312a64c31b11b72a09ef523d2f0693287df69c17eb49d1c6daaec`.

| release | run | status | result |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.eFR3` | 0 | `paragraph_remove: PASS`, body `CDPASSED`, one 150.0 portion, 1 Undo |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.5rH3` | 1 | first attempt: gate's own over-strict assertion (`'PASSED' CharWeight 150.0 != 100`); plugin ran, body `CDPASSED`, 1 Undo |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.isOp` | 0 | `paragraph_remove: PASS`, body `CDPASSED`, one 150.0 portion, 1 Undo |
| 25.8.7.3 on `73e56d7c…` | `/tmp/ph-engine/runs/25.8.7.3.8WAO` | 1 | negative control: `command\|error\|paragraph-remove\|TypeError: not a function`, body `ABCD` unchanged, 0 Undo |

Regressions PASS on the same candidate (25.8.7.3): `text_runs` (`25.8.7.3.7lAV`), `paragraph_index_insert`
(`25.8.7.3.hjMz`, `25.8.7.3.VJFz`), `text_pr_read` (`25.8.7.3.G9tU`). One earlier `paragraph_index_insert` run
(`25.8.7.3.Qlar`) logged `command|ok` and then aborted at shutdown (status 134 + dump); the identical candidate passed
on re-run, and the promoted `73e56d7c…` is not a valid baseline for that slice-16 test (it logs
`TypeError: not a function`), so it is classified as a pre-existing shutdown flake, not a slice-21 regression.
`node tests/test_api_shim.js` → `PASS`.

`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (`/tmp/ph-promoted-guard.oxt` matches; re-hashed after the
pack/restore).

**Coverage truth.** `M0079 RemoveAllElements` and `M0326 RemoveElement` were `cell;pdf;slide;word`/`TODO`; both are
now `word`/`MAPPED-LIMITED`/MLR-31/`ApiParagraph`, gate `tests/test_paragraph_remove.py`. New ADR rule MLR-31 records
the three limits: Writer only; the unit is a Writer text portion (adjacent same-format text is one portion, MLR-28), so
`AddText` can merge into a neighbour; and removal leaves an empty portion rather than deleting the element object.
`tests/check_coverage.py` gained `MLR-31: {word}` in `SCOPED_MLRS`. `python3 tests/check_coverage.py` → `PASS; states:
DONE=19 MAPPED-LIMITED=24 TODO=2073` (was `19/22/2075`). Negative control: widening `M0326` to `word;cell` makes the
gate `FAIL … MLR-31 is word-only but editors lists cell` (rc 1); restored → PASS.

## Slice 22: Calc range read/write proof and tracking correction (2026-12-04)

The nine Calc `ApiWorksheet`/`ApiRange` members that Date Picker (`datepicker/scripts/code.js:818,846,855,865,876`),
Serbian Text Converter (`:313-339`), Zhipu (`zhipu/scripts/main.js:220`) and the AI helper library
(`ai/scripts/helpers/helpers.js:5751`) call — `GetRange`, `GetSelection`, `GetValue`, `GetName`, `Clear`,
`GetNumberFormat`, `SetNumberFormat`, `ForEach` — were implemented in `extension/js/api_shim.js` and
`src/api_bridge.cxx` in an earlier slice and were shipped in the promoted OXT, but **no gate proved them on a real
sheet and every one was still marked `TODO` in `docs/API_COVERAGE.csv`.** This slice adds that gate and corrects the
tracking. It adds no production code.

**The negative control did not fail — and that is the honest finding.** Against the promoted artifact
`73e56d7c…` (`/tmp/ph-promoted-guard.oxt`) the new gate also passes (`25.8.7.3.wokT`). Diffing the two OXTs'
`js/api_shim.js` shows the Calc section is byte-identical in the promoted and candidate builds: these members were
already in `dist`. So this slice **cannot** claim new host behaviour. What it delivers is (a) a real-document proof
that closes a tracking hole (nine members marked `TODO` that actually work) and (b) the ADR limits a future edit must
not regress. A slice that wanted to claim *new* code would need a member the promoted build does not implement; the
honest label for the nine members is `MAPPED-LIMITED` with their measured limits, not `DONE`.

**Implementation (already present, now documented).** `extension/js/api_shim.js`: `ApiRange.ForEach` iterates
row-major and refuses more than 256 cells with a `RangeError` at the shim before any visit; `GetValue` returns a bare
value for one cell and rows otherwise; `Clear`/`SetNumberFormat`/`GetNumberFormat` map to `calc.clear`/
`calc.setNumberFormat`/`calc.getNumberFormat`. `src/api_bridge.cxx`: `calc.iterationBounds` (256-cell bound, throws a
C++ exception that aborts the command — not JS-catchable), `dateFormatCode` accepts only the seven pinned Date Picker
date codes and refutes any other code (`unsupported date number format`) — *renamed `calcNumberFormatCode` and widened
to also accept `"@"` by slice 46 / MLR-60* — `jsonFromAny` maps an empty cell to JSON
`null`, and `calc.selection` refuses a multi-area selection (`XSheetCellRanges`).

**Gate.** `tests/plugins/calc-range-read` (hooks-off) asserts every precondition **in-command** and throws on the first
mismatch: active-sheet name is `Sheet1`; `GetRange("B2:C3").GetValue()` returns `[["b2",12],["b3","c3"]]` and
`GetRange("B2").GetValue()` returns the bare `"b2"`; `ForEach` visits `b2|12|b3|c3` row-major and a write through the
visited `ApiRange.SetValue` lands in B2; `Clear()` on `C3` returns `true`, empties it and leaves `C2 == 12`;
`SetNumberFormat("yyyy-mm-dd")` returns `true` and `GetNumberFormat()` returns a code containing `YYYY`/`MM`/`DD`;
`SetNumberFormat("0.00")` is refused with a `date number format` error; then the one deliberate edit writes `PASSED`
and records the normalised code to A2. `tests/test_calc_range_read.py` seeds `B2:C3`, `D4 = 45000`, selects `A1`,
clears Undo, opens `PluginHostDeck`, waits for `A1 == "PASSED"`, and reads through UNO: `A1 == PASSED`,
`B2 == visited`, `C2 == 12`, `C3 == ""`, `D4`'s stored format string is `YYYY-MM-DD` (recorded, case-insensitive;
MLR-9/MLR-32), and exactly **one** Undo action.

**Two defects in the first draft of the gate, found and fixed before the pass (worth recording):**
1. The first run (`25.8.7.3.pLIc`) failed with `ReferenceError: expect is not defined`: assertion helpers must be
   declared **inside** the `callCommand` callback. `callCommand` evaluates its callback in a separate QuickJS context,
   so a plugin-scope helper is not visible there. Fixed by moving `expect` inside the callback.
2. The >256-cell `ForEach` refusal **cannot** live in a real-document fixture. `calc.iterationBounds` increments
   `iterationDepth` *before* the native throw (`src/command_engine.cxx:81`), so the C++ exception is latched into
   `engine.iterationError` and poisons every later `__ph_call` in the same command — an uncatchable abort that rolls
   the whole command back. That guard is already unit-tested at `tests/test_api_shim.js:215` and was removed from the
   fixture (a comment there explains why). The non-date `SetNumberFormat` refusal is a normal call and *is*
   JS-catchable, so it stays. A follow-on gate bug (`_format_code(doc, "D4")[0]` indexed the first character, so
   `"YYYY-MM-DD"` read as `"Y"`) was also fixed.

**Runs (candidate, not promoted).** Candidate `/tmp/ph-candidate-slice22.oxt` =
`442f4d5f61ef94386c2a816512c68c6771b6a2965638665869b1415e48f2c6c8`.

| release | run | status | result |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.5wi9` | 0 | `calc_range_read: PASS`, A1 `PASSED`, B2 `visited`, C2 `12`, C3 ``, D4 `YYYY-MM-DD`, 1 Undo |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.uJuV` | 0 | `calc_range_read: PASS` |
| 25.8.7.3 on `73e56d7c…` | `/tmp/ph-engine/runs/25.8.7.3.wokT` | 0 | negative control **also PASS** — see the honest finding above |

Iteration history (same candidate, before the two fixes): `25.8.7.3.pLIc` (ReferenceError), `25.8.7.3.G82b` (256-cell
abort), `25.8.7.3.lDun` (GetNumberFormat expected a formatted date), `25.8.7.3.TcKE` (`command|ok`, gate read `"Y"`).

Regressions PASS on the same candidate (25.8.7.3): `paragraph_list` (`25.8.7.3.6IQZ`), `paragraph_remove`
(`25.8.7.3.8EtC`), `undo_redo` (`25.8.7.3.0U87`). `node tests/test_api_shim.js` → `PASS`.

`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (`/tmp/ph-promoted-guard.oxt` matches; re-hashed after pack).

**Coverage truth.** Eight rows moved from `TODO` to `MAPPED-LIMITED`/MLR-32: `M0009 GetRange`,
`M0131 GetValue`, `M0068 GetName`, `M0195 Clear`, `M1413 ForEach`, `M0434 GetNumberFormat`, `M0224 SetNumberFormat`
(gate `tests/test_calc_range_read.py`) and `M0284 GetSelection` (gate `tests/test_replace_text_smart.py`, which proves
a real single-rectangle selection). New ADR rule **MLR-32** records the five limits: 256-cell row-major `ForEach` cap;
seven pinned date codes only and `GetNumberFormat` returns the normalised code, not a formatted value; empty cell reads
`null`; `Clear` touches only the target; `GetSelection` refuses a multi-area selection. `tests/check_coverage.py`
gained `MLR-32: {cell}` in `SCOPED_MLRS`. `python3 tests/check_coverage.py` → `PASS; states: DONE=21
MAPPED-LIMITED=32 TODO=2063` (was `21/24/2071`).

**Still open / not done here.** `SearchAndReplace` (M1104) remains `TODO` — a Writer gate would be its proof, not
this slice. `PluginWindow`/`GetSelectionType` are absent from `API_COVERAGE.csv` and `API_INVENTORY.csv`
(`scripts/inventory.py` must be extended before a row can exist); tracked separately in `docs/FULL_API_STATUS.md`.

## Slice 23: GetActiveCell on a live Calc sheet (2026-12-04)

Date Picker, Icons, Pixabay, Random Cat and Serbian Text Converter call
`Api.GetActiveSheet().GetActiveCell()` and then use the result as an `ApiRange`. Neither
`ApiWorksheet.GetActiveCell` nor `ApiRange.GetClassType` existed, so all five threw
`TypeError: not a function` at their first command. The shim now builds the range from the **existing**
`calc.activeCell` op (`src/api_bridge.cxx:832-839`, which already returns `[col, row, commandTitle]` for a single
selected cell and refuses a multi-cell selection) — **no new native code**.

`tests/test_calc_active_cell.py` + `tests/plugins/calc-active-cell` seed `C3` with `seed-c3-value` and select it,
assert **inside** the `callCommand` callback that `GetClassType()` is `"range"` and `GetValue()` is the seeded
text and that `GetActiveCell("C3")` throws, then write the one visible marker `PASSED` into `A1`. The Python side
reads `A1` and the Undo stack through UNO — an API reply is never the proof.

| Version | Run directory | Exit | Observed |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.xXUA` | 0 | `command|ok|calc-active-cell`, A1 `PASSED`, 1 Undo |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.96BN` | 0 | same report |
| 25.8.7.3 on promoted `73e56d7c…` | `/tmp/ph-engine/runs/25.8.7.3.N2F8` | 1 | **negative control FAILs** as required: `command|error|calc-active-cell|TypeError: not a function` |
| 25.8.7.3 `calc-range-read` regression | `/tmp/ph-engine/runs/25.8.7.3.QrCA` | 0 | `calc_range_read: PASS` |

Unlike slice 22, the negative control **does** fail here: `GetActiveCell` is genuinely absent from the promoted
build, so this slice claims new host behaviour. `M0925 GetActiveCell` → `cell`/`MAPPED-LIMITED`/MLR-34/
`ApiWorksheet`. Candidate `/tmp/ph-candidate-activecell.oxt` (`a725f071…`). **`dist/` is not promoted** and stays
`73e56d7c…` (`/tmp/ph-promoted-guard.oxt`); promoting the candidate needs explicit approval.

## Slice 24: coverage blindness and the dispatch gate (2026-12-04)

`docs/API_COVERAGE.csv` is generated from the ONLYOFFICE *example* corpus, and nothing checked it against the
code. Two opposite failures had therefore accumulated:

- **Invisible members.** A member the host really dispatches but no example calls had **no row at all**.
  `GetSelectionType`, `GetImageDataFromSelection` and `PluginWindow` were all invisible; a "what is left" count
  drawn from the table silently omitted them.
- **A false `DONE`.** `M0399 GetVersion` was `DONE` with no test, and the claim did not hold in the way the table
  implied: the host answers its own version string (`1.0.0`), not the ONLYOFFICE editor build.

`tests/check_coverage.py` now closes the inverse hole deterministically: `check_dispatch_coverage()` greps every
`src/*.cxx` for `name == "Member"` and requires a coverage row for each reviewed name, with a reviewable,
self-checking `DISPATCH_EXEMPT` map for the two names that must not have one — `LogTest` (a `PH_TEST_HOOKS`-only
switch, never shipped) and `onSelectionChanged` (**not** an ONLYOFFICE plugin event; only
`onTargetPositionChanged` is declared in `sdkjs/common/base-plugin-events.js`, and the host emits that one). The
gate was proven to bite: deleting `M2118 GetSelectionType` fails with
`dispatched member 'GetSelectionType' (src/document_bridge.cxx:385, src/protocol_adapter.cxx:94)`.

Three rows were added and one corrected:

| Row | Was | Now | Rule |
| --- | --- | --- | --- |
| `M0399 GetVersion` (method) | `DONE`, no test | `MAPPED-LIMITED`, `test_version_probe.py` | MLR-35 |
| `M2117 GetSelectionType` | no row | `MAPPED-LIMITED`, `test_version_probe.py` | MLR-36 |
| `M2118 GetImageDataFromSelection` | no row | `MAPPED-LIMITED`, `test_stage14.py` | MLR-37 |
| `M0925 GetActiveCell` | `TODO` | `MAPPED-LIMITED`, `test_calc_active_cell.py` | MLR-34 |

`GetImageDataFromSelection` had a **stale gate**: `tests/plugins/probe-real` reported `{bytes, head}` while
`tests/test_stage14.py` expected `{src, width, height}`, so the gate could never have passed. After fixing the
fixture it passes live on a 2×1 non-square PNG (`width=2,height=1`, so swapped dimensions fail) on a
`PH_TEST_HOOKS` build (`/tmp/ph-candidate-hooks14.oxt`, `/tmp/ph-engine/runs/25.8.7.3.ILWS`), with a clean
negative control on the promoted guard, which lacks `LogTest`
(`/tmp/ph-engine/runs/25.8.7.3.DvGC`). `GetVersion`/`GetSelectionType` were re-verified on the candidate
(`/tmp/ph-engine/runs/25.8.7.3.srMA`) and shown **absent** from the promoted guard
(`/tmp/ph-engine/runs/25.8.7.3.VoFZ` — `method not supported: GetVersion`), which is why `M0399` could not stay
`DONE` without a test. `python3 tests/check_coverage.py` → `PASS; states: DONE=20 MAPPED-LIMITED=37 TODO=2061`.

**Still open / not done here.** `PluginWindow` (10 plugins, the highest-demand unimplemented member) is a native
GTK dialog, not a dispatched PascalCase op, so the new gate does not cover it and it still has no row; choosing
its convention is the next tracking task (PLAN_NEXT item 63). Making the gate cover `PluginWindow`'s dispatch
path (and thereby every dialog-surface member) is deliberately deferred rather than guessed.

## Slice 25: dialog-surface and toolbar coverage (2026-12-04)

Slice 24 made `src/*.cxx` dispatches visible, but two real members live entirely in the **page runtime** and stayed
invisible: `window.Asc.PluginWindow` (installed at `extension/content/runtime.js:443`) and the `executeMethod`
names `AddToolbarMenuItem`/`UpdateToolbarMenuItem` (answered at `runtime.js:495`, never reaching the bridge). The
dispatch gate only scanned `src/*.cxx`, so nothing forced a row for them.

`tests/check_coverage.py` now scans both owners: `_scan_runtime()` reads `runtime.js` for `name === "X"` and
`window.Asc.X = …` (`RUNTIME_NAME_RE`/`RUNTIME_EXPORT_RE`), and `dispatched_names()` unions the native and runtime
scans. It bites: deleting the new `M2121 PluginWindow` row fails the gate with
`dispatched member 'PluginWindow' (extension/content/runtime.js:443) has no docs/API_COVERAGE.csv row`.

Three rows were added, each `editors=cell` because the live proof is a Calc session:

| Row | State | Rule | Gate |
| --- | --- | --- | --- |
| `M2119 AddToolbarMenuItem` (`executeMethod`) | `MAPPED-LIMITED` | MLR-38 | `tests/test_upstream_chinese_formatter.py` |
| `M2120 UpdateToolbarMenuItem` (`executeMethod`) | `MAPPED-LIMITED` | MLR-38 | `tests/test_upstream_chinese_formatter.py` |
| `M2121 PluginWindow` (`method`) | `MAPPED-LIMITED` | MLR-39 | `tests/test_smart_convert.py` |

**MLR-38 (toolbar)** records that the host renders these items as **flat HTML `<button>` elements in the detached
WebKit page**, not in the native LibreOffice ribbon, and only accepts the
`{guid, tabs:[{text, items:[{id, type:"button", text, hint?, icons?, lockInViewMode?, separator?}]}]}` button shape;
clicks arrive page-locally through `attachToolbarMenuClickEvent`. This is why OnlyMath's `"big-button"` + nested
`items` payload (`onlymath/assets/index-CNZpsu_r.js`) is **refused**, not a bug: it is outside the accepted shape,
and `scroll-manager`'s per-plugin `id:"plugins"` tab renders as one page-local row. The physical proof is Chinese
Formatter's Smart Convert click (`test_smart_convert.py`): the real B3:C3 edit and its single Undo.

**MLR-39 (PluginWindow)** records the native GTK-dialog contract (`modalTarget` at `runtime.js:180`, dialog at
`src/webhost_linux.cxx:536-745`): allowed keys `url, description, isModal, isVisual, size, EditorsSupport, buttons`,
`isVisual` must be `true`, 1–2 buttons trimmed and ≤160 UTF-8 bytes with primary→0 / second→1 / Cancel-Escape→-1
delivered to the plugin as 1, `.html`-only same-origin URL, size 100–4000, one dialog at a time opened from a
current toolbar action, and non-modal report windows that survive a button press for the parent's `command(...)`.
`activate` is not implemented. The physical proof is the Settings form (`test_upstream_chinese_formatter.py
--settings`: open → Escape → Return reopens → Save, cells B3:C3/D3, notes, formats and Undo/Redo unchanged) and the
two-window Smart Convert report (`test_smart_convert.py`, Apply & Save + one Undo).

`python3 tests/check_coverage.py` → `PASS; DONE=20 MAPPED-LIMITED=40 TODO=2061` (was `20/37/2061`);
`node tests/test_api_shim.js` and `node tests/test_runtime.js` → `PASS`. Negative control: deleting `M2121` fails
the gate; removing `AddToolbarMenuItem` from the runtime dispatch fails `M2119` (restored identical). Candidate
`/tmp/ph-candidate-smart6.oxt` (`dcdd9e8b…`). **`dist/` is not promoted** and stays `73e56d7c…`
(`/tmp/ph-promoted-guard.oxt` re-hashed identical).

**Still open / not done here.** OnlyMath's `"big-button"`/nested toolbar shape is refused by design (MLR-38); making
the host render it is a future feature, not a coverage gap. `PluginWindow.activate()` is unimplemented (MLR-39) and
`ResizeWindow`/`OAuth*` remain genuinely unimplemented names in `API_USAGE.csv`.

## Slice 26: `ApiRange` row/column address getters (2026-12-04)

Four read-only `ApiRange` members were unimplemented but are real plugin dependencies: `GetRow` (6 plugins),
`GetCol` (5), `GetRowsCount` (3) and `GetColumnsCount` (2) — Icons, Pixabay, Random Cat, Salesforce, Serbian Text
Converter, Curly, AI and Zhipu. Upstream semantics are `GetRow() = bbox.r1 + 1`, `GetCol() = bbox.c1 + 1`,
`GetRowsCount() = bbox.getHeight()` and `GetColumnsCount() = bbox.getWidth()`
(`/tmp/sdkjs2/cell/apiBuilder.js:10991`, `:11006`, `:11173`, `:11195`): row/column are **1-based top-left**;
counts are a **size**, not an end index.

**A separate native op, deliberately.** The obvious reuse candidate was `calc.iterationBounds`, but it exists to
bound `ForEach` writes and therefore requires a command Undo context, an unprotected sheet and ≤256 cells. A
read-only address getter must answer on any sheet, so inheriting those write preconditions would be wrong. The new
`calc.rangeBounds(sheet, addr)` (`src/api_bridge.cxx:963-969`) returns zero-based
`[startCol, startRow, endCol, endRow]` from UNO's `XCellRangeAddressable::getRangeAddress()`, normalised with
`min`/`max` so a reversed address (`"C3:B2"`) never depends on UNO preserving input order, and performs no cell
read, no allocation and no undo-context check. The shim translates to ONLYOFFICE's 1-based boundary
(`extension/js/api_shim.js:103-116`) and never string-parses an address, so `"A:A"`/`"1:1"` whole-row/column
ranges stay correct.

**Contract recorded.** `MLR-40` (`docs/adr/ADR-003-mapped-limited-rules.md:619`) states the 1-based top-left and
size semantics, the read-only preconditions, and Calc-only scope. Coverage rows `M0042 GetRow`, `M1460 GetCol`,
`M0491 GetRowsCount` and `M0479 GetColumnsCount` are `cell`/`MAPPED-LIMITED`/`MLR-40`, gated by
`tests/test_calc_range_read.py`; `tests/check_coverage.py` scopes `MLR-40` to `cell`.

**Evidence.** Unit: `node tests/test_api_shim.js` asserts `B2:C3 → 2/2/2/2`, `AA10 → 10/27/1/1`, and reversed
`C3:B2 → 2/2/2/2` plus the exact twelve-call `calc.rangeBounds` sequence; `node tests/test_runtime.js` → PASS;
`python3 tests/check_coverage.py` → `PASS; DONE=20 MAPPED-LIMITED=44 TODO=2057`. Live, hooks-off, in-command
assertions on a real Calc sheet (including the reversed address):

| Release | Run dir | Status | Log |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.O562` | 0 | `command\|ok\|calc-range-read` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.Sw1g` | 0 | `command\|ok\|calc-range-read` |

Negative control on the promoted guard `/tmp/ph-promoted-guard.oxt`
(`/tmp/ph-engine/runs/25.8.7.3.WBFv`) exits 1 with `command|error|calc-range-read|TypeError: not a function`, so
the gate measures the new code rather than a vacuous pass. Candidate `/tmp/ph-candidate-slice26b.oxt` sha256
`f85f570511ebc179f8d37b14d340a3158da78821e5839d7a25cc047025e38720` (supersedes `26d5b5e8…` after the
reversed-range normalisation) is **not promoted**; `dist/` is restored to the promoted guard `73e56d7c…`.

**Resolved in slice 27.** The context-menu pair (`M2064`/`M2075`) that was parked above now has a physical gate
(see [Slice 27](#slice-27-context-menu-renders-and-clicks-a-real-native-menu-2026-12-04)). `ResizeWindow`, `OAuth*`,
`PluginWindow.activate()` and OnlyMath's `"big-button"` toolbar shape remain open as recorded in slices 25.

## Slice 27: context menu renders and clicks a real native menu (2026-12-04)

`AddContextMenuItem` (`M2064`) and `UpdateContextMenuItem` (`M2075`) are the same
`extension/content/runtime.js:506` branch. `M2064` was `DONE` on a JS-only unit test, `M2075` was `TODO`, and the
live `tests/test_stage15.py` gate pins the unmodified upstream `context_menu_example`, which is **absent** from the
pinned marketplace corpus (`82f3349`). Neither row had a live proof of the *rendered* menu. A local fixture
(`tests/plugins/context-menu-live`) plus a physical gate (`tests/test_context_menu_live.py`) close that gap without
the missing sample, using the same physical right-click + AT-SPI observation `test_stage15.py` uses.

What the gate proves, hooks-off, on a real Calc document:

1. `AddContextMenuItem` then `UpdateContextMenuItem` each reach the native cache (`protocol|contextMenu|…|items=1`,
   twice; Update replaces the whole list so one item remains);
2. a **physical** right-click in the grid runs the native interceptor (`src/context_menu.cxx`,
   `ctxmenu|returned`), and LibreOffice exposes the plugin's item as a **visible, SHOWING `ROLE_MENU_ITEM`** via
   AT-SPI;
3. a **physical** click on that visible item dispatches `vnd.pluginhost:context-menu-live:live-update` through the
   frame's `ProtocolHandler` (`src/menu_dispatch.cxx`, `ctxmenu|click|…|live-update`) and the page callback writes
   `B1 = update:live-update`;
4. the Add handler is still bound after Update: an internal `MenuDispatch` of `live-add` writes `A1 = add:live-add`.

Rows `M2064/M2075` → `cell`/`MAPPED-LIMITED`/**MLR-41** (nested submenus are flattened; see
`docs/adr/ADR-003-mapped-limited-rules.md`). `python3 tests/check_coverage.py` →
`PASS; DONE=19 MAPPED-LIMITED=46 TODO=2056`; usage-weighted coverage **403/1142 = 35.3%** (was 402/1142).

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.pkSF` | 0 | `ctxmenu|returned` + visible item at `(740,888)` + `ctxmenu|click|…|live-update`, A1/B1 written |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.4mt1` | 0 | same physical chain; A1/B1 written |

Run against the promoted guard `/tmp/ph-promoted-guard.oxt` (`73e56d7c…`), which contains this runtime branch and
the `MenuDispatch` registration, so the evidence is authoritative for the current code. `dist/` remains the guard;
nothing is promoted or committed.

## Slice 28: Writer paragraph properties (2026-12-05)

The largest remaining Writer cluster in `docs/API_USAGE.csv` was paragraph formatting: `ApiParagraph.GetParaPr`
plus the six `ApiParaPr` fields (`jc`, `spacingBefore`, `spacingAfter`, `indLeft`, `indRight`, `indFirstLine`) —
18 usage members across six marketplace plugins (zotero, cvbuilder, styletemplates, textcleaner, ai, mendeley).
Upstream backs `ApiParaPr` with a copy of the paragraph's `Pr` (`/tmp/sdkjs2/word/apiBuilder.js:11260`), where
each setter writes one field; the only non-trivial conversion is
`private_Twips2MM = 25.4 / 72 / 20 * twips` (`:36647`), i.e. **1/100 mm = round(twips * 2540 / 1440)**, matching
LibreOffice's `ParaTopMargin`/`ParaBottomMargin`/`ParaLeftMargin`/`ParaRightMargin`/`ParaFirstLineIndent`
(100th mm) and `ParaAdjust` (`ParagraphAdjust` LEFT/RIGHT/BLOCK/CENTER). No new document model was introduced:
the existing `writerParagraphs()`/`writerSelection()` idiom and one `CommandEngine::run` Undo context carry it.

**Honesty correction.** `cvbuilder/scripts/index.js` and `zotero/src/app/services/citation-doc-service.js` call
`SetJc`/`SetSpacingAfter`/`SetIndLeft`/`SetIndFirstLine` **directly on an `ApiParagraph`**, which upstream sdkjs
does not define (only `ApiParaPr` has them, so upstream silently ignores such calls). This host answers the direct
calls as a pass-through to the same `writer.setParaProps` so the plugin's later `GetParaPr()` read matches what it
asked for; that surface is an intentional extension, recorded as **MAPPED-LIMITED** under MLR-42, never as `DONE`
of a real sdkjs method. Detached paragraphs have no live paragraph mark and the direct setters throw
`detached paragraph formatting is not supported`.

**Implementation.**

- `extension/js/api_shim.js:334-374` — `ApiParaPr` over exactly six fields; each setter validates its type and
  range, stores locally and returns `this`; `GetParaPr()` returns a **fresh snapshot** from
  `writer.getParaProps`; direct `ApiParagraph` setters delegate to `writer.setParaProps`.
- `src/api_bridge.cxx:661-734` — `writer.getParaProps` / `writer.setParaProps`, the twips ⇄ 1/100 mm conversion,
  the alignment mapping, and explicit refusal of unknown keys, wrong types and non-Writer sessions.
- `tests/test_api_shim.js:659-690` — getter/setter round-trips, invalid-value refusals, fresh-snapshot identity,
  and the exact four-call native sequence.
- `tests/test_paragraph_props.py` + `tests/plugins/paragraph-props/` — live Writer gate.

**Contract recorded.** `MLR-42` (`docs/adr/ADR-003-mapped-limited-rules.md:666`) states the covered six-field
subset, the conversion, Writer-only scope, the direct-`ApiParagraph` extension, detached-paragraph refusal, and the
live-proven subset. Coverage rows `M0034 SetJc`, `M0056 GetParaPr`, `M0190 SetSpacingAfter`, `M0223 SetIndFirstLine`,
`M0258 SetSpacingBefore`, `M0279 SetIndLeft`, `M0280 SetIndRight`, `M0355 GetJc`, `M0428 GetIndFirstLine`,
`M0429 GetIndLeft`, `M0430 GetIndRight`, `M0438 GetSpacingAfter` and `M0439 GetSpacingBefore` are
`word`/`MAPPED-LIMITED`/`MLR-42`; live-proven rows cite `tests/test_paragraph_props.py`, unit-only rows cite
`tests/test_api_shim.js`.

**Evidence.** Unit: `node tests/test_api_shim.js` → PASS; `node tests/test_runtime.js` → PASS;
`python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=59 TODO=2043`; usage-weighted
**432/1142 = 37.8 %** (was 403/1142 = 35.3 %). Stage: `bash scripts/run_stage_tests.sh` → `RESULT: PASS (no
failures)` (`/tmp/ph-slice28-stage.log`); build and pack logs at `/tmp/ph-slice28-build.log` and
`/tmp/ph-slice28-pack.log`. Live, hooks-off, in-command assertions on a real Writer document:

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.pXhR` | 0 | `FirstPASSED`; `ParaAdjust=CENTER`; `ParaBottomMargin=423`; `undoTitles=1`; `restored=true` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.d1ot` | 0 | same values; `command\|ok\|paragraph-props` |

Negative control on the promoted guard `/tmp/ph-promoted-guard.oxt`
(`/tmp/ph-engine/runs/25.8.7.3.Fk6H`) exits 1 with
`command|error|paragraph-props|TypeError: not a function`, so the gate measures the new code rather than a vacuous
pass. Candidate `/tmp/ph-candidate-slice28.oxt` sha256
`3d230ac6f4cd31e8dd290735d17384e58d577653422a6cd1f641d538ca87c10a` is **not promoted**; `dist/` is restored to
the promoted guard `73e56d7c…`.

**Limits — not claimed.** The live gate proves the **indexed** paragraph path with `SetJc("center")` and
`SetSpacingAfter(240)`, the corresponding `GetParaPr()` readback, and exactly one Undo that restores text and
formatting. The selection (`null`) target path and the four other UNO mappings (`spacingBefore`, `indLeft`,
`indRight`, `indFirstLine`) are implemented and unit-gated but **not live-proven**. Detached paragraphs cannot
carry paragraph formatting and explicitly error. A discarded 25.2 attempt
(`/tmp/ph-engine/runs/25.2.3.2.fsUw`, port 32991) reached UNO but never produced `host.log` or a handshake and was
cancelled (143) before the serial retry on 32993 passed; that is an environment flake, not product evidence.

## Slice 30: Calc `ApiRange.GetAddress` and `Api.GetSelection` (2026-12-05)

The queue head after slice 28 was candidate **D** (`ApiRange.Select` / `GetAddress`). Re-measuring the pinned
marketplace corpus (`/tmp/onlyoffice-marketplace-research/sdkjs-plugins/content`) split it: **Calc
`ApiRange.Select` has zero real callers** — all eight `.Select()` sites are Writer-side `ApiParagraph`/
content-control calls — so `Select` was deferred, and slice 30 became the two Calc members that *are* called:
`Api.GetSelection()` (7 plugins, `ai` calls it at `helpers.js:4530,5407,5488,5942,6228,6477,7163`) and
`ApiRange.GetAddress(...)` (3 plugins: `ai`, `serbian-text-converter`, `salesforce`). Both are a **pure JS shim**
over the existing `calc.selection` / `calc.rangeBounds` native reads — no native change.

Upstream `Api.GetSelection` is literally `return this.GetActiveSheet().GetSelection()` (`cell/apiBuilder.js:1227`),
so the shim reuses the MLR-32 `ApiWorksheet.GetSelection` preconditions unchanged. `ApiRange.GetAddress`
(`cell/apiBuilder.js:11382`) formats the native bounds as an xlA1 string; the shim keeps the bounds zero-based and
recognises whole-column/whole-row from the rows/columns rather than parsing the address. `calc.rangeBounds`
(`src/api_bridge.cxx:1054`) calls only `rangeOf` + `jsonBounds` and has **no 256-cell cap**, so whole-column/
whole-row reads are safe, and `jsonBounds` normalises reversed ranges top-left first.

**Implementation.**

- `extension/js/api_shim.js:166-194` — `GetAddress(RowAbs, ColAbs, RefStyle, External, RelativeTo)` mirrors the
  upstream xlA1 branch; `isOneCol` = `c1===c2 && r1===0 && r2===1048575`, `isOneRow` = `r1===r2 && c1===0 &&
  c2===16383`; `Address` getter = `GetAddress(true, true)`. Non-`xlA1` `RefStyle`, truthy `External` and non-null
  `RelativeTo` throw **before any native call**.
- `extension/js/api_shim.js:598-600` — `Api.GetSelection()` delegates to `Api.GetActiveSheet().GetSelection()`.
- `extension/js/api_shim.js:206-215` — `columnLetters` extracted and reused by `cellAddress`.
- `tests/test_api_shim.js` — `boundsOf` gains `A:A`/`1:1`/`A:C`/`3:5`; all address forms, the `Address` property,
  one `calc.rangeBounds` per call, and the three refusals issuing **zero** native calls.
- `tests/test_calc_getaddress.py` + `tests/plugins/calc-getaddress/` — live Calc gate.

**Contract recorded.** `MLR-43` (`docs/adr/ADR-003-mapped-limited-rules.md`) states the pure-shim mapping, the
reuse of the MLR-32 preconditions, the exact isOneCell/isOneCol/isOneRow formulas, `Address = GetAddress(true,true)`,
and the xlR1C1/External/RelativeTo refusals. Row `M0118 GetAddress` → `cell`/`MAPPED-LIMITED`/`MLR-43`.
`M0085 Select` (and the Calc `Select` members) stay `TODO` — no caller. `M0284 GetSelection` remains the
`ApiWorksheet` row from MLR-32; there is no separate `Api.GetSelection` member row, and `check_coverage.py` does not
require one because the member delegates to the gated worksheet method.

**Evidence.** Unit: `node tests/test_api_shim.js` → PASS; `node tests/test_runtime.js` → PASS;
`python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=60 TODO=2042`; usage-weighted recomputed fresh
**435/1142 = 38.1 %** (was 432/1142 = 37.8 %; `GetAddress` adds its 3-plugin weight, `Api.GetSelection` adds no
separate row). Live, hooks-off, in-command assertions on a real Calc document, candidate
`/tmp/ph-candidate-slice30.oxt` sha256 `421a3d527abd12e632c4e02e0560b1097d80bd4b5f240931a518a3407ccc0ac3`:

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.nuAg` | 0 | `A1=PASSED`; `C3=seed-c3-value`; neighbours intact; `undo_titles=["Plugin command #1"]` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.vZvD` | 0 | same values; `command|ok|calc-getaddress` |

Negative control on the promoted guard `/tmp/ph-promoted-guard.oxt` (`/tmp/ph-engine/runs/25.8.7.3.Wzv1`) exits 1
with `command|error|calc-getaddress|TypeError: not a function`, so the gate measures the new code rather than a
vacuous pass. Regression: `tests/test_calc_range_read.py` on the candidate (`/tmp/ph-engine/runs/25.8.7.3.8Bak`)
still PASSes. Candidate is **not promoted**; `dist/` stays the promoted guard `73e56d7c…`, nothing committed.

**Limits — not claimed.** The live gate proves xlA1 with no `External` and no `RelativeTo`; the xlR1C1 branch,
`External` and `RelativeTo` are refused and only unit-gated. `ApiRange.Select` is deferred (zero calc callers); the
real `Select` cluster is Writer `ApiParagraph`/content-control and is the next evidence-backed slice.

## Slice 31: Writer `ApiParagraph.Select` (2026-12-05)

The queue head after slice 30 was candidate **F** (`ApiRange.Search` + `ApiRange.Select`), but re-measuring the
pinned marketplace corpus (`/tmp/onlyoffice-marketplace-research/sdkjs-plugins/content`) split it again: the eight
`.Select()` call sites are all Writer `ApiParagraph`/content-control selections — `ai` (`helpers.js:190,236,256,896`),
`mendeley` (`citation-doc-service.js:98,237,669`) and `zotero` (`citation-doc-service.js:1133`) — and only
`originality`'s `text-selector.js:71` is `Search()[0].Select()`. So slice 31 became the member that *is* called by
five of those sites, `ApiParagraph.Select()`, and `ApiRange`/content-control `Select` were deferred. Calc
`ApiRange.Select` still has zero real callers (established in slice 30).

Upstream `ApiParagraph.Select` (`/tmp/sdkjs2/word/apiBuilder.js:12847`) is
`logicDocument.RemoveSelection(); this.Paragraph.SelectAll(); this.Paragraph.Document_SetThisElementCurrent();
return true;` — a **selection move, not an edit**. It is mapped to one new native op, `writer.selectParagraph(index)`
(`src/api_bridge.cxx:1255-1276`), which resolves the paragraph through the existing `writerParagraphs()` body
enumeration and calls `XSelectionSupplier.select(paragraphRange)` on the view controller; the shim
(`extension/js/api_shim.js:430-443`) validates zero arguments and refuses a detached paragraph with `TypeError`
**before** any native call, then returns `true`. The op opens **no Undo context**, so `Select()` contributes
**zero** Undo actions; the empty command context from `CommandEngine::run` is dropped. Writer-only — a Calc session
is refused with `paragraph selection is Writer-only`.

**Implementation.**

- `src/api_bridge.cxx:1255-1276` — new `writer.selectParagraph`: arity/type guard
  (`selectParagraph needs one paragraph index`), Calc refusal, `paragraphIndexArg` + `writerParagraphs()` resolution,
  `XSelectionSupplier.select(Any(paragraph))`, returns `"true"`.
- `extension/js/api_shim.js:430-443` — `ApiParagraph.prototype.Select()`: zero-arg arity `TypeError`; detached
  `TypeError` (`Select: a detached paragraph cannot be selected`); else `call("writer.selectParagraph",[this._index])`.
- `tests/test_api_shim.js` — one native `writer.selectParagraph` call with `[1]` for a live paragraph; arity
  `TypeError`; detached `TypeError` with **zero** native calls.
- `tests/plugins/paragraph-select/` + `tests/test_paragraph_select.py` — live Writer gate. The in-command body runs
  `GetElement(1).Select()===true`, reads `GetCurrentParagraph().GetText()==="BRAVO"`, then appends `PASSED` to the
  last paragraph as the single edit.

**Contract recorded.** `MLR-44` (`docs/adr/ADR-003-mapped-limited-rules.md`) states the selection-move mapping, the
shared `writerParagraphs()` indexing, the zero-Undo property, and the Writer-only limit, and explicitly defers
`ApiRange.Select` (needs a native `writer.search`) and the content-control `Select` members (need an
`ApiContentControl` object model). Row `M0085 Select` is **narrowed** from
`cell;form;pdf;plugin;slide;word`/TODO to `word`/`MAPPED-LIMITED`/**MLR-44**/`ApiParagraph`; the Calc/slide/pdf
`Select` rows remain `TODO`.

**Evidence.** Unit: `node tests/test_api_shim.js` → PASS; `node tests/test_runtime.js` → PASS;
`python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=61 TODO=2041`; usage-weighted recomputed fresh
**443/1142 = 38.8 %** (was 435/1142 = 38.1 %). Because the change touches `src/`, this slice rebuilt
(`bash scripts/build.sh`, new native op compiled) and repacked (`scripts/pack.sh`). Live, hooks-off, in-command
assertions on a real Writer document, candidate `/tmp/ph-candidate-slice31.oxt` sha256
`86c124c8baf5968b88d1515a410f9d4294a13f8fd0ce67042005324f10bb9f1a`:

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.zBL4` | 0 | `selection="BRAVO"`; paragraphs `ALPHA`/`BRAVO`/`CHARLIEPASSED`; `undoTitles=1`; `command|ok|paragraph-select` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.EMNU` | 0 | same values; `command|ok|paragraph-select` |

Negative control on the promoted guard `/tmp/ph-promoted-guard.oxt` (`/tmp/ph-engine/runs/25.8.7.3.LRWo`) exits 1
with `command|error|paragraph-select|TypeError: not a function`, so the gate measures the new code rather than a
vacuous pass. Regression: `paragraph-props` on the candidate (`/tmp/ph-engine/runs/25.8.7.3.tgIc`) still PASSes
(`body=FirstPASSED`, `ParaAdjust=CENTER`, `undoTitles=1`, `restored=true`). Candidate is **not promoted**; `dist/`
stays the promoted guard `73e56d7c…`, nothing committed.

**Harness notes (honest).** Three bugs were fixed while building the live gate: (1) `setString("A\nB\nC")` creates
**line** breaks, not paragraphs — real paragraph breaks need
`insertControlCharacter(cursor, PARAGRAPH_BREAK, False)`; (2) this pyuno build has no `uno.text…` module and no
`uno.UnoRuntime`; (3) Writer's view selection is `com.sun.star.text.TextRanges` (an `XIndexAccess` of `XTextRange`),
**not** a single `XTextRange` — read it via `getSelection().queryInterface(XIndexAccess).getByIndex(0)
.queryInterface(XTextRange).getString()`. Failed run dirs from those iterations are not product evidence.

**Limits — not claimed.** The live gate proves the Writer `ApiParagraph.Select()` selection move (selection reads
`BRAVO`, exactly one Undo for the marker edit). `ApiRange.Select` and the content-control `Select` members are
deferred and remain `TODO`; `originality`'s `Search()[0].Select()` is **not** claimed until a native `writer.search`
op exists.

## Slice 32: Writer `ApiParagraph.Delete` (2026-12-05)

Queue head after slice 31. Upstream `ApiParagraph.prototype.Delete` (`/tmp/sdkjs2/word/apiBuilder.js:11397`)
takes the paragraph's index in its parent, returns `false` when it has no parent (`-1`), and otherwise calls
`docContent.Remove_FromContent(posInParent, 1, true)`. The corpus really uses it in Writer: zotero's
`citation-doc-service.js:445` (`paragraph.Delete()` when a link is stale) and `:498` (`removeTransferHeader`
deleting marker/instruction paragraphs top-down from `header.length - 1`).

**The primitive was measured before it was mapped.** A probe on the 25.8.7.3 prebuilt showed that
`XText::removeTextContent(paragraphRange)` removes the paragraph **and its paragraph mark** —
`ALPHA/BRAVO/CHARLIE` → `ALPHA/CHARLIE`, body `"ALPHA\nCHARLIE"` — records exactly **one** Undo action titled
`Delete Paragraphs`, and one Undo restores the paragraph in place. Two edge cases fixed the contract: deleting the
**only** paragraph is a silent no-op, and a **stale** paragraph range silently deletes a *different* paragraph.

**Implementation.**

- `src/api_bridge.cxx:846-860` — `deleteParagraph(args)`: exactly one Number arg (`deleteParagraph needs a
  paragraph index`), re-enumerate `writerParagraphs()`, return `false` when only one paragraph remains, resolve
  the target by **live index** (never a cached range), then `writerBody()->removeTextContent(
  Reference<css::text::XTextContent>(range, UNO_QUERY_THROW))`. Added `#include
  <com/sun/star/text/XTextContent.hpp>` (`:74`). It opens **no** Undo context — `removeTextContent` joins the one
  `CommandEngine::run` context, so a `callCommand` stays one Undo action.
- `src/api_bridge.cxx:1401-1408` — dispatch branch beside `writer.removeChild`: refuses a Calc session with
  `paragraph deletion is Writer-only`, returns `"true"`/`"false"`.
- `extension/js/api_shim.js:494-510` — `ApiParagraph.prototype.Delete()`: zero-arg arity `TypeError`; a detached
  paragraph returns `true` once (tracked by a `deletedDetached` WeakSet, `:251`) then `false`, with **zero** native
  calls; a live paragraph returns `call("writer.deleteParagraph", [this._index]) === true`.
- `tests/test_api_shim.js:745-760` — one `writer.deleteParagraph [1]` call; arity `TypeError` with zero native
  calls; detached true-then-false with zero native calls.
- `tests/plugins/paragraph-delete/` + `tests/test_paragraph_delete.py` — live Writer gate.

**Contract recorded.** `MLR-45` (`docs/adr/ADR-003-mapped-limited-rules.md`) states the mark-removing mapping, the
mandatory per-call index re-resolution (stale-range hazard), the **only-paragraph `false`** value difference
enumerated explicitly, the single-Undo property, the Writer-only limit, and the detached true-then-false
behaviour. Row `M0084 Delete` is **narrowed** from `cell;pdf;slide;word`/TODO to
`word`/`MAPPED-LIMITED`/**MLR-45**/`ApiParagraph`; `apiRange.Delete` (zotero's `margin.Delete()`) needs the same
range-identity model as `Search` and stays `TODO`, as do the `cell`/`pdf`/`slide` `Delete` members.

**Evidence.** Unit: `node tests/test_api_shim.js` → PASS; `node tests/test_runtime.js` → PASS;
`python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=62 TODO=2040`; usage-weighted recomputed fresh
**450/1142 = 39.4 %** (was 443/1142 = 38.8 %). Because the change touches `src/`, this slice rebuilt
(`bash scripts/build.sh`) and repacked (`scripts/pack.sh`). Live, hooks-off, in-command assertions on a real
Writer document, candidate `/tmp/ph-candidate-slice32.oxt` sha256
`febbe5ed95468c05633978ed46b6f6d22c301df6d0f2a59978f88211fa44fc86`:

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.pdel2.e9Jx` | 0 | seed `ALPHA/BRAVO/CHARLIE`; after deletes `ALPHAPASSED`; `undoTitles=["Plugin command #1"]`; `undo.undo()` restores `ALPHA/BRAVO/CHARLIE`; `command|ok|paragraph-delete` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.pdel2.3119732` | 0 | identical result: seed `ALPHA/BRAVO/CHARLIE`; after deletes `ALPHAPASSED`; `undoTitles=["Plugin command #1"]`; `undo.undo()` restores all three; `paragraph_delete: PASS` |

The fixture proves index re-resolution directly: it deletes the **middle** paragraph, re-reads the list
(`ALPHA/CHARLIE`), then deletes index 1 again (`CHARLIE`) — a cached range would have deleted the wrong
paragraph — and finally requires `Delete()` of the only remaining paragraph to return `false` without editing it.
Negative control on the promoted guard `/tmp/ph-promoted-guard.oxt`
(`/tmp/ph-engine/runs/25.8.7.3.pdelneg.dQJT`) exits 1 with
`command|error|paragraph-delete|TypeError: not a function`, so the gate measures the new code rather than a
vacuous pass. Candidate is **not promoted**; `dist/` stays the promoted guard `73e56d7c…`, nothing committed.

**Harness note (honest).** The raw op alone records the Undo title `Delete Paragraphs`; inside a `callCommand` it
joins the host's context, so the observed title is `Plugin command #N`. The gate therefore asserts exactly one
action whose title starts with `Plugin command #` (a second action would prove a stray context), not the raw title.

**Limits — not claimed.** The live gate is measured on **both 25.8.7.3 and 25.2.3.2**; it does not cover any
other release. `ApiRange.Delete` and the `cell`/`pdf`/`slide` `Delete` members are deferred and remain `TODO`.
Tracked-changes deletion is not implemented (this host has no track-revisions state; a shim that silently produced
an untracked delete would be a lie), so that branch is not claimed.

## Slice 33: Writer `ApiDocument.Push` (2026-12-05)

Queue head after slice 32. Upstream `ApiDocumentContent.prototype.Push`
(`/tmp/sdkjs2/word/apiBuilder.js:6773`) appends a detached block element to the document and answers `true`; a
non-paragraph or a paragraph already in the document (`IsUseInDocument`) answers `false`, and it does not throw
on arity. The corpus really uses it in Writer: `cvbuilder/scripts/index.js` (~lines 430–462) builds a detached
`ApiParagraph`, applies `SetJc`/`SetSpacingAfter`/`SetSpacingBefore` **on that detached paragraph**, then calls
`oDocument.Push(oParagraph)`; curly's `bundle/addin.js` (~865) also uses `doc.Push(p)`.

**The write set reuses existing primitives.** No new document model was introduced: the new native op
`writer.appendParagraph(segments, paraProps)` reuses `insertSegmentsAt` (two-pass text-then-character-properties)
and `applyParagraphProperties`, and shares the one `CommandEngine::run` Undo context, so a `callCommand` stays
one Undo action.

**Implementation.**

- `src/api_bridge.cxx:873-917` — `appendParagraph(args)`: exactly `[segments, paraProps|null]`
  (`appendParagraph needs (segments, paraProps)`, `... paragraph properties must be an object or null`). It
  inserts one `insertControlCharacter(PARAGRAPH_BREAK, false)` at `writerBody()->getEnd()`, re-resolves the new
  last paragraph from `writerParagraphs()`, applies `applyParagraphProperties` **first** (while the paragraph is
  still empty) then `insertSegmentsAt` from the paragraph start when segments are non-empty. Added
  `#include <com/sun/star/text/ControlCharacter.hpp>` (`:51`). Inventory comment at `:27`.
- `src/api_bridge.cxx:1465-1474` — dispatch branch beside `writer.deleteParagraph`: refuses a Calc session with
  `paragraph push is Writer-only`, else calls `appendParagraph(...)` and returns `"true"`.
- `extension/js/api_shim.js:254-268` — a `detachedParaPrs` WeakMap + `detachedParaPr()` helper (creates/caches
  `new ApiParaPr({})` on first use) and a `pushedDetached` WeakSet. `:398-408` `GetParaPr()` returns the cached
  detached `ApiParaPr`; `:427-443` the six direct `ApiParagraph` setters record into it for a detached paragraph
  (the old `detached paragraph formatting is not supported` throw is removed). `:663-693`
  `ApiDocument.prototype.Push(element)`: arity `TypeError: Push: expected one paragraph`; a non-detached receiver
  `TypeError: Push: expected a detached paragraph` with **zero** native calls; a repeat Push `false` with zero
  calls; otherwise one `call("writer.appendParagraph", [segments, paraProps])` and `true`.
- `tests/test_api_shim.js:451-498` — one `writer.appendParagraph` call carrying the exact `[{text,props}]`
  segments and `null` props, then styled props `{jc,spacingAfter}`, a repeat `false` with zero calls, an empty
  `[[],null]` push, and the refusal `TypeError`s with zero calls.
- `tests/plugins/paragraph-push/` + `tests/test_paragraph_push.py` — live Writer gate.

**Contract recorded.** `MLR-46` (`docs/adr/ADR-003-mapped-limited-rules.md`) states the body-end append
(including after a trailing table), the run character properties, the detached ParaPr carry (six MLR-42
properties), the one-Undo property, the repeat-`false` (`IsUseInDocument`), the `TypeError` receiver refusals,
and the Writer-only `paragraph push is Writer-only`. It also notes that it **lifts** MLR-42's old detached-format
refusal. Row `M0012 Push` is **narrowed** from `cell;pdf;plugin;slide;word`/TODO to
`word`/`MAPPED-LIMITED`/**MLR-46**/`ApiDocument`; `SCOPED_MLRS` gains `MLR-46`. **Not covered:** `ApiParagraph.Push(run)`
(termef), an `ApiDocumentContent` receiver, `ApiTable`/`ApiBlockLvlSdt`/`ApiInlineLvlSdt` Push, and the
`cell`/`pdf`/`slide` Push members (all remain `TODO`).

**Evidence.** Unit: `node tests/test_api_shim.js` → PASS; `python3 tests/check_coverage.py` →
`PASS; DONE=19 MAPPED-LIMITED=63 TODO=2039`; usage-weighted recomputed fresh **457/1142 = 40.0 %** (was
450/1142 = 39.4 %). Because the change touches `src/`, this slice rebuilt (`bash scripts/build.sh`) and repacked
(`scripts/pack.sh`). Live, hooks-off, in-command assertions on a real Writer document, candidate
`/tmp/ph-candidate-slice33.oxt` sha256
`ab958dc8833195e31c37ea9c698d11fef783ea3490ed85a9ea02465a3621e202`:

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.HTep` | 0 | seed `["ALPHA"]`; after push `["ALPHA","BRAVOCHARLIEPASSED",""]`; pushed portions `[("BRAVO",150.0),("CHARLIEPASSED",100.0)]`; `ParaAdjust=3`, `ParaBottomMargin=423`; `undoTitles=["Plugin command #1"]`; `undo.undo()` restores `["ALPHA"]`; `command|ok|paragraph-push` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.bVhc` | 0 | identical result: `["ALPHA","BRAVOCHARLIEPASSED",""]`, same portions/formatting, exactly one Undo `Plugin command #1`, one Undo restores `["ALPHA"]`; `paragraph_push: PASS` |

The fixture proves the contract in one command: it pushes a bold run `BRAVO` + plain `CHARLIE` with
`SetJc("center")`/`SetSpacingAfter(240)` set **before** the Push, reads the paragraph list and `GetParaPr()` back
(`jc==="center"`, `spacingAfter===240`), proves a repeat Push returns `false` without growing the body, pushes an
empty paragraph (body grows by one, empty), and requires five `TypeError` refusals that never reach the document;
then it appends `PASSED` as the single observable edit. Negative control against the promoted guard
`73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.CV70`) exits 1 with
`command|error|paragraph-push|TypeError: not a function`, so the gate measures the new code rather than a vacuous
pass. Candidate is **not** promoted; `dist/` stays `73e56d7c…`, nothing committed.

**Native probes (measured before the mapping, 25.8.7.3).** Three standalone UNO probes fixed the contract before
the code was written: `/tmp/ph-engine/runs/probe33.5JnT` — a `PARAGRAPH_BREAK` at `body.getEnd()` creates exactly
one new empty body paragraph and the raw break's Undo title is `New Paragraph`, and the two-pass insert reproduces
`BRAVO` `CharWeight` 150 / `CHARLIE` 100; `/tmp/ph-engine/runs/probe33.Tycf` — with a trailing table
(paragraph/table/paragraph) the body-end break appends the new paragraph at the **very end**; and
`/tmp/ph-engine/runs/probe33.XrYb` — the whole sequence inside one `enterUndoContext("Plugin command #1")` records
**exactly one** Undo title, `ParaAdjust=3`, `ParaBottomMargin=423`, and one `undo()` restores `['ALPHA']`. The
live gate above then re-confirmed the same behaviour end-to-end on both releases.

**Limits — not claimed.** The live gate is measured on **both 25.8.7.3 and 25.2.3.2**; it does not cover any
other release. Only the Writer `ApiDocument` receiver is modelled. Detached ParaPr carry covers only the six
MLR-42 properties, not borders/shading/tabs/outline/numbering. `ApiParagraph.Push(run)`, `ApiDocumentContent`,
table/sdt Push, and the `cell`/`pdf`/`slide` Push members are deferred and remain `TODO`.

## Slice 34: Writer `ApiTextPr` character properties (2026-12-05)

Queue item 71. Upstream `ApiTextPr` carries five more character properties than the six the shim modelled:
`SetStrikeout`/`SetDoubleStrikeout`/`SetCaps`/`SetSmallCaps`/`SetSpacing` plus their five getters
(`/tmp/sdkjs2/word/apiBuilder.js:17573,17952,17980,18009,17919`). The non-vendor corpus really reaches them in
Writer: `texthighlighter/scripts/code.js:167` (`SetStrikeout(true)`), `styletemplates/scripts/code.js:319-323`
(`SetStrikeout/SetCaps/SetSmallCaps/SetSpacing`), `ai/scripts/helpers/helpers.js:1075` (`range.SetStrikeout`),
and `marinamoji/scripts/kaeriten.js:550` (`gr.SetSpacing`). Before this slice each threw
`TypeError: not a function`.

**No new model.** The slice extends the two existing tables in `src/api_bridge.cxx`: `applyTextProperties` and
`readTextProperty`. `writer.setTextPr`/`writer.getTextPr` keep their shape, so `ApiRun`, the live child run,
`ApiParagraph.GetTextPr()`, and `ApiTextRange.GetTextPr()/SetTextPr()` inherit the five setters/getters with no
new code.

**Implementation.**

- `src/api_bridge.cxx` — `applyTextProperties` gains `strikeout`/`doubleStrikeout` (boolean ->
  `CharStrikeout` `SINGLE`=1 / `DOUBLE`=2 / `NONE`=0), `caps`/`smallCaps` (boolean -> `CharCaseMap`
  `UPPERCASE`=1 / `SMALLCAPS`=4 / `NONE`=0), and `spacing` (number of TWIPS -> `CharKerning` =
  `round(twips * 2540 / 1440)`; `null` -> 0), each refusing a wrong JSON kind with a `std::runtime_error` and
  keeping `unknown text property: <key>`. `readTextProperty` gains the five matching reads (booleans `true` only
  for the non-NONE value; `spacing` back in TWIPS via `round(kerning / (2540/1440))`), all honouring the
  existing `AMBIGUOUS_VALUE` -> `null` mixed convention. Added `#include <com/sun/star/awt/FontStrikeout.hpp>`
  and `<com/sun/star/style/CaseMap.hpp>`; `kHundredthMillimetersPerTwip` moved above `applyTextProperties` so
  both functions share it. Inventory comment at the top updated (`writer.getTextPr`/`writer.setTextPr`), no new
  op.
- `extension/js/api_shim.js` — `SetStrikeout`/`SetDoubleStrikeout`/`SetCaps`/`SetSmallCaps` (exactly one
  boolean, else `TypeError`, returning `this`) and `SetSpacing` (exactly one finite number or `null`, else
  `TypeError`, returning `this`, storing the TWIPS value verbatim). Five getters registered through the existing
  `textPrGetter(name, key, type, fallback, allowNull)`; `GetSpacing` passes `allowNull` so a detached
  `SetSpacing(null)` and a mixed native snapshot both read `null` rather than being coerced to `0`. File-header
  op comment updated. `SetHighlight`/`GetHighlight` deliberately **not** added.
- `tests/test_api_shim.js` — one detached `ApiTextPr` with all five setters issues exactly **one**
  `writer.setTextPr` call carrying `{strikeout:true,doubleStrikeout:true,caps:true,smallCaps:true,spacing:240}`;
  `SetSpacing(null)` reads back `null`; nine bad-arity/type calls each throw a `TypeError` with **zero** native
  calls; unset detached reads are `false`/`false`/`false`/`false`/`0`; a live snapshot with `strikeout:null` and
  `spacing:null` reads `null` (not `false`/`0`) while a concrete property stays concrete.
- `tests/plugins/text-pr-extra/` + `tests/test_text_pr_extra.py` — live Writer gate, hooks-off, every assertion
  inside the single `Asc.plugin.callCommand(function () {...}, false, false)`. Unique GUID
  `asc.{7C1A2E4B-0000-4000-8000-000000000047}`.

**Contract recorded.** `MLR-47` (`docs/adr/ADR-003-mapped-limited-rules.md`, immediately before
"Differences that are NOT acceptable") states Writer only; per-run character formatting, not the paragraph mark;
the property conversions (`strikeout`/`doubleStrikeout` -> `CharStrikeout`, `caps`/`smallCaps` -> `CharCaseMap`,
`spacing` twips -> 1/100 mm); mixed selections read `null`; exactly one Undo per `callCommand`; and that
`SetHighlight` is **NOT** covered. It also enumerates the mapped limitation that `CharStrikeout`/`CharCaseMap`
are single UNO properties, so setting both members of a pair leaves only the last write. All **ten** name-keyed
rows are narrowed (not seven — the plan's "7 members" counted distinct name pairs) to
`word`/`MAPPED-LIMITED`/MLR-47/`ApiTextPr`: `SetStrikeout` M0210, `GetStrikeout` M0495, `SetDoubleStrikeout`
M0154, `GetDoubleStrikeout` M0578, `SetCaps` M0115, `GetCaps` M0577, `SetSmallCaps` M0232, `GetSmallCaps` M0583,
`SetSpacing` M0226, `GetSpacing` M0584. `SCOPED_MLRS` gains `MLR-47` (`tests/check_coverage.py`).

**Evidence.** Unit: `node tests/test_api_shim.js` → `test_api_shim: PASS`; `node tests/test_runtime.js` → PASS;
`python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=73 TODO=2029`; usage-weighted recomputed fresh
**470/1142 = 41.2 %** (was 457/1142 = 40.0 %). `bash scripts/run_stage_tests.sh` →
`RESULT: PASS (no failures)`. `bash scripts/build.sh` (`PH_TEST_HOOKS=OFF`) rebuilt `pluginhost.so`; `scripts/pack.sh`
produced the candidate `/tmp/ph-candidate-slice34.oxt` sha256
`053efeea6015495e8ce45002c8dad70891a177dfe39fe82a41254334e402398a`. `dist/` was then restored to the promoted
guard and re-verified at `73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f`.

Live, hooks-off, in-command assertions on a real Writer document (seed `ALPHA` / `BRAVO`, `BRAVO` selected; the
plugin applies all five properties through `Api.CreateTextPr()` + `range.SetTextPr(...)`, reads them back, then
appends `PASSED`):

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.DfmC` | 0 | `after=["ALPHA","BRAVOPASSED"]`; `BRAVO` portion `CharStrikeout=1`, `CharCaseMap=4`, `CharKerning=423`, `CharWeight=100.0`; `ALPHA` all `0`; `undoTitles=["Plugin command #1"]`; one `undo.undo()` restores `["ALPHA","BRAVO"]` with `CharStrikeout/CharCaseMap/CharKerning` back to `0`; `text_pr_extra: PASS` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.ogL0` | 0 | identical observed values (`CharStrikeout=1`, `CharCaseMap=4`, `CharKerning=423`, one Undo `Plugin command #1`, restored `["ALPHA","BRAVO"]`); `text_pr_extra: PASS` |

Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.4Jkq`) exits **1** with
`command|error|text-pr-extra|TypeError: not a function`, so the gate measures the new code rather than a vacuous
pass. Regression `tests/test_text_pr_read.py` on the candidate (`/tmp/ph-engine/runs/25.8.7.3.mcrS`) still
PASSes (`body="ABCDPASSED"`, portions `AB` 100/12 and `CDPASSED` 150/20, one Undo). A first 25.2.3.2 attempt
(`/tmp/ph-engine/runs/25.2.3.2.ZETA`) timed out at startup (status `124`, no test output) and was re-run on a
fresh port to `25.2.3.2.ogL0`. Candidate is **not** promoted; nothing committed.

**Limits — not claimed.** Writer only, both prebuilt releases 25.8.7.3 and 25.2.3.2 and no other. `SetSpacing`
covers the twips -> 1/100 mm conversion but not tab-stop or paragraph-line spacing. `CharStrikeout` and
`CharCaseMap` are single UNO properties, so `strikeout`+`doubleStrikeout` and `caps`+`smallCaps` on the same
range collapse to the last write (recorded in MLR-47). `SetHighlight`/`GetHighlight` is **not** implemented and
remains `TODO`; the `cell`/`pdf`/`slide` editors and a Calc text-character model are not claimed.

## Slice 35: Writer paragraph-flow properties (2026-12-05)

**Shipped.** `ApiParaPr` now owns the four real-plugin paragraph-flow members — `SetSpacingLine` (+ the
`GetSpacingLineValue`/`GetSpacingLineRule` getter pair), `SetKeepNext`/`GetKeepNext`, `SetKeepLines`/`GetKeepLines`,
and `SetOutlineLvl`/`GetOutlineLvl` — and the direct `ApiParagraph` pass-throughs route through the same detached
`ApiParaPr` that `Push` already carries. Measured on LibreOffice 25.8.7.3 with ODF as the unit oracle (three
inherited-plan guesses were wrong):

| ONLYOFFICE member | UNO owner | Conversion |
| --- | --- | --- |
| `SetSpacingLine(n,"auto")` | `ParaLineSpacing` | `Mode=PROP(0)`, `Height=round(n*100/240)` **percent** (`100`=1 line) |
| `SetSpacingLine(n,"atLeast")` | `ParaLineSpacing` | `Mode=MINIMUM(1)`, `Height=round(twips*2540/1440)` **1/100 mm** (not twips) |
| `SetSpacingLine(n,"exact")` | `ParaLineSpacing` | `Mode=FIX(3)`, same 1/100 mm conversion |
| `SetKeepNext(b)` | `ParaKeepTogether` | direct |
| `SetKeepLines(b)` | **`ParaSplit` inverted** | `true` -> `ParaSplit=false` |
| `SetOutlineLvl(n)` | **`OutlineLevel`** (`ParaOutlineLevel` does **not** exist) | identity `1..9`; `null`->`0` |

UNO does **not** reject `LineSpacing.Height<=0` or `OutlineLevel` outside `1..9`, so the shim clamps (height) and
refuses (outline level) rather than writing an invalid document value.

**Files.** `src/api_bridge.cxx` — conversions in `applyParagraphProperties` + readback in `getParaPropsJson`, riding
the existing `writer.setParaProps`/`writer.getParaProps` ops; `kParaFlowKeys` routes the five flow keys past the
twips-distance loop that would otherwise reject them as unknown. `extension/js/api_shim.js` — the setters/getters on
`ApiParaPr` plus the `ApiParagraph` pass-through. `tests/test_api_shim.js` — detached round-trips, `TypeError` cases
with **zero** native calls, and live per-setter call shapes. `tests/plugins/para-flow/` + `tests/test_para_flow.py`
— live Writer gate, hooks-off, all assertions inside one `callCommand(..., false, false)`, unique GUID
`asc.{7C1A2E4B-0000-4000-8000-000000000049}`. Nine name-keyed rows narrowed
(`M0159`,`M0281`,`M0301`,`M0440`,`M0441`,`M0731`,`M0732`,`M1524`,`M1525`) to `word`/`MAPPED-LIMITED`/MLR-48/
`ApiParaPr`; `SCOPED_MLRS["MLR-48"]={"word"}`. **MLR-48** records the contract and the inverted-`ParaSplit`
mapped limitation.

**Evidence.** `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=82 TODO=2020`; usage-weighted
recomputed fresh **478/1142 = 41.9 %** (was 470/1142 = 41.2 %); 83 usage names covered, 451 uncovered (of 534).
`node tests/test_api_shim.js` → `test_api_shim: PASS`; `node tests/test_runtime.js` → PASS;
`bash scripts/run_stage_tests.sh` → `RESULT: PASS (no failures)`; `bash scripts/build.sh` rebuilt `pluginhost.so`
and `component_getFactory` is exported. Candidate `/tmp/ph-candidate-slice35.oxt` sha256
`87bd9bc9602be6a0ea8a9d153786ba7a8c38e5aac1ac68c8c2f68b2631fa3b0c`. `dist/` was then restored to the promoted guard
and re-verified at `73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f`.

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.iGj6` | 0 | `body="FirstPASSED"`; `ParaLineSpacing=[3,635]`; `ParaKeepTogether=true`; `ParaSplit=false`; `OutlineLevel=2`; one Undo; `undo()` restores `{0,100}/false/true/0`; `para_flow: PASS` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.lhdp` | 0 | identical observed values; `para_flow: PASS` |

Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.q3u1`) exits **1** with
`command|error|para-flow|TypeError: not a function`, so the gate is non-vacuous. Regression
`tests/test_paragraph_props.py` on the candidate (`/tmp/ph-engine/runs/25.8.7.3.OsFd`) still PASSes.

**Defect the live gate caught (and the unit test could not).** The first live attempt failed with
`TypeError: unknown paragraph property: spacingLineRule` because the generic twips loop threw on the new keys before
the dedicated flow handler ran. `tests/test_api_shim.js` stubs `call`, so it structurally cannot observe a
native-side key rejection — the live gate is the authority for the key set. Fixed with the `kParaFlowKeys` route;
both releases then passed.

**Limits — not claimed.** Writer only, both prebuilt releases 25.8.7.3 and 25.2.3.2 and no other. A
`spacingLine` write requires both `spacingLineValue` and `spacingLineRule` (the shim always sends them together).
`AddLineBreak`/`AddTabStop`, `ApiRange`/`Search` identity, and the `cell`/`pdf`/`slide` paragraph-flow members
remain `TODO`. Candidate is **not** promoted; nothing committed.

## Slice 36: `ApiStyle` named paragraph/character catalogue (2026-12-05)

**What was built.** A minimal `ApiStyle` handle over Writer's document-global named styles.
`ApiDocument.GetStyle(name)` answers a handle or `null`; `CreateStyle(name, type)` creates an idempotent
style in `ParagraphStyles` (`"paragraph"`) or `CharacterStyles` (`"run"`); `ApiStyle.GetName()`/`GetType()`
report the family the style actually lives in; `GetTextPr()`/`GetParaPr()` return **write-through** property
bags (setting a property edits the style itself, which is what the real styletemplates plugin does), and
`SetTextPr`/`SetParaPr` write one bag; `SetBasedOn(parent)` maps to `XStyle::setParentStyle` and returns
`false` without a native write for a non-style or a different family.

Native side: five new `writer.*` ops (`getStyle`, `createStyle`, `setStyleBasedOn`, `getStyleProps`,
`setStyleProps`) reuse the existing character/paragraph property converters rather than adding a third table.
`applyTextProperties` and `getTextPrJson` were split so their bodies are shared (`applyTextPropertySet`,
`getTextPrJsonFromSet`). Creation goes through the **document's** `XMultiServiceFactory`; the global
ServiceManager returns an empty reference for `com.sun.star.style.ParagraphStyle` (measured).

**Real defect found while wiring it.** The shim's Pr objects are normally local bags; the real
styletemplates plugin mutates the object returned by `GetTextPr()`/`GetParaPr()` and never calls a
style-level setter, so a snapshot-only implementation would have silently dropped every formatting write.
The live gate is what forced the write-through contract.

**Builds and gates**

| Gate | Command | Result |
| --- | --- | --- |
| Native build | `bash scripts/build.sh` | `Built …/build/bin/pluginhost.so`; `component_getFactory` exported |
| Coverage | `python3 tests/check_coverage.py` | `PASS; DONE=19 MAPPED-LIMITED=85 TODO=2017` |
| Shim unit | `node tests/test_api_shim.js` | PASS |
| Runtime unit | `node tests/test_runtime.js` | PASS |
| Static stage gate | `bash scripts/run_stage_tests.sh` | `RESULT: PASS (no failures)` |
| Usage-weighted coverage | `docs/API_USAGE.csv` x `plugin_count` | **488/1142 = 42.7 %** (was 478/1142 = 41.9 %); 86 covered names, 448 uncovered of 534 |

**Live, hooks-off, in-command assertions** (seed `First`; plugin creates `Heading 1` idempotently, creates
`CV Heading` (paragraph) and `CV Run` (run), sets bold/color/size and center/keep-next through the style's own
Pr objects, bases `CV Heading` on `Heading 1`, reads them back, appends `PASSED`):

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.to5Y` | 0 | `body="FirstPASSED"`; `CharWeight=150.0`; `CharHeight=20.0`; `CharColor=#0A141E`; `ParaAdjust=CENTER(3)`; `ParaKeepTogether=true`; `ParentStyle="Heading 1"`; `CV Run` in `CharacterStyles` only; one Undo; `undo()` removes both styles and the marker; `style_catalog: PASS` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.yS2n` | 0 | identical observed values; `style_catalog: PASS` |

One 25.2 attempt (`/tmp/ph-engine/runs/25.2.3.2.fRz6`) timed out before the office started (no `host.log`,
no `soffice`); it was retried on a fresh port and PASSed. It is a provisioning timeout, not a product failure.

Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.wAN4`) exits **1**
with `command|error|style-catalog|TypeError: not a function`. Regression
`tests/test_paragraph_props.py` on the candidate (`/tmp/ph-engine/runs/25.8.7.3.Ak6Y`) still PASSes.

**Artifact.** Candidate `/tmp/ph-candidate-slice36.oxt` sha256
`f7b6be8208e52ffb47c25e03cdc9bb96bac2510cc30dee3e1c68ce3d12f3df57`. `dist/` is restored and re-verified at
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted); nothing committed.

**Limits — not claimed.** Writer only, both prebuilt releases. Table/numbering/page/frame/cell style families,
`SetName` (renaming), style-linked updates, default-style accessors and conditional table styles are **not**
implemented. `GetName`/`GetType` are unit-gated only. Completing `ApiStyle` does not by itself certify the whole
`styletemplates` plugin: its export/import formats and the remaining document surface are separate work.

## Slice 37: `ApiColor` value object (2026-12-05)

`ApiColor` is a pure value object (one `[r,g,b]` triple, no document state), matching upstream
`word/apiBuilder.js`. Factories `Api.HexColor(hex)` (strips an optional `#`; unparsable → black),
`Api.RGB(r,g,b)` (`& 0xFF` packing), `Api.AutoColor()`; methods `GetRGB()` (object `{r,g,b}`, **not** a
packed int — upstream `:25348`), `GetHex()` (`"#RRGGBB"`), `GetClassType()` → `"color"`,
`IsAutoColor()`, `IsThemeColor()` (always `false` — theme colours not modelled). `ApiTextPr.GetColor()`
returns `null` when unset/auto or a mixed selection; `ApiTextPr.SetColor` accepts **both** upstream forms:
the 9.1+ `SetColor(ApiColor | null)` and the legacy `SetColor(r, g, b[, isAuto])` (`isAuto === true`
clears). All forms collapse to one `[r,g,b]` triple or `null`. Native: one branch in `applyTextPropertySet` (
`src/api_bridge.cxx`) accepts a `null` colour and writes Writer's `COL_TRANSPARENT` (`-1`); everything else
reuses the existing `CharColor` converter. No new native operation, no colour registry. Rule **MLR-50**.

Live gate `tests/test_color_value.py` + `tests/plugins/color-value`: seed `ABCD`, select `CD`, and in one
`callCommand` build `Api.HexColor("#0A141E")`, assert `GetRGB` `{10,20,30}` / `GetHex` `"#0A141E"` and the
black fallback, apply it through `Api.CreateTextPr().SetColor(ApiColor)` + `range.SetTextPr`, read it back
with `GetColor()`, then append `PASSED`. The Python gate reads the real UNO `CharColor` from a cursor range.

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.2Tbc` | 0 | `body="ABCDPASSED"`; `CD_CharColor=#0A141E`; `AB_CharColor=-1` (untouched); one Undo; `undo()` restores `ABCD`; `color_value: PASS` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.WJbL` | 0 | identical observed values; `color_value: PASS` |

One 25.2 attempt (`/tmp/ph-engine/runs/25.2.3.2.kUdr`) timed out before the office started (no handshake);
retried on a fresh port and PASSed — a provisioning timeout, not a product failure.

Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.ByWw`) exits **1**
with `command|error|color-value|TypeError: not a function` (no `Api.HexColor`). Regression
`tests/test_text_pr_read.py` on the candidate (`/tmp/ph-engine/runs/25.8.7.3.mckh`) still PASSes.

**Artifact.** Candidate `/tmp/ph-candidate-slice37.oxt` sha256
`ef0c9a42dcf1c1c06469c50fe79c724c66c70e905b54c3bab3d965896fb79c73`. `dist/` restored and re-verified at
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted); nothing committed.

**Limits — not claimed.** Writer only, both prebuilt releases. Theme colours (`ThemeColor`, `IsThemeColor` is
always false), `RGBA`/`GetRGBA` (alpha), `CreateRGBColor`, per-cell character colour in Calc (the character-
property model is absent), and colour in slides/pdf are **not** implemented.

## Slice 38: `ApiParagraph` paragraph-wide character setters (2026-12-05)

Upstream defines eleven paragraph-wide character setters on `ApiParagraph` (`SetBold`, `SetItalic`,
`SetFontSize`, `SetFontFamily`, `SetColor`, `SetUnderline`, `SetStrikeout`, `SetDoubleStrikeout`,
`SetCaps`, `SetSmallCaps`, `SetSpacing`), each `SetApplyToAll(true); Add(new ParaTextPr({Prop}));
SetApplyToAll(false)` (`word/apiBuilder.js:11761-12061`); cvbuilder calls them heavily on detached
paragraphs before `Push`. This host adds all eleven, reusing `ApiTextPr.prototype[method]` as the
single validator. **Live** call → one native `writer.setParagraphTextPr({kind:"paragraph",index}, props)`
writing `Char*` on the paragraph's `XPropertySet` (every run AND the mark). **Detached** call → recorded
in a `detachedCharPrs` WeakMap and carried through the optional third `charProps` argument of
`writer.appendParagraph` (applied after the runs so paragraph keys override per-run keys, as upstream
does). No new native op; every write joins the command's one `Plugin command #N` Undo. Rule **MLR-51**.

Also implemented: **`ApiParagraph.SetTextPr(ApiTextPr)`** — the bulk form of the same native op
(`word/apiBuilder.js:12750`; used by `texthighlighter`/`textcleaner`). It returns **boolean** like upstream
(`false` for a wrong argument, never throws) rather than the setters' `TypeError`, and an empty Pr is a `true`
no-op with no native call. For a live paragraph it merges the Pr's keys into **one** `writer.setParagraphTextPr`
(no new native op); for a detached paragraph it records into `detachedCharPrs` so `Push` carries it as
`charProps`. A snapshot Pr from `GetTextPr()` round-trips current formatting; a snapshot `null` (meaning
*mixed*) is skipped, not treated as *clear*. Both behaviours are covered by MLR-51.

Live gate `tests/test_para_chars.py` + `tests/plugins/para-chars`: seed `ALPHA` (default) and `BRAVO`
(mixed: `BR` bold 20pt, `AVO` plain 12pt). In one `callCommand` the plugin sets
`SetBold(true).SetFontSize(20).SetColor(Api.RGB(10,20,30))` on the live `BRAVO`, reads back through
`GetTextPr()`, checks `ALPHA` untouched, pushes a detached paragraph carrying `SetBold(true).SetFontSize(20)`,
proves `SetBold("yes")` throws `TypeError`, then calls
`ALPHA.SetTextPr(Api.CreateTextPr().SetBold(true).SetItalic(true))` (must be `true`) and proves
`SetTextPr({})`/`SetTextPr()` return `false`, then appends `PASSED`. The Python gate reads real UNO
`CharWeight`/`CharHeight`/`CharColor`/**`CharPosture`** (a `com.sun.star.awt.FontSlant` enum, compared by name).

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.WhDc` | 0 | `after=["ALPHA","BRAVOPASSED","CHARLIE"]`; `BRAVOPASSED` one portion `150/20/660510(=0x0A141E)`/`NONE`; `ALPHA` `150/12/-1`/`ITALIC` (the `SetTextPr` proof); pushed `CHARLIE` `150/20/660510`; undo titles `["Plugin command #1"]`; one `undo()` restores `["ALPHA","BRAVO"]` with mixed `BR 150/20` + `AVO 100/12` and `ALPHA` back to `100`/`NONE`; `para_chars: PASS` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.2m3l` | 0 | identical observed values; `para_chars: PASS` |

Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.XE3R`) exits **1**
with `command|error|para-chars|TypeError: not a function` (no `ApiParagraph.SetBold`). Regressions on the
candidate: `tests/test_paragraph_push.py` (`/tmp/ph-engine/runs/25.8.7.3.RGDL`) and
`tests/test_text_pr_range.py` (`/tmp/ph-engine/runs/25.8.7.3.A3fD`) both PASS.

**Physical proof of "every run".** The seed `BRAVO` is genuinely mixed (`BR` 150/20, `AVO` 100/12). After the
paragraph-wide write both runs share `150/20`, so Writer coalesces them into **one** portion
(`BRAVOPASSED` `150/20/0x0A141E`); a partial write would have left two portions with different properties.
One `undo()` re-splits them back to `BR 150/20` + `AVO 100/12`, proving the original formatting was captured
in the single Undo.

**Artifact.** Candidate `/tmp/ph-candidate-slice38.oxt` sha256
`00215e479c416e1e6a5f0949178dd46b11f0c1c80a51ef109569b2a11f060bca`. `dist/` restored and re-verified at
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted); nothing committed.

**Limits — not claimed.** Writer only, both prebuilt releases. Paragraph-level `SetHighlight`/`SetLanguage`/
`SetStyle` are not implemented (`SetStyle` is a distinct native concern); `cell`/`pdf`/`slide` character
models are not claimed. `SetTextPr` from a snapshot Pr skips keys that read `null` (mixed), which is intended.
Detached settling collapses interleaved setter calls into one merged bag — unobservable in the corpus today
(recorded in MLR-51). Writer paragraph-break
inheritance gives the appended mark the preceding mark's colour, so the pushed paragraph also starts at
`0x0A141E`; that is Writer's own model (pre-existing from slice 33), not a slice-38 behaviour.

## Slice 39: `ApiParagraph`/`ApiParaPr` `SetStyle` (2026-12-05)

Upstream defines the paragraph-style base method on `ApiParaPr` — `ApiParaPr.SetStyle(style)` — and
inherits it as `ApiParagraph.SetStyle(style)` (`word/apiBuilder.js:18360-18400`), the form the corpus
calls (cvbuilder `oParagraph.SetStyle(oHeading1Style)`, 463 sites, always on detached paragraphs). It
accepts an `ApiStyle` of the **paragraph** family, a `string` name, or `null`/`undefined` to remove; a
**nonexistent name** throws, but a **wrong type** silently returns `this`. This host writes Writer's
existing `ParaStyleName` `XPropertySet` property (value `OUString`; empty string = "Standard") through the
single paragraph-property owner `applyParagraphProperties` (`src/api_bridge.cxx:837-925`). **Live** call →
one `writer.setParaProps({target,props:{style}})`. **Detached** call → recorded under the same `style` key
in the `paraProps` bag `ApiDocument.Push` forwards to `writer.appendParagraph` (no second WeakMap, no new
registry, no new op); `appendParagraph` applies `paraProps` while the paragraph is still empty, so the style
lands before run content — matching upstream and keeping per-run formatting winning for per-run keys.
`getParaPropsJson` reads `ParaStyleName` back as `"style"` (omitted when empty), so `GetParaPr()` of a
styled paragraph round-trips the name. Rule **MLR-52**. `ApiParaPr.GetStyle` is **not** implemented (needs a
resolved effective style — out of scope). `ApiParaPr.prototype.SetStyle` is added on the same property bag,
so `paragraph.GetParaPr().SetStyle(style)` (the direct form cvbuilder reaches via `GetParaPr`) also works.

**Deliberate divergence (MLR-52):** a wrong type — or an `ApiStyle` that is not paragraph family —
**throws `TypeError`** with ZERO native calls, where upstream silently returns `this`; this follows the
host's house setter convention. A **nonexistent name** still throws (the string reaches Writer's
`ParaStyleName` and the write fails), matching upstream's throw. `null`/absent clears to `""`.

`node tests/test_api_shim.js` slice-39 block asserts: one detached `SetStyle(ApiStyle("Heading 1",
"paragraph"))` issues exactly ONE `writer.appendParagraph` with `props:{style:"Heading 1"}` after `Push`; the
`ApiParaPr` direct form stores the same bag; a string name is written verbatim; `SetStyle(null)`/`SetStyle()`
store `""` (no throw); a live `SetStyle` is one `writer.setParaProps` carrying `{style}`; a non-paragraph
`ApiStyle`, a wrong arity (>1 arg) and a wrong type all throw `TypeError` with ZERO native calls.

Live gate `tests/test_para_style.py` + `tests/plugins/para-style`: seed `ALPHA` and `BRAVO` (both default,
`ParaStyleName="Standard"`). In one `callCommand` the plugin applies `GetElement(0).SetStyle("Heading 1")`
to the live `ALPHA`, creates a custom paragraph style (`CreateStyle("Slice 39 Style","paragraph")`), sets it
on two detached paragraphs (`SetStyle(ApiStyle)` and `GetParaPr().SetStyle(ApiStyle)`), pushes both, proves
`SetStyle(runStyle)` throws `TypeError`, then appends `PASSED` to `BRAVO`. The Python gate reads real UNO
`ParaStyleName`.

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.Y8af` | 0 | `after=["ALPHA","BRAVOPASSED","STYLED","VIA_PR"]`; `stylesAfter=["Heading 1","Standard","Slice 39 Style","Slice 39 Style"]`; `undoTitles=["Plugin command #1"]`; one `undo()` → `restored=["ALPHA","BRAVO"]`, `restoredStyles=["Standard","Standard"]`; `para_style: PASS` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.Wkss` | 0 | identical observed values; `para_style: PASS` |

Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.1XuW`) exits **1**
with `command|error|para-style|TypeError: not a function` (guard lacks `SetStyle`). Regressions on the
candidate: `tests/test_paragraph_push.py` (`/tmp/ph-engine/runs/25.8.7.3.XYUd`, `paragraph_push: PASS`) and
`tests/test_para_chars.py` (`/tmp/ph-engine/runs/25.8.7.3.6ScL`, `para_chars: PASS`) both PASS.

**Artifact.** Candidate `/tmp/ph-candidate-slice39.oxt` sha256
`ee53b45ebe3453d76a8ea72769d39292327b952ac7742ec16ff4010bd71572a0`. `dist/` restored and re-verified at
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted); nothing committed.

**Limits — not claimed.** Writer only, both prebuilt releases. `ApiParaPr.GetStyle`/`GetParaPr().GetStyle`
(needs a resolved effective style), the `cell`/`pdf`/`slide` editors, and `SetStyleName` (`M1195`) are not
implemented. The coverage row is `M0028` (`SetStyle`); the task brief's `M0733` is `SetLegendFill` and was
not touched. A wrong-type argument throws here where upstream returns `this` (deliberate, recorded in MLR-52).

## Slice 40: `ApiParagraph.AddTabStop` / `AddLineBreak` (2026-12-05)

Upstream `ApiParagraph.AddTabStop`/`AddLineBreak` push a `CRunTab`/`CRunBreak(break_Line)` into a new run
and return an `ApiRun` (`word/apiBuilder.js:11512-11518`, `:11187-11193`); `ApiRun.AddTabStop`/`AddLineBreak`
append to the run's own content and return `true` (`:13701`, `:13677`). Mendeley calls
`margin.AddTabStop()` on an `ApiRun` after `margin.AddText(...)` and adds it with `paragraph.AddElement(margin)`
(`citation-doc-service.js:753-760`). This slice extended the single native segment owner `insertSegmentsAt`
(`src/api_bridge.cxx`) so a segment may be a control character: `{tab:true}` inserts a literal TAB (the
prebuilt `ControlCharacter` header has **no** `TAB` constant) and `{lineBreak:true}` inserts
`ControlCharacter::LINE_BREAK` (a soft break, **not** `PARAGRAPH_BREAK`). Measured on both prebuilt releases:
each control occupies **one** text position (`getString()` of `A`+tab+`B`+break+`C` is `"A\tB\nC"`, and
`goRight` advances over each), so pass 2 steps past a control segment without applying character properties
to it. A segment with none of text/tab/lineBreak — or more than one — still throws. Because all three callers
(`appendParagraph`/`Push`, `insertRunsAtCaret`/`InsertContent`, `insertRunAtChild`/live `AddElement`) share
this one function, no new native op was added; plain-text paragraphs keep the fast `writer.insertText` path.

Shim: detached `ApiParagraph.AddTabStop`/`AddLineBreak` append a `{tab:true}`/`{lineBreak:true}` part; a live
call issues exactly one `writer.insertRunAt([index, null, [{tab|lineBreak:true}]])`; both return `this`
(upstream returns an `ApiRun` — the divergence MLR-53 records). `ApiRun.AddTabStop`/`AddLineBreak` return
`true` and append **one trailing** control character after the run's text; `AddElement`/`Push`/`InsertContent`
expand a run into `{text,props}` followed by the control segment. This covers the mendeley shape without a new
run model; a control character in the *middle* of a run's text is not represented (recorded limit). Unit gate
`node tests/test_api_shim.js` asserts: `AddText("A").AddTabStop().AddText("B").AddLineBreak().AddText("C")`
`Push` → ONE `writer.appendParagraph` with
`[{text:"A"},{tab:true},{text:"B"},{lineBreak:true},{text:"C"}]`; the same via `InsertContent` →
`writer.insertRuns`; a live `AddTabStop()` → one `writer.insertRunAt([index,null,[{tab:true}]])`; wrong-arity
`AddTabStop(x)`/`AddLineBreak(x)` throw `TypeError` with ZERO native calls; and `ApiRun.AddTabStop`/
`AddLineBreak` return `true` and survive `AddElement` as a trailing control segment.

Live gate `tests/test_para_tab_break.py` + `tests/plugins/para-tab-break`: seed `ALPHA` and `BRAVO`. In one
`callCommand` the plugin builds the mendeley bibliography-entry shape (minus `SetTabs`, out of scope) —
`p.AddText("entry"); r=Api.CreateRun(); r.AddText("1"); r.AddTabStop(); p.AddElement(r); p.AddLineBreak();
p.AddText("tail"); doc.Push(p)` — asserts the calls return (including `ApiParagraph.AddTabStop` returning the
paragraph object), then appends `PASSED` to `BRAVO`. The Python gate reads the pushed paragraph's actual
`getString()` through UNO.

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.Ce1c` | 0 | `after=["ALPHA","BRAVOPASSED","entry1\t\ntail"]`; `pushedString="entry1\t\ntail"`; `pushedCodePoints=[101,110,116,114,121,49,9,10,116,97,105,108]` (TAB 9, LF 10); `undoTitles=["Plugin command #1"]`; one `undo()` → `restored=["ALPHA","BRAVO"]`; `para_tab_break: PASS` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.6sbi` | 0 | identical observed values; `para_tab_break: PASS` |

Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.a1ew`) exits **1** with
`command|error|para-tab-break|TypeError: not a function` (guard lacks `AddTabStop`). Regressions on the
candidate: `tests/test_para_style.py` (`/tmp/ph-engine/runs/25.8.7.3.UXlo`, `para_style: PASS`) and
`tests/test_paragraph_push.py` (`/tmp/ph-engine/runs/25.8.7.3.axpb`, `paragraph_push: PASS`) both PASS.

**Artifact.** Candidate `/tmp/ph-candidate-slice40.oxt` sha256
`3dbadbefce06c399f423102f7463e554b4300de8ea5b924eac25b425c603850e`. `dist/` restored and re-verified at
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted); nothing committed.

**Limits — not claimed.** Writer only, both prebuilt releases. (Corrected after slice 41: the `SetTabs`
tab-stop array this note called unimplemented shipped as **MLR-54**; easybib's tab/line-break script then ran
end to end in Writer.) At this slice only `AddTabStop`/`AddLineBreak` resolved; the
`cell`/`pdf`/`slide` editors are out of scope; `ApiParagraph.AddTabStop`/`AddLineBreak` return `this` not an
`ApiRun`; and `ApiRun.AddTabStop`/`AddLineBreak` place their control only after the run's text. Coverage rows
`M0027` (`AddLineBreak`) and `M0178` (`AddTabStop`) narrowed to `word`/`MAPPED-LIMITED`/MLR-53/`ApiParagraph`.

## Slice 41: `ApiParaPr.SetTabs` / `ApiParagraph.SetTabs` (2026-12-05)

Upstream defines `ApiParaPr.SetTabs(aPos, aVal)` as a paragraph-property setter
(`word/apiBuilder.js:19203-19217`): positions are **twips**, values are alignment names, and the method returns
**false** without throwing unless both arguments are arrays of equal length; success returns **true**.
`ApiParagraph` inherits the setter. The unmodified easybib bibliography flow needs this method together with
the slice-40 `AddTabStop`/`AddLineBreak` primitives.

Writer exposes the destination as paragraph property **`ParaTabStops`**, a
`sequence<com.sun.star.style.TabStop>` with
`TabStop{sal_Int32 Position, TabAlign Alignment, sal_Unicode DecimalChar, sal_Unicode FillChar}`. The
`Position` unit was measured through UNO on both prebuilt releases: **1/100 mm (centi-mm)**, so
`4320 twips -> 7620` and `7200 twips -> 12700`, exactly
`round(twips * 2540 / 1440)` on write and the inverse on read.

Native `applyParagraphProperties` (`src/api_bridge.cxx:973-1024`) now consumes the packed
`{tabStops:[{pos:<twips>, val:"left|center|right|decimal"}]}` payload and writes one typed
`Sequence<css::style::TabStop>` to `ParaTabStops`; `DecimalChar` and `FillChar` are `0` (no leader). JSON
`null` clears the stops. A non-array, non-object element, non-finite/non-numeric position, unknown alignment,
or unrepresentable distance is refused rather than partially written. `getParaPropsJson`
(`src/api_bridge.cxx:1083-1108`) reads `ParaTabStops` back as twips and omits the key when the sequence is
empty. No new native op was added. The shim (`extension/js/api_shim.js:608-662`) implements
`ApiParaPr.SetTabs`, `ApiParagraph.SetTabs`, `ApiParaPr.GetTabs`, and `ApiParagraph.GetTabs`: a shape mismatch
answers `false` with **zero** native calls; an invalid position or alignment name throws `TypeError` before
any write; detached success is carried in the existing `paraProps` bag; live success is exactly one
`writer.setParaProps`; an unset bag reads as `[]`. Rule **MLR-54**.

`node tests/test_api_shim.js` slice-41 block proves the detached and live paths, the upstream false/throw
split, zero native calls on rejected shapes, the exact single `writer.setParaProps`, and the documented return
divergence: bare `ApiParaPr.SetTabs` returns `true`, while `ApiParagraph.SetTabs` returns the paragraph.

Live gate `tests/test_para_tabs.py` + `tests/plugins/para-tabs` seeds `ALPHA`/`BRAVO`, creates a detached
paragraph with `SetTabs([4320,7200],["center","right"])`,
`AddTabStop()`, `AddText("Bibliography")`, `AddLineBreak()`, `AddText("entry")`, then pushes it and appends
`PASSED` to `BRAVO`. The independent UNO gate reads the actual paragraph text and tab stops.

| Release | Run dir | Status | Proof |
| --- | --- | --- | --- |
| 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.0NaZ` | 0 | `after=["ALPHA","BRAVOPASSED","\tBibliography\nentry"]`; code points include TAB 9 and LF 10; `ParaTabStops` positions `[7620,12700]`, alignments `["CENTER","RIGHT"]`; one `Plugin command #1` Undo → `restored=["ALPHA","BRAVO"]`; `para_tabs: PASS` |
| 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.q4N6` | 0 | identical observed values; `para_tabs: PASS` |

Negative control against promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.544A`) exits **1** with
`command|error|para-tabs|TypeError: not a function`. Regressions on the candidate:
`tests/test_para_tab_break.py` (`/tmp/ph-engine/runs/25.8.7.3.U0CB`, `para_tab_break: PASS`) and
`tests/test_para_style.py` (`/tmp/ph-engine/runs/25.8.7.3.9zW2`, `para_style: PASS`).

**Deliberate gate deviation (reported, not hidden).** The pre-implementation brief described
`doc.InsertContent([p])`. In this host an `InsertContent` run/control paragraph routes through
`writer.insertRuns` and is **inline at the caret**; it carries no paragraph properties. `Push` /
`writer.appendParagraph` is the existing owner that applies `paraProps` and creates the paragraph whose
`ParaTabStops` the UNO gate can inspect, so the fixture uses `Push`. This is a pre-existing `InsertContent`
limit, not a claim that tab stops work through that route.

**Gates.** `python3 tests/check_coverage.py` → `coverage: PASS; states: DONE=19 MAPPED-LIMITED=98 TODO=2004`.
`node tests/test_api_shim.js`, `node tests/test_runtime.js`, and `bash scripts/run_stage_tests.sh` → PASS
(the consolidated stage gate ends `RESULT: PASS (no failures)`); `git diff --check` is clean apart from the
pre-existing CRLF warning on `docs/API_USAGE.csv`. Coverage rows `M0370` (`SetTabs`) and `M1621` (`GetTabs`)
are narrowed to `word`/`MAPPED-LIMITED`/MLR-54/`ApiParaPr`.

**Artifact.** Candidate `/tmp/ph-candidate-slice41.oxt` sha256
`5cf10c135eb7d240a7d2b7916af7bc43a23d4f44906f191bc71492c082ab3026`. `dist/` is restored and re-verified at
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted); nothing committed.

**Limits — not claimed.** Writer only, both prebuilt releases. Only `left`/`center`/`right`/`decimal` are
accepted; upstream's `num`/`clear`/`bar` alignments are refused. Tab leader and
`DecimalChar`/`FillChar` are not modelled, and the `cell`/`pdf`/`slide` editors are out of scope. A pyuno
probe must wrap a plain Python sequence in
`uno.Any("[]com.sun.star.style.TabStop", seq)`; passing the tuple directly raises
`IllegalArgumentException`. That is a pyuno limitation, not the C++ path used by the host. The
`InsertContent` limitation above remains.

## Slice 42: `ApiDocument.InsertContent` carries a detached paragraph's properties (2026-12-05)

Closed the gap item 78 recorded: easybib's real `oDocument.InsertContent([oParagraph])`
(`easybib/scripts/easybib.js:242`) built a detached paragraph with `SetTabs([4320,7200],["center","right"])`
but the shim's `InsertContent` forwarded only text **segments** to `writer.insertRuns`, dropping the tab
stops. Now `ApiDocument.InsertContent` sends the detached paragraph's `paraProps` and paragraph-wide
`charProps` as the 2nd/3rd `writer.insertRuns` arguments; the native side inserts the runs and then applies
them through the existing `applyParagraphProperties` (MLR-54) and `applyTextPropertySet` owners. Rule
**MLR-55**; row `M0361` narrowed to `word`/`MAPPED-LIMITED`/MLR-55.

**Deviation from upstream (recorded, not hidden).** Upstream inserts a detached `ApiParagraph` as a **new
block** (`word/apiBuilder.js:8088-8200`). This host still inserts into the **current** paragraph at the caret
(selection replaced, exactly as before) and then applies the properties to the paragraph that now holds the
text. That keeps every pre-existing `InsertContent` behaviour — selection replacement, per-run formatting,
one Undo — unchanged while making the properties land on a real paragraph. A caret inside `ALPHA` therefore
ends as `"ALPHA\tBibliography\nentry"`, not a separate new paragraph. Block-splitting is **not** modelled.

**MEASURED (both prebuilt releases, collapsed caret at end of `ALPHA`),** the caret paragraph's
`getString()` is `"ALPHA\tBibliography\nentry"` (real TAB `\t` and one soft break `\n`), its `ParaTabStops`
is a 2-element sequence at `Position [7620,12700]` with `Alignment ["CENTER","RIGHT"]`
(`round(twips*2540/1440)`), the document stays **two** paragraphs (no blank block left behind),
`BRAVO` → `BRAVOPASSED`, exactly one Undo action `Plugin command #1`, and one `undo()` restores
`["ALPHA","BRAVO"]`.

**Gates / runs.** Live PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.WPvn`) and 25.2.3.2
(`/tmp/ph-engine/runs/25.2.3.2.qAZo`). Negative control against the promoted guard `73e56d7c…`
(`/tmp/ph-engine/runs/25.8.7.3.K2LW`) exits 1 with
`command|error|insert-content-props|TypeError: not a function`, so the gate measures the new code.
Regressions PASS: `para_tabs` (`25.8.7.3.G43C`), `text_runs` (`25.8.7.3.kG8n`), `inline_insert`
(`25.8.7.3.nein`), `selected_content` (`25.8.7.3.5jyB`), `para_tab_break` (`25.8.7.3.3wjj`).
`python3 tests/check_coverage.py` → `coverage: PASS; states: DONE=19 MAPPED-LIMITED=98 TODO=2004`.
`node tests/test_api_shim.js`, `node tests/test_runtime.js`, and `bash scripts/run_stage_tests.sh` → PASS
(`RESULT: PASS (no failures)`); `git diff --check` clean apart from the pre-existing `docs/API_USAGE.csv`
CRLF warning.

**Artifact.** Candidate `/tmp/ph-candidate-slice42.oxt` sha256
`815e9d41c65a8925b040bd6c590e38eab63a3d2185f91aa55acf42ffb596096c`. `dist/` is restored and re-verified at
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted); nothing committed.

**Limits — not claimed.** Writer only, both prebuilt releases. The insert is not a true block insert (it
merges into the caret paragraph); tables and block content controls remain refused; the `cell`/`pdf`/`slide`
editors are out of scope. easybib's **Writer tab-stop/line-break bibliography path** is exercised end to end
(finalized by the `executeCommand("command")` channel in slice 43 / `tests/test_exec_command.py`), but the
full easybib plugin still needs the out-of-scope drawing cluster (`Api.CreateImage`/`AddDrawing`); that is one
plugin's partial path, not a marketplace-wide compatibility claim.

## Slice 43: `Asc.plugin.executeCommand("command", script)` runs a raw Document Builder script (2026-12-05)

Upstream `plugin_base_api.js:402-421` defines `executeCommand("command", ...)` as: run the supplied Document
Builder **script** and **leave the plugin window open**. easybib (`scripts/easybib.js:243`) and pixabay
(`scripts/pixabay.js:268`) build the script as a **string** and pass it here instead of calling `Api.*`
themselves. The host's page runtime handled only `"close"`, so the script was silently dropped and no edit
reached the document. Rule **MLR-56** — this is a page-runtime lifecycle channel, not an `Api*` member, so it
has **no `docs/API_COVERAGE.csv` row** (that table keys editor-area claims by member name; this channel has
none and is proven by the live gate, like the `callCommand`/`executeMethod` paths).

**Change (owner reuse, no new op or model).** `extension/content/runtime.js` `Asc.plugin.executeCommand(
"command", data, callback)` sends `{type:"command", script, scope}` (falling back to `onCallCommandCallback`
when no callback is passed); `src/protocol_adapter.cxx` requires the **`document.edit`** permission (the same
gate as `callCommand`) and routes to `CommandEngine::run(..., statement=true)`, which wraps the raw statement
list in an implicit function body (`JSON.stringify((function(){\n<script>\n})())`) so `var …;` scripts parse;
the script runs in the same `Api`-bearing engine as `callCommand`, as one Undo command with rollback on error.
Any other command name is a no-op, not a hang. Also in this slice, two native fixes that the easybib shape
exposed (both re-read in the worktree and locked by the new gates): `insertSegmentsAt` now replaces a live
selection (`cursor->setString("")`) before pass 1 so multi-segment inserts do not interleave, and
`insertRunsAtCaret` selects the **whole paragraph** span (`collapseToEnd(); gotoStartOfParagraph(false);
gotoEndOfParagraph(true)`) instead of extending from the caret.

**MEASURED (25.8.7.3, collapsed caret after `ALPHA`)** the caret paragraph reads
`"ALPHA\tBibliography\nentry"` (real TAB and one soft break), `ParaTabStops` is a 2-element sequence at
`Position [7620,12700]` with `Alignment ["CENTER","RIGHT"]` (the measured twips→1/100 mm values), `BRAVO` →
`BRAVOPASSED`, exactly one Undo titled `Plugin command #2` (the seed check is `#1`), and one `undo()` restores
`["ALPHA","BRAVO"]`. The seed is read first through `callCommand`, so the observable edit is produced **only**
by the `command` channel.

**Negative control.** The promoted guard `73e56d7c…`, which drops the `command` message, fails the same gate
with `exec_command: FAIL: executeCommand script did not land: ['ALPHA', 'BRAVO']` (exit 1), so the gate
measures the new channel and not a stale package.

**Selection-replacement gate (new).** `tests/test_selection_insert.py` + `tests/plugins/selection-insert`
select `"PH"` in `ALPHA` and push a bold `AA` run, a tab, a plain `BB` run, a soft break and `CC`; the body
becomes `["ALAA\tBB\nCCA","BRAVO"]` with the bold portion only on `AA`, one `Plugin command #N` Undo, and one
`undo()` restoring the seed — locking in the selection-replacement fix.

**Word-method gate (new).** `tests/test_word_ops.py` + `tests/plugins/word-ops` prove `GetCurrentWord` /
`ReplaceCurrentWord` by document effect (previously only a log-only `probe-real` fixture): the caret word in
`"alpha beta"` is upper-cased in place → `["alpha BETA","ALPHA","BRAVO"]`, one Undo titled `Insert $1`, and
one `undo()` restoring `["alpha beta","ALPHA","BRAVO"]`. Rows `M0645`/`M1102` narrowed to
`word`/`MAPPED-LIMITED`/MLR-57/`n/a`.

**Regressions PASS** on 25.8.7.3 (candidate `ddb3adbf…`): `para_tabs`, `insert_content_props`, `text_runs`,
`inline_insert`, `selected_content`, `para_tab_break` (each `…: PASS`, `EXIT=0`), plus the new
`exec_command`, `selection_insert` and `word_ops` gates. `python3 tests/check_coverage.py` →
`coverage: PASS; states: DONE=19 MAPPED-LIMITED=100 TODO=2002`. `node tests/test_api_shim.js` and
`node tests/test_runtime.js` PASS; `bash scripts/run_stage_tests.sh` → `RESULT: PASS (no failures)` (it also
gained `tests/check_linux_runtime_hardening.py`'s session-key invariant, below); `git diff --check` clean apart
from the pre-existing `docs/API_USAGE.csv` CRLF warning.

**Gate hardening (why `run_stage_tests.sh` changed).** `tests/check_linux_runtime_hardening.py` hard-coded
`PROTOCOL.count("HostService::splitSessionKey(sessionKey, pluginId, documentToken)") == 3`. Slice 43 correctly
added a **fourth** validating handler (`handleCommandScript`), so the magic number failed on correct code. It now
asserts the invariant — every session-scoped handler (`onPageMessage`, `handleReady`, `handleCallCommand`,
`handleCommandScript`) must validate the key — and a negative control (removing the split from
`handleCommandScript`) fails it with `handleCommandScript must reject a malformed session key before dispatch`.

**Artifact.** Candidate `/tmp/ph-candidate-slice43.oxt` sha256
`ddb3adbf16ac5944a61cb91cb73550497ce99180521dc56b8d33234dd18dc81a`. `dist/` is restored and re-verified at
`73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted); nothing committed.

**Limits — not claimed.** Measured on **25.8.7.3 only** this session (the 25.2.3.2 tree was not re-fetched).
The `command` channel runs only the members this host already maps — here Writer
`SetTabs`/`AddTabStop`/`AddText`/`AddLineBreak`/`InsertContent` (MLR-53/54/55). easybib and pixabay remain
blocked at the out-of-scope drawing cluster (`Api.CreateImage`/`AddDrawing`), so this is **not** "easybib
works", and it is not a marketplace-wide compatibility claim. `GetCurrentWord`/`ReplaceCurrentWord` are
Writer-only; the `cell`/`pdf`/`slide` editors are out of scope; `"close"` is a separate lifecycle and never
emits a `command` message (`tests/test_runtime.js`).

## Slice 44: `ApiWorksheet.GetRangeByNumber` and a `"close"` script (2026-12-05)

**Defect.** Two host-owned silent drops blocked `num2word`, `fixer` and `symboltable`. First,
`ApiWorksheet.GetRangeByNumber` did not exist, so the cell those plugins build from the active cell
threw `TypeError: not a function`. Second, `Asc.plugin.executeCommand("close", data)` discarded
`data`; upstream (`common/plugins/plugin_base_api.js:402-421`) sends **both** `info.type = "close"`
and `info.data = script`, and the editor runs the script before closing. Those three plugins put their
entire edit into that script (`num2word/scripts/num2word.js:123-128`,
`fixer/scripts/fixer.js:84-91`, `symboltable/scripts/symboltable.js:516-517`), so closing with no
document change was a real, measured failure.

**Index base (MLR-58).** Upstream is deliberately inconsistent and the host preserves it:
`GetRangeByNumber(nRow, nCol)` is **zero-based** (`apiBuilder.js:9749` -> `Workbook.js:19247` stores
the numbers verbatim in `bbox`, `cell/utils/utils.js:420-437`), while `ApiRange.GetRow`/`GetCol` are
**one-based** (`apiBuilder.js:10991,11006`). The shim composes the A1 address with the existing
`columnLetters(nCol)` and `nRow + 1` and returns the normal `ApiRange`; there is **no** native change.

**Change.** `extension/js/api_shim.js` adds `ApiWorksheet.prototype.GetRangeByNumber`, validating two
non-negative integers (`TypeError` before any native call). `extension/content/runtime.js` rewrites the
`close` branch: an empty/absent script keeps today's immediate close; a non-empty script is sent as
`{type:"command", script, scope}` through the **same** `CommandEngine` statement path, delivered to the
callback or legacy `onCallCommandCallback`, and `{type:"close"}` is sent only after it settles (on
success **and** failure), so the edit commits before the panel disappears.

**Live gate (25.8.7.3, hooks off).** `tests/plugins/calc-range-by-number/` is seeded `B2/B3/C2/C3` and
selects `A1`; its `close` script is the real plugin shape, `GetActiveCell()` -> `GetRow()/GetCol()` ->
`GetRangeByNumber(row, col)`, `(row + 1, col)`, `(row, col + 1)`. UNO observed exactly
`{"B2":"RBCELL","B3":"RBNEXT","C2":"RBCOL","C3":"c3-untouched"}` — a one-row/one-column base error
would change a different cell — with exactly **one** Undo action `Plugin command #2` and one `undo()`
restoring `{"B2":"b2-seed","B3":"b3-seed","C2":"c2-seed","C3":"c3-untouched"}`. Candidate
`/tmp/ph-candidate-slice44.oxt` sha256 `2ddfcfc2…`; `dist/` was restored and re-verified at
`73e56d7c…` (**not** promoted); nothing committed.

**Negative control.** The promoted guard artifact `73e56d7c…` exits **1** on the same gate with
`command|error|calc-range-by-number|TypeError: not a function`, so the pass cannot come from a stale
build.

**Limits — not claimed.** At slice 44 time `SetNumberFormat("@")` was **refused** by the native op (MLR-32
accepted only the seven pinned date codes), so the fixture asserted that refusal and did not pretend `fixer`
ran end to end; **slice 46 (MLR-60) now accepts `"@"`**, and the `calc-range-by-number` fixture asserts only
that an unsupported code such as `"0.00"` is still refused. `symboltable` also still needed `SetFontName`,
which slice 45 lands. `cell` only; `pdf`/`slide` are out of scope; a failing `close` script still closes the
panel (upstream behaviour) but rolls the edit back. All results are 25.8.7.3-only.
`node tests/test_api_shim.js`, `node tests/test_runtime.js` and `python3 tests/check_coverage.py` PASS
(`DONE=19 MAPPED-LIMITED=101 TODO=2001` at slice-44 time; `102/2000` after slice 45).

## Slice 45: `ApiRange.SetFontName` for Calc cells (2026-12-05)

**Defect.** `symboltable`'s cell branch (`scripts/symboltable.js:512-520`) builds
`GetRangeByNumber(row, col).SetFontName(font)` then `.SetValue(text)` into one `close` script. Slice 44 landed
`GetRangeByNumber` and the close channel, so the text landed — but `SetFontName` did not exist, so the chosen
symbol font never reached the sheet: the plugin wrote the character in the default font.

**Change.** `extension/js/api_shim.js` adds `ApiRange.prototype.SetFontName(name)` (one non-empty string,
`TypeError` before any native call otherwise). `src/api_bridge.cxx` adds `calc.setFontName` as a **single-cell**
`CharFontName` write routed through the existing `requireEditableCell` guards (unlocked command Undo, unprotected
sheet, non-merged/non-array single cell) — the same owner `calc.setNumberFormat` uses, so there is no new object
model or op family (MLR-59). Upstream semantics traced at `cell/apiBuilder.js:11923`.

**Live gate (25.8.7.3, hooks off).** `tests/plugins/calc-set-font-name/` runs symboltable's exact script from the
active cell A1. UNO observed `B2="FONTCELL"` with `CharFontName="Liberation Mono"`, `C2` unchanged
(`"c2-seed"` / `"Liberation Serif"`), exactly **one** Undo action `Plugin command #2`, and one `undo()` restoring
`B2="b2-seed"` / `"Liberation Serif"` and `C2` unchanged. The fixture also asserts an empty name and a non-string
are refused with no document effect. Candidate `/tmp/ph-candidate-slice45.oxt` sha256 `f1f3e176…`; `dist/` restored
and re-verified at `73e56d7c…` (**not** promoted); nothing committed.

**Negative control.** The promoted guard artifact `73e56d7c…` exits **1** on this gate
(`command|error|calc-set-font-name|Error: SetFontName must refuse an empty name` — the member does not exist, so
the shim-level refusal is absent too), so the pass cannot come from a stale build.

**Limits — not claimed.** `cell` only; `pdf`/`slide` out of scope; a multi-cell range is refused like every other
single-cell Calc property write; a font that is not installed is substituted by LibreOffice and the readback
reports the substituted name. At slice-45 time `fixer` was still blocked on the non-date `SetNumberFormat("@")`
(MLR-32); **slice 46 (MLR-60) now accepts `"@"`**, so both `fixer` and `symboltable` have every member their
cell branches call — but **no** marketplace plugin is claimed end to end, because `fixer`'s network fetch and
`symboltable`'s full panel flow (icon rendering, preview) are not exercised. All results are 25.8.7.3-only.
`python3 tests/check_coverage.py` PASS → `DONE=19 MAPPED-LIMITED=102 TODO=2000`.

## Slice 46: `ApiRange.SetNumberFormat("@")` text format for Calc (2026-12-05)

**Defect.** `fixer`'s currency script (`scripts/fixer.js:84-91`) writes, per currency key,
`GetRangeByNumber(row, col + 1).SetNumberFormat("@")` and then `SetValue(rate)`, all inside one
`executeCommand("close", script)`. Slices 44/45 landed `GetRangeByNumber`, the close script and `SetFontName`,
but the native `calc.setNumberFormat` op accepted only the seven pinned Date Picker date codes (MLR-32), so
the `"@"` line threw and fixer's whole command aborted before any rate landed.

**Probe.** On 25.8.7.3 `queryKey("@")` returns `10100` and the stored `FormatString` is exactly `"@"` (verbatim,
not uppercased, unlike date tokens); `"0.00"` is `10002` and `"YYYY-MM-DD"` is `10049`.

**Change.** `src/api_bridge.cxx` widens the existing helper (renamed `dateFormatCode` -> `calcNumberFormatCode`)
to accept `"@"` in addition to the seven date codes, returning it verbatim because that is how Calc stores text.
Every other code is still refused, now with the neutral text `unsupported number format code`. This is the same
single-cell owner and guards (`requireEditableCell`, one Undo context) — no new op family (MLR-60). The
`calc-range-read` and `calc-range-by-number` fixtures were updated to keep asserting an unsupported code
(`"0.00"`) is refused, since their old `"@"`-refusal assertions were intentionally invalidated.

**Live gate (25.8.7.3, hooks off).** `tests/plugins/calc-number-format-text/` runs fixer's exact close script from
the active cell A1 with C2/C3 seeded in General. UNO observed `B2="EUR"`, `B3="USD"`, `C2="1.2345"`,
`C3="0.9876"` with **stored `FormatString == "@"`** for C2/C3; B2/B3 stayed General, D2 kept its seed text and
General format, the whole script was exactly **one** `Plugin command #2` Undo action, and one `undo()` restored
every seeded value and format (all `General`). Candidate `/tmp/ph-candidate-slice46.oxt` sha256 `0dc35ac4…`;
`dist/` restored and re-verified at `73e56d7c…` (**not** promoted); nothing committed.

**Negative control.** The promoted guard artifact `73e56d7c…` exits **1** on this gate
(`command|error|calc-number-format-text|Error: SetNumberFormat('0.00') must be refused` — the guard still
implements the old date-only op and old error text), so the pass cannot come from a stale build.

**Regressions on the candidate (all PASS).** `calc-range-read` (its `"@"`-refusal assertion was changed and
re-run live), `calc-range-by-number` (fixture changed and re-run live), `calc-set-font-name`, `calc-getaddress`,
`exec-command`, `undo-redo`, `close-window`; plus `node tests/test_api_shim.js`, `node tests/test_runtime.js`,
`bash scripts/run_stage_tests.sh` and `python3 tests/check_coverage.py`
(`DONE=19 MAPPED-LIMITED=102 TODO=2000`).

**Limits — not claimed.** Calc only; `pdf`/`slide` out of scope; numeric/currency/percent/custom and
locale-dependent codes are still refused; a multi-cell range keeps MLR-32's guards. `fixer` and `symboltable`
now have every member their cell branches call. **Gap re-measurement** against `/tmp/sdkjs-plugins` +
`docs/API_COVERAGE.csv`: `symboltable` has zero `TODO` members; `fixer`'s only remaining `TODO` hit is
`jQuery.Color` inside its vendored jQuery UI, not an ONLYOFFICE `Api*` call. Neither plugin is claimed end to
end: fixer's network fetch and symboltable's full panel flow (icons/preview) are not exercised. All results
25.8.7.3-only.

## Slice 47: `ApiRange.AddComment` / `ActiveCell.AddComment` for Calc (2026-12-05)

**Defect.** The pinned Calc plugin `example_add_comment_in_cell` calls
`ActiveCell.AddComment(text)` (`scripts/code.js:27`), and the promoted OXT already contains an
`ActiveCell` wrapper with that method, but the wrapper was not a real `ApiRange`: it did not carry
`GetClassType()`/`GetValue()`/`GetRow()`/`GetCol()`, and there was no `ApiRange.prototype.AddComment`
so a fixture addressing `GetRange("B2:C3").AddComment(text)` threw `TypeError: not a function`. The
native `calc.addComment` op also anchored a multi-cell range at its bounds rather than the range's
top-left cell and required a non-empty command title.

**Upstream facts (verified).** `ApiRange.prototype.AddComment(sText, sAuthor)` is text-first with an
optional author (`cell/apiBuilder.js:12433`); `ApiWorksheet.ActiveCell` returns a real `ApiRange`
(`cell/apiBuilder.js:9447`); the method anchors on the range top-left (`bbox.c1`/`bbox.r1`) and
returns `ApiComment|null` (null when the text is not a non-empty trimmed string). Only two pinned
call sites exist: `example_add_comment_in_cell/scripts/code.js:27` (Calc, 1 arg) and
`context_menu_example/scripts/context_menu.js:135` (Word, 2 args), so no pinned **Calc** plugin
needs an explicit author.

**Change (MLR-61).** `extension/js/api_shim.js` now returns a real `ApiRange` from
`GetActiveCell()`/`ActiveCell` (capturing the command title for stale-handle safety) and implements
`ApiRange.prototype.AddComment(sText, sAuthor)`: empty text returns `null` with no native call; an
explicit non-empty author is refused with `TypeError` before any edit, because LibreOffice exposes a
note's author read-only (`XSheetAnnotation.getAuthor`; verified by SDK probes — no `setAuthor`, no
writable property, and the `Author` slot is the `.uno:InsertAnnotation` dispatch which needs a
selection dance for a background cell); an omitted/empty author keeps Calc's default author. The
method returns `null` (upstream's documented empty-text contract); a real `ApiComment` object is not
built yet. `src/api_bridge.cxx` re-anchors a multi-cell range to its top-left cell and now allows an
empty command title (plain `GetRange` form); a non-empty title must still equal `g_commandTitle`.
`src/protocol_adapter.cxx` additionally sends the denial reply for a raw `type == "command"` that
arrives while the panel is not open (previously it was silently leaked, so the plugin's pending
promise never settled and the deferred close could not fire).

**Live gate (25.8.7.3, hooks off).** `tests/plugins/calc-add-comment/` seeds a neighbour note at E4
and a formula `=6*7` at D4, selects D4, then calls `ActiveCell.AddComment("slice-47 active cell note")`
and `GetRange("B2:C3").AddComment("slice-47 b2 note")`. UNO observed D4 and B2 notes with exactly those
texts, the E4 neighbour intact, no note on C2/C3/D4's other cells, the D4 formula unchanged, exactly
one `Plugin command #1` Undo action, and one `undo()` restoring the note map to only the E4 neighbour.
The fixture also asserts `ActiveCell` is a real range (`GetClassType()=="range"`), a duplicate note on
an occupied cell is refused, empty text returns `null` with no write, and an explicit author is
refused with no write. Candidate `/tmp/ph-candidate-slice47.oxt` sha256 `7958ee61…`; `dist/` restored
and re-verified at `73e56d7c…` (**not** promoted); nothing committed.

**Negative control.** The promoted guard artifact `73e56d7c…` exits **1** on this gate
(`command|error|calc-add-comment|TypeError: not a function` — the guard has no `GetClassType` on the
old wrapper), so the pass cannot come from a stale build.

**Limits — not claimed.** Calc only; `word`/`slide` editors keep `M0066` at `TODO`; setting an
explicit note author is refused (documented limit); a marketplace plugin that reads the returned
`ApiComment` object is unsupported; a note on a merged cell keeps the existing single-cell guard; no
marketplace plugin is claimed end to end. All results are 25.8.7.3-only.
`python3 tests/check_coverage.py` PASS → `DONE=19 MAPPED-LIMITED=103 TODO=1999`.

## Slice 48: a denied close-script still hides the plugin panel (2026-12-05)

**Defect.** `num2word` and `fixer` build their whole edit into `Asc.plugin.executeCommand("close", script)`.
Under a narrowed grant the runtime sends a raw `{type:"command"}` for that script, which the permission gate must
refuse. The gate (`src/protocol_adapter.cxx`, `onPageMessage`) sent a denial reply only for `executeMethod` and
`callCommand`; a denied raw `command` was logged and dropped with **no** reply. The page keeps it in `pending`,
so the promise never settles and the deferred `{type:"close"}` (sent on both resolve and reject) never runs —
the plugin window stays open and the request leaks. Slice 47's adapter change (send `command_result` with
`PermissionDenied` for `type == "command"`) closes this; slice 48 proves it independently under an empty grant.

**Change.** No new code beyond slice 47's `src/protocol_adapter.cxx` branch; this slice adds the standalone live
gate `tests/test_calc_denied_close.py` + `tests/plugins/calc-denied-close/` and rule MLR-62.

**Live gate (25.8.7.3, hooks off, empty hostPermissions).** The fixture's `init` calls
`executeCommand("close", "…GetRange('A1').SetValue('SHOULD_NOT_WRITE');")`. The host logged
`protocol|denied|calc-denied-close|command|needs document.edit` and then `protocol|close|calc-denied-close|…` in
the **same millisecond**, A1 stayed empty, and the document had no Undo action. Exit 0.

**Negative control.** The promoted guard `73e56d7c…` exits **1** on this gate: it logs `protocol|close`
immediately but **never** `protocol|denied|…|command` (it does not recognise the raw `command` type at all, so
the fixture's assertion fails). The pass therefore measures the new reply path, not a stale build.

**Limits — not claimed.** A granted command is out of scope (this gate proves only the denied path); the
`panel|disposed` GTK line is **not** the hide oracle — `setVisible(false)` hides the WebKit view without
disposing the panel, so both this gate and `tests/test_close_window.py` assert `protocol|close`; drawing/slide
content in such a script is unsupported; latency was not benchmarked. All results 25.8.7.3-only.

## Slice 49: `initDataType` on the handshake (2026-12-05)

**Defect.** ONLYOFFICE builds the `init` payload from the variation's `initDataType`
(`common/plugins.js:1298-1311`): `"text"` sends the current selection, `"html"` the selected HTML,
`"none"`/`""`/absent sends `""`. The host hardcoded `init.data = ""` (`src/protocol_adapter.cxx`),
so every `initDataType:"text"` plugin started with empty data. The pinned `num2word` plugin
(`config.json:18` `initDataType:"text"`, `EditorsSupport:["cell"]`) reads `init(text)` and spells it;
with `""` it takes its `num==0` branch (`num2word.js:45`) and writes `"zero"` instead of the words for
the selected number.

**Change (MLR-63).** `PluginConfig` gains `initDataType`, populated from the first variation in
`loadPluginConfig` (`src/plugin_config.{hxx,cxx}`). `handleReady` now computes `init.data` from it:
only when it is `"text"` **and** the plugin holds `document.read` does it call the existing selection
reader (`callDocumentMethod(sessionKey,"GetSelectedText","[]")`, MLR-19); every other value keeps
`""`, a plugin without read never receives document text, and any exception logs
`protocol|init-data-failed` and falls back to `""` so the handshake can never be lost to the payload.
No new read surface, listener, timer, polling, or native op.

**Live gate (25.8.7.3, hooks off).** `tests/plugins/init-data-text/` mirrors num2word's write shape:
`init(text)` stores the payload and a close script writes one row below the active cell
(`GetRangeByNumber(row+1,col)` = B3 with A1 active; `GetRow`/`GetCol` are 1-based, `GetRangeByNumber`
0-based — MLR-58). With A1=`12`, B1=`neighbor`, B3=`seed` and A1 selected:
`{"calc":{"after":{"A1":"12","B1":"neighbor","B3":"twelve"},"undo_titles":["Plugin command #1"],
"restored":{"A1":"12","B1":"neighbor","B3":"seed"}}}`, `init_data_text: PASS`, `EXIT=0` (port 2701;
the same gate also passes on port 2718 in the battery). Candidate `/tmp/ph-candidate-slice49-50.oxt`
sha256 `d7dfb124…`; `dist/` re-verified at `73e56d7c…` (**not** promoted); nothing committed.

**Differential control (the important part).** The promoted guard `73e56d7c…` fails the text gate but
**not** the way the original plan predicted: it leaves `B3='seed'` with `undo_titles: []`, because
its older runtime never routes a raw `command` at all, so it writes nothing rather than `"zero"`.
That is a genuine failure, but it does not isolate `initDataType`. The isolating control is
`tests/plugins/init-data-none/` + `tests/test_init_data_none.py`: the **same candidate build**, a
fixture identical to `init-data-text` except `initDataType:"none"`. It yields
`{"after":{"A1":"12","B1":"neighbor","B3":"zero"},"undo_titles":["Plugin command #1"],
"restored":{...seed}}`, `init_data_none: PASS` (port 2720). Since only the config field differs, the
text gate's `twelve` is provably the selection payload, not an unconditional write. Corrected in
[ADR-003](adr/ADR-003-mapped-limited-rules.md#mlr-63-the-handshake-init-payload-follows-the-variations-initdatatype-text-carries-the-selected-text-m).

**Regression battery** on the candidate: `get-selected-text`, `text-pr-range`, `calc-range-by-number`,
`calc-add-comment`, `calc-denied-close`, `undo-redo`, `close-window`, `init-data-text` — **8/8 PASS,
FAILURES=0** (ports 2711-2718).

**Limits — not claimed.** `initDataType:"html"` is not implemented (needs a selected-HTML reader;
`symboltable` also needs Calc `PasteHtml`, still refused) and keeps `""`; `initOnSelectionChanged`
re-fire is not implemented; a plugin that omits `document.read` correctly receives `""`; no
marketplace plugin compatibility is claimed. All results 25.8.7.3-only.

## Slice 50: Writer `ApiTextRange.SetColor` (2026-12-05)

**Defect.** `example_search_and_change_text_background_color` (Format > Color) calls
`Api.GetDocument().GetRangeBySelect().SetColor(r,g,b,isAuto)` and its Reset button calls
`SetColor(null,null,null,true)` (`scripts/code.js:44-47,74-76`). The host's `ApiTextRange` exposed only
`GetClassType`/`GetText`/`SetTextPr`/`GetTextPr`, so pressing the plugin button threw
`TypeError: not a function` and nothing was coloured.

**Change (MLR-64).** `ApiTextRange.prototype.SetColor` validates its arguments through the single
existing owner `ApiTextPr.prototype.SetColor` (integer 0..255 triples, `isAuto` clears to null, an
`ApiColor`/`null` single argument accepted) and then writes `{color:[r,g,b]|null}` through
`writer.setTextPr` — the same native owner `SetTextPr` already uses (`applyTextPropertySet` maps the
triple to `CharColor`). Pure-JS shim method: no new native op and no object model. It returns the range
for chaining, matching upstream.

**Live gate (25.8.7.3, hooks off).** `tests/plugins/writer-range-color/` calls
`GetRangeBySelect().SetColor(0xEE,0x33,0x22,false)` from its command. With body `AAA BBB` and `AAA`
selected, UNO observed `{"writer":{"body":"AAA BBB","aaa":15610658,"bbb":-1,"undoTitles":1}}` —
`charColor` `15610658` is exactly `0xEE3322` on the `AAA` portion, `bbb` is `-1` (not red), the body text is
unchanged, and one Undo removes the colour: `writer_range_color: PASS`, `EXIT=0` (port 2703). Same
candidate sha256 `d7dfb124…`; `dist/` still `73e56d7c…` (**not** promoted); nothing committed.

**Negative control.** The promoted guard `73e56d7c…` exits **1** on the same gate
(`command|error|writer-range-color|TypeError: not a function`, port 2704), so the pass cannot come from
a stale build.

**Unit coverage.** `node tests/test_api_shim.js` asserts `SetColor` forwards `[0xEE,0x33,0x22]`, resets
to `null`, raises `RangeError` for `256`/`-1`/`1.5`/`"1"`, and makes no native call when validation
refuses.

**Limits — not claimed.** `ApiDocument.Search()`-based "Color all" is still `TODO` (`M0208`, separate
slice); the shim's `ApiTextRange` remains selection-only; per-character sub-formatting inside one run
is not handled. All results 25.8.7.3-only. `python3 tests/check_coverage.py` PASS →
`DONE=19 MAPPED-LIMITED=103 TODO=1999` (unchanged; MLR-63 is an `n/a` handshake field and MLR-64 shares
the `ApiTextPr` `SetColor` member row `M0082` — see the ADR's editor-scope note).

## Slice 51: Writer inline image insertion (`Api.CreateImage` + `ApiParagraph.AddDrawing`) — 2026-12-05

**Pinned caller.** `archive/adobephotoeditor/scripts/photoeditor.js:113-127`, word branch:
`oParagraph = Api.CreateParagraph(); oImage = Api.CreateImage(sUrl, nEmuWidth, nEmuHeight);
oParagraph.AddDrawing(oImage); oDocument.InsertContent([oParagraph]);` with EMU = `(px/96)*914400`.

**What was needed (measured facts, LO 25.8.7.3).**
- **`data:` URLs do not work directly.** `GraphicProvider.queryGraphic({URL:"data:image/png;base64,…"})` returns
  **falsy** with no exception, and setting `TextGraphicObject.GraphicURL` to a `data:` URL silently leaves a
  placeholder (`Size` stays default `566×566`, no `Graphic`). `file://` does work, so the host decodes base64 itself.
- **Working path:** `SequenceInputStream::createStreamFromSequence(context, bytes)` →
  `GraphicProvider.queryGraphic({InputStream: stream})` → set `Graphic`, `AnchorType=AS_CHARACTER`,
  `Width`/`Height` (**1/100 mm = EMU/360**) → `XText::insertTextContent(cursor, obj, false)`.
- **Two different factories:** `GraphicProvider` and `SequenceInputStream` must come from the **component context**
  service manager (`HostService::instance().context()->getServiceManager()->createInstanceWithContext(...)`); the
  document factory answers `unknown service: com.sun.star.graphic.GraphicProvider`. `TextGraphicObject` must come from
  the **document's** `XMultiServiceFactory`; the context service manager returns an empty reference for it.
- **One Undo:** set `Width`/`Height` **before** insert → exactly one `Insert Drawing object`. Setting Width after
  insert creates a second Undo (`Change style: Image1`). `GraphicWidth`/`GraphicHeight` are **unknown properties**;
  `Width`/`Height` are the correct ones.
- **Cursor arithmetic:** an inline `AS_CHARACTER` image occupies **0 string characters** (`getString()` unchanged) but
  **1 cursor step**. Portions enumerate as `Text("HEAD") → Frame("") → Text("TAIL")`.

**Code (all build-verified).** `src/api_bridge.cxx` gains `decodeDataUrl` (base64; whitespace, `-`/`_`, `=` tolerant;
rejects non-`data:`/non-`;base64,`/bad chars/empty), `insertImageAt` (validates positive finite EMU, decodes, uses the
two factories above, sets size then inserts, refuses Calc), and an image branch in `insertSegmentsAt` (each segment is
exactly one of text/tab/lineBreak/image; image contributes 1 cursor step, 0 chars; pass-2 formatting skips images).
`extension/js/api_shim.js` gains `ApiImage`, `ApiParagraph.prototype.AddDrawing`, `Api.CreateImage`, a `partsToSegments`
image branch, and an `InsertContent` fast-path guard so images are not flattened to `writer.insertText`.

**Live gate (25.8.7.3, hooks off, candidate sha256 `d242b12a…`).** `tests/test_writer_image_insert.py` +
`tests/plugins/writer-image-insert` (96 px → `914400` EMU → `2540` 1/100 mm). With body `HEADTAIL` and the caret after
`HEAD`, UNO observed `{"writer":{"graphic":["AS_CHARACTER",2540,2540],"portions":["Text","Frame","Text"],
"undoTitles":1,…}}`, the body text unchanged, the Frame between `HEAD` and `TAIL`, and one Undo removes it (graphic
count 0, text intact): `writer_image_insert: PASS`, `EXIT=0` (port 2724). `tests/test_api_shim.js` passes the new image
assertions (forward triple, single-use, non-drawing refusal, size refusals, Push via `appendParagraph`).

**Negative control.** The promoted guard `73e56d7c…` exits **1** on the same gate
(`command|error|writer-image-insert|TypeError: not a function`, port 2725) — no graphic and no Undo — so the pass
cannot come from a stale build.

**Regression battery (candidate, ports 2731-2738).** 8/8 PASS, `FAILURES=0`: `get-selected-text`, `text-pr-range`,
`calc-range-by-number`, `calc-add-comment`, `calc-denied-close`, `undo-redo`, `close-window`, `init-data-text`.

**Limits — not claimed.** `data:` URL images only (http(s) is untried; it would go through the `GraphicProvider` URL path
and is not proven). Writer only: no Calc `cell`/`slide` image path, no `CreateShape`, `ReplaceCurrentImage`, `AddObject`
(OLE), rotation/crop/wrap anchoring, or per-run image anchoring. `AddDrawing` on a live (attached) paragraph and
`Push` of a detached image paragraph without `InsertContent` are not the proven path. All results 25.8.7.3-only; the
marketplace-wide claim is unchanged. `python3 tests/check_coverage.py` PASS →
`DONE=19 MAPPED-LIMITED=105 TODO=1997` (`M0029 AddDrawing`, `M0160 CreateImage` under **MLR-65**). `dist/` is still
`73e56d7c…` (**not** promoted); nothing committed.

## Slice 52: `ApiDocument.Search` returns live hit ranges, and per-hit `SetColor` colours them in place — 2026-12-05

**Pinned caller.** `example_search_and_change_text_background_color/scripts/code.js:57-70` (Format>Color
all): `var arrRanges = oDocument.Search(Asc.scope.color.text, false); for (i...) arrRanges[i].SetColor(r,g,b,false);`.
`converterToOform/scripts/ToFormsConverter.js:332-333` uses the per-paragraph form. MLR-64 had explicitly left
this `TODO` (`M0208`) as "Search()-based Color all, separate slice"; this closes it.

**Measured UNO facts (LO 25.8.7.3).** `XTextDocument` also implements `util.XSearchable`; a
`createSearchDescriptor` + `SearchRegularExpression=false` + `SearchCaseSensitive` search over body
`Alpha beta Alpha gamma alpha` with query `Alpha` returns **three** `XTextRange` hits in document order
(`Alpha`, `Alpha`, `alpha`). `findFirst`/`findNext` are declared to return `XInterface`, so each reference
needs an explicit `UNO_QUERY` to `XTextRange`. **The document search is NOT body-only:** a header probe
(`/tmp/ph-hdrprobe2/root/probe.py`, port 2301) seeded `Alpha in header` in the Standard page header and
found **four** hits — three in the body and one whose `range->getText()` is not the body `XText` — because
LO's `SwXTextDocument::FindAny` falls back to `InOther` after the body
(`sw/source/uibase/uno/unotxdoc.cxx:815-881`). Setting `CharColor` on each range leaves the body string
unchanged; the command context collapses the per-range `Apply attributes` writes into one Undo.

**Code (repaired after a critical review).** `src/api_bridge.cxx` keeps one command-owned, **append-only**
vector `g_searchHits` of `{XTextRange, generation}` plus `g_searchSession` and `g_searchGeneration`:
- `findTextHits` enumerates the search **once**, keeps only hits whose owning `XText` is the body (so headers,
  footers, footnotes and frames cannot be coloured under a body-only claim; table cells have their own
  `XText` and are excluded too), and **throws** `search exceeds the hit limit` at `kMaxSearchHits` (10000)
  instead of silently truncating.
- `writer.find` returns `{first,count,generation}` — the slice of the vector this search appended — so the
  shim builds handles whose **ids never recycle**: a range saved from `Search("Alpha")[0]` still names its own
  word after a later `Search("beta")`.
- `writer.searchHitText` / `writer.searchHitSetTextPr` take `(id, generation, …)`
  (`searchHitIndex` rejects non-integer / out-of-range ids, and a generation that is not the running
  command's, so a handle saved from an **earlier command** is refused loudly rather than aliasing whatever
  now sits at that id). The setter calls `requireCommandUndo()` before the write.
- `beginUndoContext` bumps `g_searchGeneration` and clears the vector; `endUndoContext` releases it on both
  the commit and the rollback path.

Cost: colouring K hits is **one** full-document search plus K range lookups/writes, not K+1 enumerations.
`extension/js/api_shim.js` gains `ApiSearchRange` (`GetClassType`/`GetText`/`SetTextPr`/`SetColor`, carrying
`(id, generation)`) and `ApiDocument.prototype.Search` (nonempty string, optional boolean flag; a RegExp
argument or non-boolean flag is refused before any native call; one range per hit in document order, built
from `hits.first..first+count`).

**Live gate (25.8.7.3, hooks off, candidate sha256 `766f41fa…`).** `tests/test_writer_search_color.py` +
`tests/plugins/writer-search-color` seed the body `Alpha beta Alpha gamma alpha` **and** a header `Alpha in
header`. The plugin first asserts the contract (`Search("Alpha",false)` → 3, `Search("Alpha",true)` → 2,
`Search("A.pha",false)` → 0 literal, `Search("zzz")` → 0, document order, and a range saved before a later
`Search("beta")` still reads `Alpha`), then colours every hit. Through UNO the gate compares the **full
per-character colour vector** to the baseline: only the three body hits become `0xEE3322`, the two gaps and
the header stay at baseline, the body text is unchanged, and one Undo restores the **exact** baseline
vector. `{"writer":{"body":"Alpha beta Alpha gamma alpha","red":["Alpha","Alpha","alpha"],"header":"Alpha in
header","undoTitles":1}}`, `writer_search_color: PASS`, `EXIT=0` (port 2770). `node tests/test_api_shim.js`
passes the new assertions (nonrecycling ids continue after earlier searches, and a handle saved in an earlier
command is refused — the stub now returns an error for a stale id instead of `"true"`).

**Negative control.** The promoted guard `73e56d7c…` exits **1** on the same gate
(`command|error|writer-search-color|TypeError: not a function`, port 2771) — no hit is coloured and no Undo
appears — so the pass cannot come from a stale build.

**Regression battery (candidate, ports 2781-2790).** 10/10 PASS, `FAILURES=0`: `get-selected-text`,
`text-pr-range`, `calc-range-by-number`, `calc-add-comment`, `calc-denied-close`, `undo-redo`, `close-window`,
`init-data-text`, plus the two Writer gates `writer-range-color` and `writer-image-insert`.

**Limits — not claimed.** Writer body only; a literal search (no RegExp `sText`), no single-paragraph/table
receiver, no overlapping hits, no Unicode case-folding beyond ASCII, and no search that outlives its
`callCommand`. The hit cap is a hard error, not a partial result. All results 25.8.7.3-only.
`python3 tests/check_coverage.py` PASS → `DONE=19 MAPPED-LIMITED=106 TODO=1996` (`M0208 Search` under
**MLR-66**). `dist/` is still `73e56d7c…` (**not** promoted); nothing committed.

## Slice 53: Writer text forms (`ApiDocument.InsertTextForm` + `ApiTextForm` + `ApiParagraph.GetRange`) — 2026-12-05

**Pinned caller.** `converterToOform` `CreateFields` (`scripts/ToFormsConverter.js:404-414`): it selects a range
with `ApiParagraph.GetRange(nStart, nEnd).Select()` (the paragraph-level `GetRange` at
`word/apiBuilder.js:12790`), then calls `oRange.InsertTextForm({placeholderFromSelection:false,
keepSelectedTextInForm:false})` and finally `oForm.SetPlaceholderText(str)` and `oForm.SetFormKey(str)`. None of
`InsertTextForm`, `ApiTextForm`, or `ApiParagraph.GetRange` existed in the shim, so the whole conversion click threw
`TypeError: not a function`.

**Measured UNO facts (LO 25.8.7.3).** A text form maps to an inline `com.sun.star.text.ContentControl` inserted over
the live selection with `text.insertTextContent`. **A placeholder is NOT a `PlaceholderDocPart` here:** setting one
over UNO on an *inserted* control persists on a *detached* control but is silently lost (reads back `""`) once the
control is inserted (`/tmp/ph-cc53/root/probe6,7`) — so the host maps the placeholder to the **control's own visible
text** (write its `XText`) plus `ShowingPlaceHolder=true`, which round-trips (`probe8/9`: body `Hello world token
here` → `Hello PLACEHOLDER_TEXT token here`, one Undo title, one Undo restores). The form key maps to the control's
`Tag` property (persists; empty clears). Content controls are readable through UNO as portions with
`TextPortionType=="ContentControl"` carrying a `.ContentControl` property (`probe10`) — the gate's verification path.
`text.insertTextContent(selection, cc, false)` does **not** consume the covered text on its own (`probe11`), so the
host clears the selection first when `keepSelectedTextInForm==false`.

**Code.** `src/api_bridge.cxx` gains `writer.rangeSelect` and `writer.paragraphRangeText` (address a slice by
paragraph index + UTF-16 offsets, cursor-walk + `XSelectionSupplier.select`, no live range object), and
`writer.insertTextForm` / `writer.textFormSetPlaceholder` / `writer.textFormGetPlaceholder` / `writer.textFormSetKey`
/ `writer.textFormGetKey`. Text forms live in a command-owned `g_textForms` vector addressed by `(id, generation)`,
where the generation must equal the running command's `g_searchGeneration` (the same nonrecycling discipline as
slice 52); `beginUndoContext`/`endUndoContext` clear it on both the commit and rollback paths. `insertTextForm`
requires an unlocked command Undo context, refuses `placeholderFromSelection:true`, refuses a non-boolean
`keepSelectedTextInForm`, sets `PlainText=true`, and when `keep==false` clears the selection (`selection->setString("")`)
before inserting. `extension/js/api_shim.js` gains `ApiParagraph.GetRange(start,end)` → `ApiParagraphRange`
(`GetClassType`/`GetText`/`Select`), `ApiTextForm` (`SetPlaceholderText`/`GetPlaceholderText`/`SetFormKey`/`GetFormKey`,
following upstream's non-string/empty-string → `false` shape), and `ApiDocument.InsertTextForm`.

**Live gate (25.8.7.3, hooks off, candidate sha256 `89cf3d39…`).** `tests/test_writer_text_form.py` +
`tests/plugins/writer-text-form` seed `Hello {world} token here` and put the caret at the document start. The plugin
first asserts the contract in-command (`GetRange(6,13).GetText()=="{world}"`, refused `placeholderFromSelection:true`,
`GetClassType()=="textForm"`, `SetPlaceholderText("{world}")`→true and readback, `SetPlaceholderText("")`→false,
non-string `SetFormKey(42)`→false, final `SetFormKey("WORLDKEY")`). Through UNO the gate then requires exactly **one**
content control whose text is `{world}`, `Tag=="WORLDKEY"`, `ShowingPlaceHolder==true`, `PlainText==true`, the body
unchanged apart from `world`→`{world}`, exactly **one** Undo, and one Undo restores the seed and removes the control.
`{"writer":{"controlText":"{world}","tag":"WORLDKEY","showingPlaceHolder":true,"plainText":true,
"undoTitles":1,"restored":"Hello {world} token here"}}`, `writer_text_form: PASS`, `EXIT=0` (port 2801).
`node tests/test_api_shim.js` passes the new `GetRange`/`ApiTextForm` assertions.

**Negative control.** The promoted guard `73e56d7c…` exits **1** on the same gate
(`command|error|writer-text-form|TypeError: not a function`, port 2802) — no control is created and no Undo appears —
so the pass cannot come from a stale build.

**Regression battery (candidate, ports 2781-2790).** 10/10 PASS, `FAILURES=0`: `get-selected-text`, `text-pr-range`,
`calc-range-by-number`, `calc-add-comment`, `calc-denied-close`, `undo-redo`, `close-window`, `init-data-text`, plus
the two Writer gates `writer-range-color` and `writer-image-insert`.

**Limits — not claimed.** Writer only. The upstream form **key-sharing/sync model** is not reproduced (each control is
independent). `GetFormKeysByRole` (`M1497`) is **not** implemented. Checkboxes, comboboxes, dropdowns and date forms are
out of scope; only the text-form path is proven. `placeholderFromSelection:true` is refused and `keepSelectedTextInForm:true`
is not exercised by a gate. The placeholder is the control's own text, not a `PlaceholderDocPart`, because LO 25.8 drops
the latter over UNO. All results 25.8.7.3-only. `python3 tests/check_coverage.py` PASS → `DONE=19 MAPPED-LIMITED=112
TODO=1991` (`M0218 SetPlaceholderText`, `M0263 GetFormKey`, `M0277 SetFormKey`, `M0356 GetPlaceholderText`,
`M0676 InsertTextForm`, `M2122 ApiParagraph.GetRange` under **MLR-67**). `dist/` is still `73e56d7c…` (**not**
promoted); nothing committed.

## Slice 54: `rangeSelect` hardening (MLR-68), two slice-53 correctness fixes, packing hygiene (2026-12-05)

A retrospective challenge of slices 44–53 (two read-only sub-agents: architecture review + a cursor-measurement
probe) found that slice 53's `writer.rangeSelect` was **unsound**, plus two unexercised correctness holes and a
packing-hygiene gap. All are fixed and live-proven on LibreOffice **25.8.7.3** (Linux x86_64) only.

**Defect 1 — cursor steps vs UTF-16 offsets (High).** `writer.rangeSelect` moved a cursor with
`goRight(start)`, `goRight(end-start)`. Measured on 25.8.7.3 (probe ports 2921, `/tmp/ph-cursor-probe/`):
`XTextCursor.goRight` takes a **`sal_Int16`** (`XTextCursor.idl`), so an offset ≥ 32768 narrows silently —
`goRight(70000)` moved only `4464` and still returned `true` (a narrowed negative value `-1` moved `65535` on this
build — accidental, not reliable). A **surrogate pair** is two UTF-16 units but **one** step (`"A😀B"` prefix lengths
`0→1→3→4`; offset `2` is unreachable). An inline **`AS_CHARACTER` image** is zero characters but **one** step
(`"A<image>B"`: string `"AB"`, steps `0→1→1→2`, portions `Text A [0,1]`, `Frame "" [1,2]`, `Text B [2,3]`). A `false`
from `goRight` does not prove paragraph containment (past a final `"ABC"`, `goRight(4)` returns `false` but lands on
the end; with a following paragraph it returns `true` at that paragraph's start). `GetText()` used plain
`OUString::copy`, so `GetText()` and `Select()` disagreed about which text a range named — a plugin could read the
right token but select the wrong text and then replace it.

**Fix.** `writer.rangeSelect` resolves both offsets through the paragraph's **text portions**
(`writerParagraphChildren`), counting Unicode **scalars** inside each text portion and stepping the cursor in
`≤32767` chunks with a hard failure on a `false` step. An offset that **splits a surrogate pair** is refused in
**both** `rangeSelect` and `paragraphRangeText` (so the two ops agree on which ranges exist). A range whose interior
strictly contains an inline object is refused (no contiguous selection can cover both sides without including it).
Before the view selection moves, `cursor.getString()` is compared with `text.copy(start,end)`; a mismatch is a hard
error, so a wrong selection is never published. A range ending exactly on the paragraph end is allowed.

**Defect 2 — destructive delete before a failing insert (High, slice-53 hole).** `insertTextForm` cloned the view
cursor's **own** `XText` (which can be a header/footer/table cell) but inserted the control through the **body**; it
cleared the selection *before* `insertTextContent`. If insertion threw and a plugin caught the error, the command
could commit the deletion. **Fix:** refuse a selection whose `getText() != writerBody()` **before** deleting.

**Defect 3 — placeholder appended instead of replaced (Medium, slice-53 hole).** `textFormSetPlaceholder` selected
the field's contents and called `insertString(..., false)`. The UNO `XSimpleText.insertString` contract inserts **at
the range start** for `false`; a second `SetPlaceholderText` would concatenate. The slice-53 gate only set the
placeholder on an empty form. **Fix:** `insertString(..., true)` replaces; the in-command fixture now sets it twice
and reads only the second value.

**Process fix.** `scripts/pack.sh` honours `PH_DIST_DIR` (default `<repo>/dist`). Candidate builds now go to a
private directory, so the canonical `dist/` artifact is never transiently deleted and recreated during development;
promotion into `dist/` is a separate, explicit step.

**Gates (all 25.8.7.3).** `node tests/test_api_shim.js` **PASS** — the slice-53 report claimed `GetRange`/`ApiTextForm`
Node assertions but `tests/test_api_shim.js` had none; this slice adds them (`ApiParagraph.GetRange` validation,
`ApiTextForm` setters/getters, upstream-contract refusals). `python3 tests/check_coverage.py` **PASS** →
`DONE=19 MAPPED-LIMITED=112 TODO=1991` (unchanged; this is hardening, no new coverage rows). `bash
scripts/run_stage_tests.sh` **RESULT: PASS**. `git diff --check` exit 0 (only the pre-existing `docs/API_USAGE.csv`
CRLF warning). Hooks-off rebuild + `PH_DIST_DIR=/tmp/ph-dist-slice54 bash scripts/pack.sh` → candidate
`/tmp/ph-dist-slice54/pluginhost-linux_x86_64.oxt` `eaac4d29…`; `dist/` still `73e56d7c…` after pack.

**Live gate (candidate `eaac4d29…`, port 2937).** `tests/test_writer_text_form.py` + `tests/plugins/writer-text-form`
now seed three extra paragraphs — `A😀B`, `A\tB`, and 40000 `x` — and assert in-command `GetRange(0,1)=="A"`,
`GetRange(1,3)==emoji`, `GetRange(3,4)=="B"`, the tab slice, and that the 40000-char tail slice equals JS `slice`;
a split-pair `GetRange(2,4).GetText()` is **refused**; after `GetRange(1,3).Select()` the UNO **view cursor** reads
back exactly the emoji. The original form assertions still hold: exactly one content control, text `{world}`,
`Tag=="WORLDKEY"`, `ShowingPlaceHolder=true`, `PlainText=true`, one Undo, one Undo restores the seed. Result:
`{"writer":{"controlText":"{world}","tag":"WORLDKEY","showingPlaceHolder":true,"plainText":true,
"undoTitles":["Plugin command #1"],"restored":"Hello {world} token here"}}`, `writer_text_form: PASS`, `EXIT=0`.

**Negative control.** The promoted guard `73e56d7c…` exits **1** on the same gate
(`command|error|writer-text-form|TypeError: not a function`, port 2940) — no control, no Undo — so the pass comes
from the new code, not a stale build.

**Regression battery (candidate, ports 2941-2951).** Adds the previously omitted `writer-search-color` owner (the
slice-53 battery reused slice-52's list and skipped it): `get-selected-text`, `text-pr-range`,
`calc-range-by-number`, `calc-add-comment`, `calc-denied-close`, `undo-redo`, `close-window`, `init-data-text`,
`writer-range-color`, `writer-image-insert`, `writer-search-color`. First run 10/11 with `get-selected-text` failing
on a harness-side `RuntimeException: Couldn't convert <traceback object ...>` (the test process, not the product);
`get-selected-text` **PASS on isolated re-run** (port 2952, `EXIT=0`) → effective **11/11**.

**Limits — not claimed.** Writer only. Selecting a range that would span an inline object is refused (not
approximated). Nested content controls and multi-paragraph ranges are not addressed. This slice adds no new coverage
rows and does not change marketplace compatibility claims. All results 25.8.7.3-only. `dist/` is still `73e56d7c…`
(**not** promoted); nothing committed.

## Slice 55: content-control read + navigation with a host-owned token identity (MLR-69) — 2026-12-05

The pinned `example_work_with_content_controls_tags` / `_navigation` examples drive four content-control members
through the **legacy** dispatch (`Asc.plugin.executeMethod` with no callback, answered via `onMethodReturn` +
`Asc.plugin.info.methodName`) and an opaque `InternalId`. LibreOffice 25.8 does not supply that id: the `Id`
property repeats (three distinct controls all read `Id==0`) and index/offset shift on every edit, so returning `Id`
or a live index would navigate to the **wrong** control after an edit.

**Mapping (Writer only).** A document-scoped, **weak-reference** token registry mints `cc<N>` per live control; tokens
are monotonic, never reused, keyed by the `XComponent`, and a stale/unknown token is refused (never resolved to a
different control). `GetAllContentControls` enumerates `XContentControlsSupplier`, which includes **table-cell**
controls a body paragraph walk misses, and returns `{InternalId, Id, Tag}`. `GetCurrentContentControl` returns the
token whose control range contains the view cursor via `XTextRangeCompare.compareRegionStarts`, skipping a control in
a different story. `SelectContentControl` selects the whole range; `MoveCursorToContentControl(id,isBegin)` collapses
the caret at start (default `isBegin=true`) or end. Select/move address the control as an **`XText`** (its own story)
using two **distinct** inner cursors. `extension/content/runtime.js` gained the legacy `onMethodReturn` dispatch
(explicit callback still wins and is never double-delivered).

**Defect found and fixed mid-slice (the reason the gate exists).** The first implementation selected/collapsed through
the anchor's `getStart()`/`getEnd()`. Those are **boundary points outside** the inner story, so `SelectContentControl`
collapsed to the control start and `PasteText("REPLACED")` produced `FIRSTREPLACED` (insert *before* the control)
instead of replacing it. A second aliasing defect (one cursor reused for both endpoints, so moving `end` moved `start`)
was also caught. Both are fixed by two distinct inner-story cursors. Two further failures were **test** bugs, not host
bugs, now corrected: the settle predicate accepted the pre-paste `SECOND-CONTROL` (race), and two substring assertions
(`"SECOND-CONTROL" not in body`, `body.endswith("tail")`) could never pass against the correct result / a body that
also contains the table cell.

**Gates (all 25.8.7.3).** `node tests/test_runtime.js` **PASS** (legacy dispatch: concurrent requests keep their own
`methodName`; explicit callback does not also call `onMethodReturn`). `node tests/test_api_shim.js` **PASS**.
`python3 tests/check_coverage.py` **PASS** → `DONE=25 MAPPED-LIMITED=112 TODO=1986` (was `DONE=19 … TODO=1991`;
adds M0789, M0958, M2091, M2093, M2111 + a new `MoveCursorToContentControl` row). `git diff --check` exit 0 (only the
pre-existing `docs/API_USAGE.csv` CRLF warning). Hooks-off rebuild (`PH_TEST_HOOKS=OFF bash scripts/build.sh` →
2.3 MB `pluginhost.so`); `PH_DIST_DIR=/tmp/ph-dist-slice55c bash scripts/pack.sh` → candidate
`b8ee429eeea03c86fcfda11cb98d53269ed928514a1c36c86113aef3915278ef` (a trace-free rebuild of the same
source; an earlier instrumented build `e5ae7328…` passed identically).

**Live gate (candidate `b8ee429…`, port 2905; identical code path first passed on the `e5ae7328…` instrumented
build, port 2902).** `tests/test_writer_content_controls.py` +
`tests/plugins/writer-content-controls` seed two body controls (both `Tag "dup"`, so a token provably is not the Tag)
and one table-cell control, then drive the whole chain through the **legacy** dispatch only and read the document back
through UNO. Result: `writer_content_controls: PASS`, `EXIT=0`,
`{"bodyControls":["REPLACED","SECONDSECOND-CONTROL"],"cellControls":["CELL"],"undoTitles":["Insert $1","Insert $1"]}`
— all three controls listed (the cell proves the supplier path), body controls replaced in the right order and the
right target, the cell control untouched, the `" tail"` neighbour after control #1 preserved, and **exactly 2** Undo
 actions (the two pastes; both navigations and the select add none). A method trace confirmed all seven calls returned
 success and `GetCurrentContentControl` resolved to the just-pasted `cc1`.

**Negative control.** The promoted guard `73e56d7c…` exits **1** on the same gate
(`protocol|method-error|GetAllContentControls|method not supported: GetAllContentControls`, port 2903; run against the
logic-equivalent `e5ae7328…` build, then `b8ee429…` re-gated PASS on port 2905); the document
stays at `['CELL','FIRST','SECOND-CONTROL']`, so the pass comes from the new code, not a stale build.

**Regression battery (candidate `/tmp/ph-dist-slice55b`, ports 2991-2993).** `writer-search-color`,
`writer-text-form`, `get-selected-text` — **3/3 PASS** (`EXIT=0` each; note the requested `writer-selected-text`
plugin does not exist, so `get-selected-text` is the matched substitute).

**Limits — not claimed.** Writer only. No native stable `InternalId` exists, so tokens are host-local (a reopened file
is a new `XComponent` and a fresh token sequence). The runtime does not implement upstream's `isWaitMethod` queue;
concurrent legacy requests are each answered by id. A stale select followed by an *unawaited* upstream paste is not
specially guarded. Nested controls and cross-control selections are not addressed. Supplier enumeration cost is
analytic only (`O(C^2 log C)` worst case) and unmeasured. `dist/` is re-verified at `73e56d7c…` (**not** promoted);
nothing committed. All results 25.8.7.3-only; no marketplace-wide claim.

### Slice 55 correction: navigation stays edit-gated (permission review) — 2026-12-05

The first slice-55 cut put `SelectContentControl` / `MoveCursorToContentControl` in `isReadOnlyMethod()` so a
`document.read`-only plugin could navigate, matching ONLYOFFICE. Two independent reviews found that is **unsafe
against ADR-002's "never changes document content" guarantee**: both move the **live view cursor**, and in Writer,
moving the caret out of a table cell with pending number recognition can apply the cell format/value, append an Undo
action and set the modified flag **with no user input** (LO 25.8.7.3: `crsrsh` `EndAction` → `trvltbl` → `ndtbl`). The
fixture measured zero Undo only because it does not exercise that state — a native side effect, not an arbitrary
write, but enough that read-only must not reach it.

**Fix.** Both methods were removed from the read-only allowlist; they are edit-gated like `PasteText`. Pure readers
(`GetAllContentControls`, `GetCurrentContentControl`, and the other `Get*`/`CanUndo`/`CanRedo`) stay read-gated. This
deliberately deviates from ONLYOFFICE (a read plugin may move the live selection there) because re-targeting the
user's next edit under a read grant is exactly the residual risk ADR-002 forbids. `src/protocol_adapter.cxx`
`isReadOnlyMethod` is the authoritative list; the doc comment and ADR-002/MLR-69 were corrected (zero-Undo is a
fixture measurement, not a general guarantee; only `SelectContentControl` uses two inner cursors — `Move` uses one and
`GetCurrentContentControl` compares anchor ranges).

**New security regression.** `tests/plugins/writer-cc-readonly` declares **only** `document.read` and drives
`GetAllContentControls → GetCurrentContentControl` (allowed) then `MoveCursorToContentControl → SelectContentControl →
PasteText` (all must be denied). `tests/test_writer_cc_readonly.py` asserts two pure reads are **not** denied, all
three gated calls **are** denied with `protocol|denied|…|executeMethod|<method>|<args>|needs document.edit`, the
seeded control text is unchanged, and the Undo stack is empty. `SelectContentControl`/`Move` also stay green in the
main `writer_content_controls` gate, whose fixture grants both permissions. To make denials auditable per method, the
`protocol|denied` line now appends the method name **and the encoded arguments** for `executeMethod` (raw
`callCommand`/`command` keep the shorter shape); `tests/test_stage12.py` was updated for the new shape.

**Live evidence (LibreOffice 25.8.7.3, isolated profile, `dbus-run-session -- xvfb-run`).**

| Gate | Build | Result | Key log |
|---|---|---|---|
| `writer_cc_readonly` | `8ee50e7b…` (hooks off) | PASS, `EXIT=0` (port 2912) | `executeMethod\|MoveCursorToContentControl\|["cc1",true]\|needs document.edit`; text unchanged; Undo empty |
| `writer_content_controls` | `8ee50e7b…` | PASS, `EXIT=0` (port 2913) | `{"undoTitles":["Insert $1","Insert $1"]}` |
| negative control | guard `73e56d7c…` | `EXIT=1` (port 2914) | old shape `executeMethod\|needs document.edit` — the arg assertion cannot match the old build |
| `test_stage12` | `7d4532f6…` (hooks on, port 2915) | PASS | `denied\|hello-readonly\|executeMethod\|PasteText\|["changed"]\|needs document.edit`; `readonly_replies` round-trip |

Static gates re-run after the argument-log change: `test_runtime` PASS, `test_api_shim` PASS, `check_coverage` PASS
(`DONE=25 MAPPED-LIMITED=112 TODO=1986`), `git diff --check` exit 0. `dist/` was re-verified at `73e56d7c…` and
**not** promoted; nothing was committed.

## Slice 56: refuse commands without rollback and target the Writer paragraph receiver — 2026-12-06

**Native.** `beginUndoContext()` now reports whether it opened the document's Undo context. If the manager is absent
or locked, `CommandEngine::run` refuses the command before evaluating the plugin script and logs
`command|rejected`. Calc `PasteText` also refuses before writing if it cannot open its own context.

**Writer shim.** A successful live `ApiParagraph.Delete()` advances the shim's deletion generation (`writerEpoch`).
A handle from an older generation returns `false` from `Delete()`; guarded writes such as `AddText` throw before
native dispatch. Live `AddDrawing` appends to its receiver via `writer.insertRunAt(index, null, [{image}])`, not the
current caret. Detached image insertion is unchanged.

**Live gate.** `tests/test_command_rollback.py` + `tests/plugins/command-rollback-refused`, candidate
`/tmp/ph-dist-57/pluginhost-linux_x86_64.oxt`, SHA-256 `bdfffef74ee6acea5ce83316850ac569a0f1eeda94d732dee3f09c4840d4c523`.
The same Writer fixture attempts an edit and throws; the negative control unlocks the manager on the same build.

| Gate | Build | Result | Key log |
|---|---|---|---|
| `command_rollback` (locked) | `bdfffef7…` | PASS (port 2920) | `command\|rejected\|command-rollback-refused\|CommandRejected: the document's undo history is busy; retry once the running command finishes`; body unchanged; no Undo titles |
| unlocked control | `bdfffef7…` | PASS (port 2920) | `command\|error\|command-rollback-refused\|Error: ordinary writer command failed`; edit rolled back; body unchanged; no Undo titles |

**Regression controls on the same candidate** (`bdfffef7…`, hooks off): `paragraph_delete` PASS (port 2921,
body `ALPHAPASSED`, one Undo restores the paragraphs), `paragraph_index_insert` PASS (2922),
`writer_image_insert` PASS (2923, detached `CreateImage`→`InsertContent` path), `undo_redo` PASS (2924),
`search_replace_live` PASS (2925, body `Grace Hopper 12 St James SquarePASSED`), `paste_text` PASS (2926).

**Static gates.** `node tests/test_api_shim.js`, `node tests/test_runtime.js`, `python3 tests/check_coverage.py`
(`DONE=25 MAPPED-LIMITED=112 TODO=1986` before the slice-57 correction) and `git diff --check` passed. The
stale-handle and live-receiver dispatch checks are shim unit tests, not live Writer or Calc proof. No new API
coverage is claimed. `dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (**not** promoted).

## Slice 57: audit-driven paragraph-identity hardening and a truthful coverage count — 2026-12-06

Two independent audits read the whole shim and the records. Slice 56's guard was correct but its blast radius was
overstated in the record, and two coverage rows claimed SDK receivers that do not exist.

**Correctness fixes (shim, `extension/js/api_shim.js`).**
- `AddDrawing` marked the image used *before* validating the receiver or confirming the native insert, so a refused
  insert burned the image. It now sets `_added` only after the detached append or a successful native insert; a
  native `false` returns `null` and the same `ApiImage` can be retried.
- `GetElement` accepted any number and the native writers truncate (`getEnd()` on `floor(i)`), so `GetElement(0.5)`
  edited paragraph 0. It now requires a non-negative integer. The upper bound is deliberately **not** enforced:
  `GetElement(count)` is upstream's create-new handle.
- `ApiParagraph.Select()` and a range's `Select()` are the one non-edit view mutation that can retarget a caller's
  next paste. `Select` now passes the generation guard, and `GetRange` carries the epoch into `ApiParagraphRange`,
  whose `Select` refuses once the owning paragraph was deleted.
- `AddText` coerces `String(text)` **before** the freshness check so a plugin's `toString()` cannot run between the
  check and the native append.

**Coverage correction.** `M0789`/`M0958` were relabelled `executeMethod` and marked DONE, but no SDK receiver exists
(`api_shim.js` has no `GetAllContentControls`/`GetCurrentContentControl` method); the implemented plugin transport
is already `M2091`/`M2093`. They are restored to `method … TODO` rows matching HEAD. The gate now reports
**`DONE=23 MAPPED-LIMITED=112 TODO=1988`** (2123 rows), not 25/112/1986. Six further DONE rows name a receiver
(`ApiDocument`/`ApiWorksheet`/`ApiTextPr`) though the shim implements them on the root `Api`; that is a metadata
attribution issue, not missing functionality, and is not changed here.

**Records.** ADR-003 MLR-45 states the generation guard and its coverage boundary (a structural edit outside a
same-realm shim `Delete` — CR text, a joining `InsertContent`/`InsertTextForm`, host Undo, another plugin — does not
advance the counter). MLR-65 now separates the live-proven detached image path from the unit-proven live-receiver
path. `FULL_API_STATUS.md` carries the corrected count.

**Static gates.** `node tests/test_api_shim.js` PASS (new regressions: refused-drawing retry, stale `Select`, stale
derived-range `Select`, fractional/negative/non-numeric `GetElement`), `node tests/test_runtime.js` PASS,
`python3 tests/check_coverage.py` PASS `DONE=23 MAPPED-LIMITED=112 TODO=1988`, `git diff --check` exit 0.

**Live re-validation.** Hooks-off rebuild (the native `.so` is unchanged — every slice-57 edit is in the shim) and
`PH_DIST_DIR=/tmp/ph-dist-58` pack → candidate `ac9838c6e579b1da6f414370a3363eccfd64018f3cb10ce2cb7e01a8ed1a6677`.
All seven gates pass on it: `command_rollback` (2930), `paragraph_delete` (2931), `paragraph_index_insert` (2932),
`writer_image_insert` (2933), `undo_redo` (2934), `search_replace_live` (2935), `paste_text` (2936), each `EXIT=0`.

**Not claimed.** No live Writer gate for the live-receiver `AddDrawing` anchor, for stale selection/range, or for a
structural edit made outside a shim `Delete`; those are shim-unit or source-level conclusions. The headless
`tests/run_member.py` (`src/test_runner.cxx:82-85`, unbound session) remains broken and unfixed.
`dist/` remains `73e56d7c…`, **not** promoted; nothing was committed.

## Slice 58: Writer paragraph handles are generation-guarded across `callCommand` boundaries — 2026-12-06

The slice-56/57 `writerEpoch` guard advanced only on a successful shim `Delete()` **inside one command**. The
QuickJS realm is cached per session (`engineFor`, `src/command_engine.cxx:128`), so a paragraph handle saved in
command A stayed valid in command B. If the paragraph structure changed between commands — a host Undo/Redo,
another plugin's edit, or a joining insert — the old ordinal silently named a **different** paragraph, and a stale
`Delete()`/`AddText` would edit it. No live gate exercised that cross-command path.

**Fix (shim + engine).**
- `extension/js/api_shim.js` now ends with `return function advanceWriterEpoch() { writerEpoch = {}; };`. The IIFE's
  evaluation result is a **private rotator** — not a plugin-visible global. `writerEpoch` is an object so replacing
  it cannot revive a stale handle.
- `CommandEngine::run` (`src/command_engine.cxx:209`) retains that function in `Engine::rotateWriterEpoch` and calls
  it once at **every** command entry, before `Asc` setup and before any plugin code. Fail-closed: a missing,
  non-callable, or throwing rotator rejects the command (`CommandRejected: the Writer handle epoch could not be
  advanced; reload the plugin panel`) instead of running unguarded. `dispose()` frees it.
- Intra-command bumps stay conservative and **post-success only** — after a successful `Delete`, `InsertTextForm`,
  `SetPlaceholderText`, `InsertContent` (all three routes), `ReplaceTextSmart` Writer branch, and `SearchAndReplace`.
  A **refused** call does not bump, so a fixture that keeps a range across a refused `InsertTextForm` stays valid.
- `ApiParagraph.AddText` and `ApiRun.AddText` now strip `\r` (mirroring upstream `CRun.AddText`); a CR can no longer
  split a paragraph and shift the ordinals the live handles address.

**Live proof through UNO (hooks off, LO 25.8.7.3).** New fixture `tests/plugins/writer-command-handles` +
`tests/test_writer_command_handles.py`. Seed `ALPHA / BRAVO / CHARLIE`; command A deletes `ALPHA` and then captures
a handle to the paragraph now at index 1 (`CHARLIE`); the page issues `executeMethod("Undo")` so index 1 is `BRAVO`
again; command B reuses the retained handle and then writes with a fresh one.

| Gate | Build (sha256) | Port | Result | Observed |
|---|---|---|---|---|
| `writer_command_handles` | `91d134f3…` (guarded) | 21024 | PASS, `EXIT=0` | body `ALPHA / BRAVOPASSED / CHARLIE`; stale `Delete()===false`, stale `AddText`/range `Select` throw `/stale/`; two `command\|ok`; one Undo action restores `ALPHA / BRAVO / CHARLIE`; then no Undo left |
| red control, same gate | `ac9838c6…` (no `advanceWriterEpoch`) | 20933 | FAIL, `EXIT=1` | `command\|error … a handle from an earlier command must answer false, not delete the paragraph now at its ordinal` — the stale `Delete()` returned `true`; the failed command rolled back |

The red control is the decisive evidence: the fixture distinguishes the builds, and the unguarded build really does
delete the wrong paragraph (and is then rolled back). The earlier guarded run failed only because my own expectation
was wrong (it omitted `CHARLIE` and expected two Undo titles); the independent Astra-xhigh challenger caught both, and
source (`document_bridge.cxx:845`, `api_bridge.cxx:2906`) confirms `executeMethod("Undo")` creates no title while each
command opens exactly one.

**Regression battery on the guarded build** (`91d134f3…`, hooks off, distinct ports 21001-21007): `paragraph_delete`,
`writer_image_insert`, `undo_redo`, `search_replace_live`, `paste_text`, `writer_text_form` PASS. `command_rollback`
passed twice on clean reruns (21022, 21023), but failed once in the batched loop (21006) with
`CommandRejected: the document's undo history is busy` and **no test-level assertion**; that one-off is recorded as an
unexplained harness/timing failure, not scored as a stable pass. `command_rollback` also PASSes on its own builds at
other ports, so the failure is not deterministic.

**Static gates.** `node tests/test_api_shim.js` PASS (slice-58 block: rotator is private, cross-command stale
`Delete`/`AddText`/range `Select`, fresh-handle write, `InsertTextForm` invalidation, refused-form compatibility, CR
stripping), `node tests/test_runtime.js` PASS, `python3 tests/check_coverage.py` PASS
`DONE=23 MAPPED-LIMITED=112 TODO=1988`, `git diff --check` clean (benign CRLF note for `docs/API_USAGE.csv` only).

**Not claimed.** No native structural stamp: an external edit (or a same-command structural change the conservative
bumps miss) between a handle's resolution and use within the *same* command is still not tracked by the JS counter.
Raw `__ph_call` callers bypass the shim entirely. `writer-text-form`'s retained-range-across-a-*refused*-`InsertTextForm`
path is green by construction (bump only after success) and is covered by its own gate, not claimed as a new guarantee
here. Text Highlighter (`GetCore`/`SetLanguage`/`GetLanguage`/`SetHighlight`) is deferred to slice 59. Headless
`tests/run_member.py` (`src/test_runner.cxx:82-85`) remains broken. `dist/pluginhost-linux_x86_64.oxt` remains
`73e56d7c…` (**not** promoted); nothing was committed.

## Slice 59: pinned ONLYOFFICE Text Highlighter — `CharHighlight`, document-language Core, and a command-owned Undo (MLR-70) — 2026-12-06

Slice 58 deferred Text Highlighter (`GetCore`/`SetLanguage`/`GetLanguage`/`SetHighlight`) because the pinned plugin
could not even reach its Apply: the receiver order is
`doc.GetCore() → core.SetLanguage("fr-FR") → core.GetLanguage() → doc.GetRangeBySelect() →
Api.CreateTextPr().SetHighlight(color) → per-hit/selection SetTextPr(…)`, and the host had none of those three
members plus no undoable metadata write. Three read-only proposals (highlight mapping, language+undo, slice ranking)
were consolidated into **one** slice, because LO 25.8 records **zero** Undo titles for a metadata-only write
(measured probe) — so the highlight and the metadata must ride one command-owned Undo or a plugin's single
`executeMethod("Undo")` would leave the language changed.

**Shim (`extension/js/api_shim.js`).**
- `ApiTextPr.SetHighlight(name)`: 16-name upstream palette packed to `0xRRGGBB`, lowercase `"none"` clears (`-1`),
  case-insensitive, unknown name **keeps the prior value** (upstream `switch` falls through), non-string throws,
  returns `this`. Wired into the `ApiParagraph` generic setter loop too.
- `ApiCore()` + `ApiDocument.GetCore()`: `SetLanguage(tag)` (BCP-47 `lang[-REGION]` shape check, returns `undefined`
  like upstream `:32945`) and `GetLanguage()`, both delegating to new native ops. No stale page cache.

**Native (`src/api_bridge.cxx`).**
- `highlight` branch in `applyTextPropertySet`: integer `-1..0xFFFFFF` → **`CharHighlight`** (distinct from
  `CharColor` foreground and `CharBackColor` shading).
- `writer.getCoreLanguage` / `writer.setCoreLanguage`: `XDocumentPropertiesSupplier → XDocumentProperties.Language`;
  Writer-only (Calc refuses); equal-locale = no-op; `requireCommandUndo()` runs **before** the write; on
  `addUndoAction` failure the prior `Locale` is restored.
- `LanguageUndoAction` (`cppu::WeakImplHelper1<XUndoAction>`, weak model ref, whole-`Locale` before/after,
  `UndoFailedException` on a disposed target) registered inside the open `Plugin command #N` context.
- `parseLanguageTag`: 2–3 letter language + optional 2-char region (upper-cased); script/variant refused, never
  truncated.

**Independent review, then corrections (all re-measured).** A read-only Astra-xhigh challenger read the shipped
slice and found four real defects, all now fixed:
1. `SetHighlight` threw on a non-string / missing argument. Upstream returns `this` and keeps the previous value
   (ADR-003 rule 9 forbids throwing where ONLYOFFICE returns a value). The setter is now a no-op for those cases.
2. The JS language-tag regex (`^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$`) accepted tags the native parser refuses
   (`zh-Hant`, `es-419`, `fr-A1`, `sr-Latn-RS`). It is now `^[A-Za-z]{2,3}(-[A-Za-z]{2})?$`, exactly matching
   `parseLanguageTag`, so a tag is never accepted then refused mid-command.
3. `GetLanguage` reported `"qlt"` for a tag LO stores as `Language=="qlt"` + full tag in `Variant` (`Locale.idl`,
   since 4.2). It now returns the stored tag verbatim.
4. The Writer scope check was a Calc-only exclusion; it is now a positive `XTextDocument` check (also rejects
   Impress/Draw, which have no `XDocumentProperties.Language`). The gate also now seeds a pre-existing green
   highlight on the untouched gap (so "the gap survived" is non-vacuous) and re-reads the header **after** Apply
   (the pre-Apply read made the scope assertion vacuous).

The corrected candidate `/tmp/ph-dist-59b/pluginhost-linux_x86_64.oxt` sha256 `4e21299d…`, `.so` 2,347,760 bytes.
Fixture `tests/plugins/writer-text-highlighter` + `tests/test_writer_text_highlighter.py`.

| Gate | Build (sha256) | Port | Result | Observed |
|---|---|---|---|---|
| `writer_text_highlighter` | `4e21299d…` (candidate) | 21100 | PASS, `EXIT=0` | `yellowCount=15`, `lang=fr-FR`, `undoTitles=1`; seed green on the gap preserved; full per-char `CharHighlight` vector = baseline except the 3 body hits; shading/foreground/post-Apply header unchanged; one Undo restores `en-US` **and** baseline vector; Redo replays both |
| red control, same gate | `73e56d7c…` (promoted `dist/`) | 21101 | FAIL, `EXIT=1` | `TypeError: not a function`; metadata stayed `en-US` (the seed `en-US` was never changed) |

The red control is decisive: the fixture distinguishes the builds, so the PASS cannot come from a stale artifact or
an API reply alone.

**Separating the metadata claims (new gate).** The combined highlighter gate cannot tell an *equal-language no-op*
apart from a write that merely shares the command entry, so `tests/test_writer_core_language.py` +
`tests/plugins/writer-core-language` isolate them in two chained commands: command 1 sets the same language
`en-US` and then calls `SetLanguage("zh-Hant")` (must throw in the shim, write nothing); command 2 makes the real
`de-DE` change.

| Gate | Build (sha256) | Port | Result | Observed |
|---|---|---|---|---|
| `writer_core_language` | `4e21299d…` (candidate) | 21401 / 21402 | PASS, `EXIT=0` | baseline `en-US`; after both commands metadata `de-DE` with **exactly one** committed entry, `Plugin command #2`; one Undo restores `en-US`. The equal-language call and the refused `zh-Hant` left **no** entry, so neither wrote |
| red control, same gate | `73e56d7c…` (promoted `dist/`) | 21403 | FAIL, `EXIT=1` | `command\|error … TypeError: not a function` (`doc.GetCore()` does not exist), so the gate cannot pass on the stale build |

**Regression battery on the candidate** (`4e21299d…`, hooks off, distinct ports): `writer_search_color`,
`get_document_lang`, `paragraph_delete`, `text_pr_range`, `command_rollback` — all `EXIT=0`. Static:
`node tests/test_api_shim.js` PASS (slice-59 block: palette, chaining, clear, `unknown`/`NONE`/`constructor` cases,
non-string/absent no-op parity, paragraph setter, hit + selection payload vectors, GetCore/SetLanguage/GetLanguage,
script/variant refusal-no-native-call),
`node tests/test_runtime.js` PASS, `python3 tests/check_coverage.py` PASS
`DONE=23 MAPPED-LIMITED=116 TODO=1984`, `git diff --check` clean. Coverage: `M0072/M0163/M0185/M0241 →
MAPPED-LIMITED, MLR-70`; `M0651 GetHighlight` stays TODO; `ApiCore` added to `KNOWN_CLASSES`, `"MLR-70": {"word"}`
to `SCOPED_MLRS`.

**Not claimed.** No real-plugin AT-SPI click-through of the marketplace texthighlighter: the fixture mirrors that
plugin's receiver sequence, it does not drive the shipped panel. `GetHighlight` has no reader yet (`M0651` TODO), so
a plugin cannot read the applied colour back. A non-collapsed *selection* highlight and a `"none"`/No-Fill clear of
an existing highlight are covered only by the shim unit test's payload vector, not by a live document read.
Save/reopen persistence of `dc:language` is not measured (the `qlt` fix and the undo round-trip are proven in the
live process, not across save/reopen). Calc/PDF/Impress are not covered (Calc/Impress are *refused* by the positive
`XTextDocument` check, not exercised for a useful result). Slice-58's `command_rollback` batched-loop intermittent
stays recorded as an unexplained harness/timing failure. `dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…`
(**not** promoted); nothing was committed.

## Slice 60: Calc `ApiRange.GetFormula` — the pinned Serbian Text Converter keeps a formula a formula (MLR-71) — 2026-12-06

> **Correction (same day, adversarial review).** The first cut below mapped *every* cell through UNO
> `XCell.getFormula()` and claimed that was upstream's `GetValue2` fallback. It is not. Re-measured on 25.8.7.3, that
> path apostrophe-escapes numeric-looking TEXT (`"007"` → `"'007"`, `"'007"` → `"''007"`), returns VALUE `1e20` in
> LO `General` form (`1E+020`) instead of a JS number, and returns a **matrix** formula as `"{=A3*2}"` — no leading
> `=`, so a plugin misclassifies it. The shipped fix is type-aware: FORMULA → `XCell.getFormula()` with `{…}`
> normalised, non-formula → the raw `getDataArray` value through `jsonFromAny`. A second, shared defect
> (`ou.toUtf8().getStr()` truncating at an embedded NUL in 15 call sites) is fixed at the owner `utf8FromOUString()`
> in `src/utf8.hxx`. Corrected build: `/tmp/ph-dist-60d/pluginhost-linux_x86_64.oxt`
> (sha256 `c11a81b3b21452960839ae5b8456b27b6fcb02ec81cff7edb14eb1bf1671969e`, `.so` 2,348,224 bytes). The gate now
> asserts the exact T1–T7 contract (`string:"007"`, `string:"'007"`, `number:42`, `string:"=T3*2"`, `string:""`,
> `string:"=1+2"`, `string:"Hello"`) plus a full Undo/Redo region round-trip; the physical gate anchors its AT-SPI
> click path and compares full before/after/undo/redo snapshots. Numbers in the section below are the original
> first-cut measurements, kept for history; the corrected re-run numbers follow them.

The pinned **Serbian Text Converter** (marketplace commit `82f3349…`, fetched to `/tmp/pinned-plugins/`, unmodified)
is the first real plugin whose **cell path** reaches `ApiRange.GetFormula` (`code.js:339`, inside `ForEach`). Upstream
reads `GetFormula()`/`GetValue()` per cell, treats a value whose formula starts with `=` as not convertible, then
`SetValue`s the planned updates. Before this slice the shim had no `GetFormula`; the plugin caught the resulting
`TypeError` and substituted `""`, so a formula cell was misclassified as literal text and `SetValue` **flattened** it
— a data-loss path.

**Red control, reproduced first.** `tests/plugins/calc-formula-read` (a fixture mirroring that path exactly) +
`tests/test_calc_formula_read.py`, hooks off, port 21502, on the slice-59 hardened candidate
`/tmp/ph-dist-59b/pluginhost-linux_x86_64.oxt` (sha256 `4e21299dc00ae3a69df63ebe544c0f367bb3eb9230c87edf22d8afca96f26c72`,
`.so` 2,347,760 bytes): B2 converted to Latin `Žena` (proving the fixture ran), **C2 flattened to TEXT** with
`formula="Žena"`, string `Žena`; the unselected D2=42/E2 sentinel untouched; one Undo title. Gate failure text:
`Formula cell C2 was flattened or rewritten: {'type': 'TEXT', 'formula': 'Žena', 'string': 'Žena'}`.

**Shim (`extension/js/api_shim.js`).** `ApiRange.GetFormula()` immediately after `GetValue`: no-args enforced
(`TypeError` otherwise), single native call `calc.getFormula(sheet, addr)`; no second formatting pass, because the
native read already carries the upstream fallback value.

**Native (`src/api_bridge.cxx`).** New `calc.getFormula` op after `calc.getRange`: `rangeOf` resolves the address,
`checkedRangeSize` guards it, a multi-cell rectangle is refused loudly (`getFormula requires a single cell`), and
`XCell->getFormula()` is returned through `quoteJson`. It is a **read** — no undo/edit guards, Calc path only,
and `XCell` is the single owner of the contract (UNO returns the leading-`=` formula for a FORMULA cell, the original
text for TEXT, the formatted value for VALUE — exactly upstream's single-cell fallback to `GetValue2`,
sdkjs `cell/apiBuilder.js:11593`). No other member touched; no new object model.

**Static gates.** `node tests/test_api_shim.js` PASS (new block: formula `"=1+2"`/`"3"` text/number/empty round-trips,
multi-cell refusal, extra-argument `TypeError`), `node tests/test_runtime.js` PASS,
`python3 tests/check_coverage.py` PASS `DONE=23 MAPPED-LIMITED=117 TODO=1983` (M0650 `GetFormula` →
`MAPPED-LIMITED`, `MLR-71`, `"MLR-71": {"cell"}` in `SCOPED_MLRS`; rule text appended to
`docs/adr/ADR-003-mapped-limited-rules.md`), `git diff --check` clean.

**Green gate.** Same fixture on the slice-60 candidate
`/tmp/ph-dist-60/pluginhost-linux_x86_64.oxt` (sha256 `957d370ebe005f76f935a0cb7b1c7acc5fdbc94135f5ed14176fd20df49f953a`,
`.so` 2,348,000 bytes), port 21510: B2 TEXT `Žena`, C2 **FORMULA** `="Жена"` with displayed string `Жена`, D2 VALUE 42,
E2 sentinel intact, one Undo title, `command|ok|calc-formula-read`.

**Regression battery** on the same candidate, hooks off, distinct ports 21601–21607:
`writer_search_color`, `get_document_lang`, `paragraph_delete`, `text_pr_range`, `command_rollback`,
`calc_range_read`, `calc_active_cell` — all `EXIT=0` with fresh handshakes.

**Physical gate (the decisive one).** `tests/test_upstream_serbian_converter.py` (new) drives the **unmodified pinned
plugin** end-to-end in Calc: seeds B2 Cyrillic `Жена`, C2 FORMULA `="Жена"`, D2 42, E2 sentinel; selects B2:C2;
shows the PluginHost deck; waits for the plugin's fresh handshake; clicks the panel's enabled **Convert to Latin**
button through a real AT-SPI (`pyatspi`, `/usr/bin/python3.11` — the office interpreter has no `pyatspi`) +
`xdotool` pointer click. Assertions are on the document, never on a reply: B2 becomes TEXT `Žena`, **C2 stays a
FORMULA** `="Жена"` displaying `Жена`, D2/E2 untouched, exactly one Undo title; one Undo restores B2 and keeps C2 a
formula; Redo reconverts B2 with C2 still a formula. Run through
`PLUGINHOST_PLUGINS_DIR=/tmp/pinned-plugins/sdkjs-plugins/content PLUGINHOST_ATSPI_PYTHON=/usr/bin/python3.11
/tmp/ph-run-pinned.sh <port> serbian-text-converter tests/test_upstream_serbian_converter.py <oxt>`
(`ph-run-pinned.sh` is the standard live runner with the plugins dir made overridable).

| Gate | Build (sha256) | Port | Result | Observed |
|---|---|---|---|---|
| `test_upstream_serbian_converter.py` (physical click) | `957d370e…` (candidate) | 21622 | **PASS, `EXIT=0`** | `Converted: B2 TEXT 'Žena'; formula kept: C2 FORMULA '="Жена"' string 'Жена'`; 3× `command\|ok\|serbian-text-converter`; one Undo restores B2, Redo replays it, C2 a formula throughout |
| same physical gate, red control | `4e21299d…` (slice-59 hardened) | 21623 | **FAIL, `EXIT=1`** | `AssertionError: Formula cell C2 was flattened or rewritten: {'type': 'TEXT', 'formula': 'Žena', 'string': 'Žena'}` |

The red control is decisive at the **physical** level too: the same click that converts B2 flattens C2 without
`GetFormula`, and preserves it with it.

**Coverage records.** `M0650 GetFormula` → `MAPPED-LIMITED` under **MLR-71** ("Calc `ApiRange.GetFormula` reads one
cell; a multi-cell block is refused"); `tests/check_coverage.py` `SCOPED_MLRS["MLR-71"]={"cell"}`; gate counts now
`DONE=23 MAPPED-LIMITED=117 TODO=1983` (usage-weighted figures unchanged until the next recomputation).

**Not claimed.** Multi-cell `GetFormula` (refused, not approximated); arbitrary formula-dialect equivalence (the host
returns LO's spelling of the formula, which is the string it round-trips); Writer/Impress/PDF `GetFormula`;
other editors of the Serbian plugin (Writer path not exercised by this gate); whole-plugin marketplace compatibility.
`dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (**not** promoted); nothing was committed.

### Slice 60 correction — verified re-run on `c11a81b3…` (2026-12-06)

**Fixture gate, corrected contract** (`tests/test_calc_formula_read.py`, hooks off):
- **Red control**, pre-slice `/tmp/ph-dist-59b/…` (`4e21299d…`), port 21643: `FAIL` with the intended discriminator
  `Calc formula read gate failed (C2 formula flattened)`, A1 `PASSED B2="" C2="" error="TypeError: not a function"`
  — the plugin's own try/catch substituting `""` is visible.
- **Green**, corrected build `/tmp/ph-dist-60d/…` (`c11a81b3…`), port 21642: `PASS`. `Z1` read back byte-for-byte
  `{"numericText":"string:\"007\"","apostropheText":"string:\"'007\"","value":"number:42",`
  `"matrix":"string:\"=T3*2\"","empty":"string:\"\"","formula":"string:\"=1+2\"","plain":"string:\"Hello\""}`;
  `undo_clean: true`, `redo_clean: true`; B2 `TEXT Žena`, C2 `FORMULA '="Жена"'` string `Жена`, D2 `VALUE 42`,
  E2 sentinel.
- **Physical gate** (`tests/test_upstream_serbian_converter.py`), corrected build, port 21651: `PASS`. Recorded click
  path `frame:'Plugin Host' > filler > filler > scroll pane > document web:'Serbian text converter' > push
  button:'Convert to Latin'` (`EXTENTS 14,134 1137x41`); `Converted: B2 TEXT 'Žena'; formula kept: C2 FORMULA
  '="Жена"' string 'Жена'`; full before/after/Undo/Redo snapshots equal.
- **Regression battery** on `c11a81b3…`, ports 21661–21667: `calc_active_cell`, `calc_range_read`,
  `command_rollback`, `get_document_lang`, `paragraph_delete`, `text_pr_range`, `writer_search_color` — all `PASS`.

`dist/pluginhost-linux_x86_64.oxt` still `73e56d7c…`; the corrected build lives only in `/tmp/ph-dist-60d/`; nothing
committed.

## Slice 61: Writer floating image — `ApiImage.SetWrappingStyle("inFront")` for the pinned OnlyDraw stamp (MLR-72) — 2026-12-06

**Pinned caller.** OnlyDraw (`onlyoffice.github.io` @ `82f3349…`) inserts a 40x40 mm stamp at three Word call
sites (`content/onlydraw/scripts/code.js:862,914,968`):

```js
var oImage = Api.CreateImage(Asc.scope.imageUrl, 40 * 36000, 40 * 36000);
oImage.SetWrappingStyle("inFront");
oParagraph.AddDrawing(oImage);
oDocument.InsertContent([oParagraph]);
```

`CreateImage`/`AddDrawing`/`InsertContent` were already MAPPED-LIMITED (MLR-65). **`SetWrappingStyle` was the only
missing member**, so the pinned plugin threw `TypeError: not a function` and inserted nothing.

**Change.** Shim: `ApiImage.prototype.SetWrappingStyle(sType)` returns a **boolean** (upstream contract), accepts only
`"inline"`/`"inFront"`, returns `false` with no mutation for the other five upstream strings, and throws on a non-string;
the value is an **optional** `wrapping` key on the image segment, so an image that never calls it is unchanged. Native:
`insertImageAt(..., wrapping)` and a validation point in `insertSegmentsAt` that refuses an unknown value before any edit.

**Two corrections, both measured rather than inferred.**

1. *Anchor/wrap triple.* The first cut mapped `inFront` to `AT_PARAGRAPH` + `WrapTextMode_NONE` by reasoning from
   ONLYOFFICE's `WRAPPING_TYPE_NONE`. A synthetic DOCX oracle (`<wp:wrapNone/> behindDoc="0"` → LibreOffice's own
   "In Front of Text") read back through UNO on 25.8.7.3 gives **`AT_CHARACTER` + `Surround=THROUGH` + `Opaque=true` +
   `SurroundContour=false`**; `wp:inline` gives `AS_CHARACTER` + `DYNAMIC`. The host now copies the importer's triple.
2. *Cursor steps.* `insertSegmentsAt` hard-coded 1 cursor step per image when walking back for pass-2 formatting.
   Measured: inline = **1** step, anchored = **0** steps (text inserted on the same cursor lands immediately after an
   anchored frame). The old constant shifted pass 2 by one character and formatted the wrong text in any mixed
   text/image block that inserted text AFTER an **anchored** image (e.g. `[AA, inFront-image, BB]` marked `"A"`
   instead of `"B"`). Fixed at the owner as `wrapping == "inFront" ? 0 : 1`. This is **specific to floating
   images**: an image with no wrapping key is still `inline`, which correctly costs one step, so the pre-slice
   inline path was NOT broken and this change does NOT alter its step count. No position-specific off-by-one is
   established for an inline image at the start, end or between two inline images.

**Layout oracle (not a property read).** `tests/test_writer_image_wrap.py` first inserts a direct-UNO **inline control**
of the same 40 mm size and requires it to push the following paragraph down and Undo to restore it; only then does it
assert the fixture's floating image. Measured on 25.8.7.3 in a fresh document:

| measurement | value (1/100 mm) |
|---|---|
| `controlInlineDelta` (inline control moves the next paragraph) | **+3606** |
| `floatDelta` (floating `inFront` image moves the next paragraph) | **0** |
| floating graphic properties | `AT_CHARACTER` / `THROUGH` / `Opaque=true` / `4000x4000` |
| Undo titles after the command | exactly `1` |
| graphics after one Undo / after Redo | `0` / `1` |

**Runs.**

- Candidate `4abf0539…` (`/tmp/ph-dist-61/pluginhost-linux_x86_64.oxt`, `.so` 2,352,608 bytes): new gate
  `writer-image-wrap` **PASS** (`EXIT=0`, port 21673) with the numbers above.
- **Red control first:** deployed `dist` `73e56d7c…` (port 21674) → `command|error|…|TypeError: not a function`,
  0 graphics, 0 Undo titles — the gate fails loudly, as required.
- Pre-existing inline gate `tests/test_writer_image_insert.py` still **PASS** on `4abf0539…` (port 21680): the
  no-`wrapping` path is byte-identical and still `AS_CHARACTER`, sized 2540, one Undo.
- Regression battery on `4abf0539…` (ports 21691–21697): `calc_active_cell`, `calc_range_read`, `command_rollback`,
  `get_document_lang`, `paragraph_delete`, `text_pr_range`, `writer_search_color` — all **PASS**.
- Static: `test_api_shim` (incl. the new `SetWrappingStyle` dispatch / invalid-style / no-mutation / unset-shape block),
  `test_runtime`, `check_coverage` (`DONE=23 MAPPED-LIMITED=118 TODO=1982`), `py_compile`, `git diff --check` — PASS.

**Coverage.** `M0166 SetWrappingStyle → MAPPED-LIMITED, MLR-72` (`docs/API_COVERAGE.csv`), rule in `ADR-003`,
`SCOPED_MLRS["MLR-72"]={"word"}`.

**Not claimed.** The other five wrap strings; `SetWrappingStyle` on shapes/charts/tables or in slide/cell editors;
OnlyDraw's own UI gesture (its stamp path is reached through a multi-step canvas flow — double-click an image, draw on
the canvas, then the generated *insert* button — not a single button, so no physical AT-SPI gate is claimed; the pinned
API call sequence is what is proven); wider marketplace compatibility. `dist/` remains `73e56d7c…`, **not promoted**;
nothing committed.

## Slice 62: `insertSegmentsAt` pass-2 cursor steps count Unicode scalars; segment validation before any write — 2026-12-06

**Owner defect, found by the post-slice-61 adversarial review.** `src/api_bridge.cxx` `insertSegmentsAt` runs two passes:
pass 1 inserts every text/tab/lineBreak/image segment, pass 2 walks back over the block and formats each run's own
character range. Two defects:

1. **Pass 2 used UTF-16 length as a cursor-step count.** `inserted.getLength()` is `rtl_String` UTF-16 code units,
   but an `XTextCursor` counts Unicode **scalars**: a supplementary character (a surrogate pair, e.g. 😀) is two units
   and **one** position. The walk-back therefore overshot by one position per pair. Because the walk starts from the
   block end, the overshoot only *shows* when the block begins the document — with no preceding paragraph the extra
   step has nowhere to land, `goLeft` returns `false`, the cursor stays put, and the per-run selections slide one
   position: the bold run's selection swallows the following tab and the italic run loses its italic. Later in the
   body the overshoot lands on the previous paragraph's mark and the block's own weights stay correct.
2. **Validation ran after mutation.** `cursor->setString("")` (clearing a live selection) and earlier
   `body->insertString(...)` calls ran before a later segment's `wrapping`/image validation, so a caught `WriteError`
   could leave earlier edits committed. Every segment is now validated (and the pass-2 `steps` vector built) in one
   preflight loop **before the first document write**.

**Direct-UNO probe (25.8.7.3).** `"A😀B"` is 3 cursor positions, not 4: `goRight(1, expand)` selects `"A"`, then
`"😀"`, then `"B"`, then returns `false`; `goLeft(3)` from the end selects all of it. This is the measured contract
`scalarLength()` now mirrors (it is the same scalar walk MLR-68 already uses for paragraph endpoints).

**Fix.** `scalarLength(const rtl::OUString&)` counts Unicode scalars for text segments. The two cursor walkers
`goLeftChecked`/`goRightChecked` chunk the count at `INT16_MAX` and treat a `false` answer as a hard failure — the
`goLeft`/`goRight` `sal_Int16` narrowing is silent (the recorded `goRight(70000)` moved only 4464 and returned `true`),
so a long block would otherwise leave pass 2 formatting the wrong range.

**Gate.** `tests/plugins/insert-segment-steps` + `tests/test_insert_segment_steps.py` insert the block
`[run "A😀B" bold][tab][run "C" italic]` at the **start of an empty document** via `InsertContent` (so the block is the
first paragraph and the walk-back has no preceding paragraph), then read every character's `CharWeight` and
`CharPosture` through UNO. One Undo must restore the empty seed exactly.

**Red control (reproduced FIRST, on the slice-61 artifact `4abf0539…`).** Port 21724: the tab is bolded
(`char 3 '\t' CharWeight 150.0 != 100.0`) and `C` is not italic (`CharPosture NONE != ITALIC`) — the exact desync the
scalar miscount produces. The first draft of this gate selected a seed paragraph and re-inserted the block *after* it;
that shape passed on the red control, because the overshoot landed on the previous paragraph's mark. The gate was
rewritten to the document-start shape that genuinely fails pre-fix.

**Green (candidate `5548be2e…`, `/tmp/ph-dist-62/`, `.so` 2,353,256 bytes).** Port 21726: all five weights/postures
exact (`A/😀/B` = 150, `\t/C` = 100; only `C` ITALIC), one `Plugin command #1` Undo restoring the empty seed. Note:
`scripts/pack.sh` needs **`PH_BUILD_DIR`** too — a default-path pack staged the stale `build/pluginhost.so`, so the
first candidate OXT carried a Dec 6 13:31 binary; repacking with `PH_BUILD_DIR=/tmp/ph-build-62` produced the correct
`5548be2e…`.

**Corpus hygiene (same slice).** Joining `docs/API_USAGE.csv` to `docs/API_COVERAGE.csv` left 134 of 541 usage rows
without a coverage row; 12 are `kind=executeMethod` and were absent from `docs/API_INVENTORY.csv` too. Root cause: the
old `EXEC` regex required the exact text `executeMethod(`, missing the real `executeMethod (` spelling
(`context_menu_example/scripts/context_menu.js`); `scripts/inventory.py` now matches `\bexecuteMethod\s*\(` and makes
`--examples` optional so the reviewed inventory is preserved. The 12 names are appended as `TODO` rows
`M2124–M2135` (class `*`). `docs/FULL_API_STATUS.md` no longer calls the gap "genuinely unimplemented" and now records
the reconciliation. Do **not** regenerate either CSV with `--examples` — `write_inventory` opens the file in `"w"` mode
and would wipe 1,942 signatures and every classification.

**Corrections folded in from the same review.** MLR-72 now states its **pre-insertion** timing limit
(`SetWrappingStyle` after a live `AddDrawing` still returns `true` but changes only the detached JS field and cannot
reach the inserted graphic). The slice-61 claim that the image-step change "also fixed the inline path" is
**withdrawn**: an image with no `wrapping` key is `inline`, which still costs one step, so the pre-slice inline path was
not broken — the defect was floating-image-only. The `WRAPPING_IN_FRONT` shim comment now says `THROUGH` (Writer maps
`wrapNone` to `THROUGH`, not `NONE`).

**Regression battery (candidate `5548be2e…`, ports 21731–21737).** `calc_active_cell`, `calc_range_read`,
`command_rollback`, `get_document_lang`, `paragraph_delete`, `text_pr_range`, `writer_search_color` — all PASS.
`writer_image_wrap` re-passes (port 21740, `controlInlineDelta=3606`, `floatDelta=0`). Static: `test_api_shim`,
`test_runtime`, `check_coverage` (`DONE=23 MAPPED-LIMITED=118 TODO=1994`, 2135 rows), `py_compile`, `git diff --check`
PASS.

**Not claimed.** A marketplace-wide compatibility claim; that any one pinned plugin exercises this shape end to end
(the gate is a synthetic block at the document start, not a pinned plugin action); sidebar docking; any coverage figure
not printed by `tests/check_coverage.py` this run. `dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…`, **not
promoted**; nothing committed.

## Writer smart replacement on Linux

**Action.** In the unmodified Serbian Text Converter at
`ONLYOFFICE/onlyoffice.github.io@82f3349aaa9d6baa7201a4bf309d0763afd23cb8`, **Convert to Latin**
transliterates `Жена` to `Žena`. The plugin splits the selection on its paragraph separator,
discards exactly one trailing separator and submits the remaining entries to
`executeMethod("ReplaceTextSmart", …)` (`code.js:265–271,448–500`). Blank or mark-only selections
are skipped by the plugin. Only the synthetic fixture uppercases text.

**Why the previous gates were insufficient.** The slice-62 artifact lacked the dispatch route;
slice 63 added it. The initial candidate (`0a08f9eb…`) repainted unselected neighbors; its
successor (`ec289c50…`) narrowed the repaint to the insertion. Its first-character assertion still
could not distinguish preserving a bold run from making the *entire selection* bold. Those tests
activated the deck through UNO; they did not click the upstream plugin.

**Reproduced before this fix** on prebuilt LibreOffice 25.8.7.3, Linux x86_64, hooks off.
Baseline OXT SHA-256: `bf996117433ea281ca26896c9b9c7e6942eeb32eddfa0715e743249402c66471`.

| Gate | Expected | Baseline result |
|---|---|---|
| Physical upstream Writer click; select from `KEEP.end` to `Жена.end` | `["KEEP", "Žena", "AFTER"]` | `["KEEP", "", "Žena", "AFTER"]` |
| Synthetic uppercase of two paragraphs, with a soft break and two bold characters in the first | Bold only at offsets 0 and 5 | All 16 characters in paragraph 0 became bold |
| Writer command appends `-EDIT`, then catches a failed smart replacement | Report failure and undo only this command | Reported success; left `CATCH-EDIT` in the document |
| Selection includes a fixed DateTime field | Refuse before writing; keep the original field | Replaced the field with plain text; field count went from 1 to 0 |
| Empty failed command above a user edit also titled `Plugin command #1` | Leave that edit undoable | Consumed the prior edit; `THIRD-PRIOR` became `THIRD` |

The physical control matched the enabled **Convert to Latin** button inside the plugin's WebKit
document under the **Plugin Host** frame. A missing `pyatspi` interpreter and an inaccessible
AT-SPI bus were setup failures, not red controls: the real failing click ran with
`PLUGINHOST_ATSPI_PYTHON=/usr/bin/python3.11`, private XDG runtime, Xvfb and session D-Bus.

**Candidate, not a release.** `/tmp/ph-writer-C032zt/green/pluginhost-linux_x86_64.oxt`,
SHA-256 `689752e9cc6b5cff73e253fff614d121cc041855c33ba75110548f1da49679af`. Built only the
extension against prebuilt LibreOffice 25.8.7.3 (`30742500f2d3eb4366ac312fa33d3dcabdb3eba5`).
The OXT's `pluginhost.so` matched the build and the installed libraries in the passing profiles
(`8896fdeafc522fb2f5584bbf752a0a8de96ad65d7aa2a1455f5caa0d7beb9cd0`). All 33 plugin files
matched the Git blobs at the revision above. The distribution OXT was not replaced in this run
(SHA-256 `5d2f3db9aec72afb0b72f152c8325545818136a8d2546b36b19d2392ca0287b1`).

| Candidate gate | Observable result | Local receipt under `/tmp/ph-writer-C032zt/` |
|---|---|---|
| Physical **Convert to Latin**, Writer | Both `\nЖена` and `Жена\n` selections produced exactly `["KEEP", "Žena", "AFTER"]`. For each, one Undo restored the original three paragraphs; Redo reapplied the conversion. | `greenwriter2.pxxo` |
| Same button, Calc | B2 became text `Žena`; C2 stayed a formula `="Жена"`. The snapshots of B2:E2 matched before/after on Undo/Redo. | `greencalc.qrBS` |
| Synthetic Writer formatting and refusal | Three reversible edits: soft break in two paragraphs, clipped bold/color boundaries around an emoji, and uniform-run expansion. Mixed-run expansion in a later paragraph refused without changing text or pending Undo/Redo; a selected DateTime field refused without losing its identity or history. | `greenformat_justuno_reset.43tl` |
| Writer command rollback | Locked-manager refusal, normal script failure, empty failure above a same-title edit, and caught replacement failure after a write. In each case the prior edit remained undoable and redoable; no partial command was left to redo. | `greencommand2.BaBV` |

These four receipts contain `gate.log`, `host.log`, and `rc=0`; clean office shutdown was part of the gates.
The red controls above are `redwriter3.CTV2`, `redformat.g4LZ`, `redcommand.mE0I`, `redfield.wxx6` and
`redcollision.ms7o` respectively. A supplementary arity check (`slice-arity/run.HEyPpW/gate.log`) kept an
explicit final empty paragraph for surplus output and emptied two selected plain paragraphs for short output.
Both preserved their neighbors through Undo/Redo. This does **not** establish arbitrary rich-text fidelity:
only weight and color were independently exercised. Hyperlink destinations, endpoint markers, foreign Undo
contexts, standalone post-write failures and LibreOffice 25.2 were not qualified here.

**Regressions.** `replace_text_smart`, `insert_segment_steps`, `version_probe`, `word_ops` and
`selected_content` exited 0 (`smart.X2mp`, `steps.9Zc6`, `version.qBR5`, `wordops.syAa`,
`selectedcontent.SXPU`). `get_selected_text` passed on a fresh-profile retry
(`selected-retry.cZEb`, including mark-only `Psel=\nQ`), not on the first attempt.
The source-only stage suite passed (`static-green.log`; XML schema skipped without `LO_SRC`).

**Open lifecycle failures (plan item 102).** Both gates exited 1 and reported Office status 134,
but their minidumps record different signals and threads. The passing retries do not clear either failure.
Raw dumps remain in each run's `profile/crash/`; the local GDB stacks are in
`/tmp/ph-writer-C032zt/stack-evidence/item102-stacks.txt`.

- **Calc, opening the third document** (`selected.ptwZ`, dump `e482bb36-9488-40f8-be1a8f90-fccb46b8.dmp`).
  The remote UNO call disconnected before the content assertion. The dump records **SIGABRT** on
  `cppu_threadpool` (TID 277043). During `Desktop::loadComponentFromURL`, a nested
  `gtk_clipboard_wait_for_targets` dispatched `Task::notify` → `PluginPanel::finishAttach` →
  `WebHostLinux::createView` (`pluginhost.so+0xc4d0a`); WebKit then called `abort`. This shares the
  [item 14 off-main clipboard path](#calc-close-and-reopen-after-date-picker), not its identified
  `FrameState` assertion. Compare remote UNO with the existing same-profile IPC opener, changing only
  the opener; this stack does not show whether an interactive open hits the same failure.
- **Writer, shutdown after the same-title command case** (`greencommand.ewgg`, dump
  `c4622c55-173a-41f7-fd8ccfae-614db7f2.dmp`). The dump records **SIGSEGV on the main thread**
  (TID 279783): `SwBaseShell::StateClpbrd` → `SwTransferable::FillClipFormatItem` →
  `SwTransferable::GetSotDestination` → `SwFEShell::GetObjCntTypeOfSelection` (`libswlo.so+0x72b2a1`).
  This is not the [earlier accessibility shutdown stack](#calc-remote-reopen-versus-clean-office-exit).
  The matched close control below did not reproduce it.

**Matched document-open controls (25.8.7.3, GTK3/X11).** In the original seven-document
`test_get_selected_text.py` sequence, candidate runs `orig-1..6` passed 4/6 and baseline
runs `redorig-1..6` passed 5/6. All three failed with Office status 134 and a fresh SIGABRT
dump on `cppu_threadpool`. Two failures occurred opening the sixth document (Writer partial
word, `orig-2` and `redorig-6`), one opening the fourth (Calc empty selection, `orig-4`).
The baseline also exhibits this failure. Six trials per package cannot establish a rate change.

The three new unwinds share the clipboard-wait → nested GTK loop → WebKit/JSC abort
on the UNO worker, with no host frame on the crashing stack. These differ from
`selected.ptwZ`, which reached host `createView` through the posted callback.
Decoded GDB output: `/tmp/ph-writer-C032zt/stack-evidence/remote-open-gdb.txt`
(SHA-256 `7a72ab538cecf19cfbf8162e9309226be4338277c2c46d907cd322385bd66526`).

The shorter three-Calc-document control passed 8/8 with remote UNO for the third open and
8/8 with same-profile IPC (four runs per opener with accessibility enabled and four with it
disabled). Each run observed the embedded-newline reply in A1. The original attribution to
the third open was too narrow. The full sequence is the reproducer.

After tightening the diagnostic to require each closed Calc model to disappear,
the IPC-third arm passed (`thirdchecked-ipc.761532`). The UNO arm hung on its
**first** remote open, before any plugin handshake (`thirdchecked-uno.758487`).
After roughly a minute, a live GDB snapshot showed the UNO worker in
`gtk_clipboard_wait_for_targets`; Office was killed externally (status 137,
no new dump). The harness preserved the original PyUNO `DisposedException`.
This was a hang, not another spontaneous SIGABRT or a failed close assertion.

With **all seven documents opened by same-profile IPC** instead, the original
content assertions passed on 3/3 baseline and 3/3 candidate runs. Each recorded
seven handshakes, seven successful commands, exit 0 and no dump. Receipts:
`/tmp/ph-writer-C032zt/fullipc3-{green,red}-{1,2,3}.*`. Two earlier driver
starts failed during PyUNO bootstrap before opening any document and are not
counted. This supports IPC for acceptance; it does not fix remote-UNO dispatch.
The checkout's `--open=ipc` option also passed the full sequence on the candidate
(`fullipc-cli.762217`, exit 0, no dump); no argument still uses remote UNO.

**Host callback diagnostic (item 102, failing).** Run `python3 tests/test_linux_attach_dispatch.py`
on Linux with the LibreOffice SDK. It invokes the actual `Task::notify` in two fresh
processes without starting Office. Worker-first: the worker was classified as UI and
the process main thread was not. UI-first: identity was correct, but the next payload
still ran on the worker. In **both** orders the payload ran once on the worker and zero
times on the main thread, even with a subsequent main-thread callback. The command
exited 1 with both the system SDK and the private 25.8 SDK. This isolates callback
behavior, not actual WebKit attachment, SolarMutex ownership, or disposal. It does
not identify which thread delivered the first callback in the original crash.

**Live mutex control, LO 25.8.7.3.** Two seven-document IPC runs on the unchanged
`689752e9…` candidate passed their content checks and exited 0 without dumps.
A private probe at `WebHostLinux::createView` compared `Application::IsMainThread()`
with current-thread SolarMutex ownership. All 14 calls were on the UI thread, but
three lacked the lock (one in the first run, two in the second). Both captured
unlocked stacks came directly from `PluginPanel::onDeferFallback`; the locked
control reached the same view through `Task::notify`. Thus a passing IPC gate can
conceal an unlocked attach. Receipts: `/tmp/ph-writer-C032zt/attachmeasure-ipc.870117`,
`attachmeasure-stack-ipc.871848`; stacks: `/tmp/ph-attach-observe.cylAN5/stackprobe/stacks.log`.
The private LO symbols were used for measurement only, not linked into the host.

**Timeout rerouted through VCL, same IPC gate and LO version.** Private OXT
`60d8af1b31a067a6c26227d4a33b77ae799db4e29b0642ca1ecfddf5ca1ea693`
always posts the timeout's attach instead of running it inline. The first two
attempts timed out before Writer (two views each; one and two commands completed,
respectively). Available memory was low; the cause of the stalls was not established.
After memory recovered, two fresh-profile runs each passed all seven Calc/Writer
content checks, exited 0 and produced no dump. All 14 view entries on those two
runs were on the Office UI thread with the SolarMutex held. Both reached the
timeout on the fifth document (Writer); the view stack was
`DispatchUserEvents → Task::notify → runSerial → finishAttach → … → createView`.
The installed library matched the candidate in both profiles (SHA-256
`a889be89db4ee233e0eff3b7a8adf49f15683bfbace4e447e7fde516a2123ff9`).
Receipts under `/tmp/ph-writer-C032zt/`: timeouts `fixed-attach-ipc-1.920694`,
`fixed-attach-ipc-2.921736`; passes `fixed-attach-clear-1.922999`,
`fixed-attach-clear-2.924167`. Entry and stack logs: `/tmp/ph-attach-fixed.p8d6tI/run{1,2}/`.
This verifies the timeout route in normal IPC use, not worker delivery or disposal.
The standalone worker-first and UI-first dispatch tests still fail. Not promoted.

**Frameless panel candidate (Linux, not promoted).** In private OXT
`b6983de0d538a1d8ddd5df60338371edc4c37f2d7eeafeb9dfbf8619e632e4ec`,
the factory owns the UNO component before starting attachment. With a valid
parent window but no document broadcaster it posts once using the existing
executor, instead of creating the browser inside the constructor. This avoids
adding a 1.5 s wait to this path. The source routing check passes
(`python3 tests/check_linux_runtime_hardening.py`); that check does not
establish which thread receives the callback.

On prebuilt 25.8.7.3, `tests/test_panel_defer_lifetime.py` created and disposed
a frameless panel in one Office callback, dropped the caller reference, then
waited for a queued callback before checking for browser creation. The previous
OXT (`60d8af1b…`) failed that check: it created a browser before disposal.
On `b6983de0…` the disposed panel created none. A second, surviving panel
created one browser, handshook as `hello|untitled`, and hid on disposal;
Office exited cleanly without a new dump. Receipts:
`/tmp/ph-writer-C032zt/{panel-red.ETbV,panel-green.WHCX}/{gate,host}.log`.
This is a lifecycle test with no document, not evidence about document edits,
broadcaster-only disposal, or concurrent worker delivery.

The same candidate passed the ordinary seven-document `GetSelectedText` IPC
gate on 25.8.7.3: four Calc and three Writer content checks, seven handshakes,
seven successful commands, exit 0 and no new dump. This run did not trace
thread identity or lock ownership. Receipt:
`/tmp/ph-writer-C032zt/owned-ordinary-ipc.1115076/{gate.log,host.log,rc}`.

**Hidden-peer lock experiment (prebuilt LO 25.8.7.3 GTK3, no OXT loaded).**
Disposing an invisible UNO dialog peer invoked its listener synchronously on
the caller. Both SolarMutex probes were false before disposal, true inside the
listener and false afterwards. Disposing twice invoked the listener only once.
The UI caller remained the UI thread; the worker caller remained a worker.
Both final runs exited 0 (`/tmp/ph-hidden-peer.rj8kD0/{ui3,worker1}.log`).
Thus peer disposal can supply the lock in this experiment, **not UI affinity**.
It is not a panel implementation. A second VCL post could also be taken by
a worker; neither repeated reposting nor direct unlocked GLib attach was selected.

**GLib delivery experiment (no Office).** With GLib 2.74.6, checking thread identity
only in a custom source's `prepare` and `check` did not suffice: after the main thread
called `g_main_context_pending()`, the worker dispatched the already-ready source.
Checking again in `dispatch` and returning `G_SOURCE_CONTINUE` on the worker left the
payload pending: one ready worker iteration, 999 idle, then one main-thread delivery.
Destroying the pending source before main-thread delivery instead yielded zero actions.
Private reproducer: `/tmp/lo-glib-thread-src.A8aHQgzJ/probe.c`. These counts establish
neither a SolarMutex guarantee nor disposal safety for the real panel.

**Combined thread and lock probe (25.8.7.3 GTK3, private context, no OXT).**
The UI marked a custom GLib source ready; a worker then iterated the context
1,000 times. Checking the Linux thread ID again in dispatch rejected one
already-ready dispatch and left the request pending. Destroying it before the
next UI dispatch produced zero callbacks in 12 UI iterations. Leaving it
armed produced one hidden peer and one synchronous callback: Office confirmed
the main thread, with both SolarMutex probes true only inside disposal. Both
sources finalized once; Writer exited 0 without a dump. Reproduce from
`/tmp/ph-affine-peer.WFfNHY/README.md`; receipt `run.AAjDHo/session.log`.

A GLib-only control explains why not to use an ordinary idle source: it stayed
ready on 1,000/1,000 worker iterations. Even the custom source rejected 128/128
dispatches when the UI only *checked* readiness before each worker iteration;
it needs an actual UI dispatch, not just a readiness check. Evidence:
`/tmp/lo-sync-affinity.vs9SWYtK/probe.log`. Neither experiment establishes
delivery fairness, safety of calling WebKit from a peer listener, or a fix for
remote-UNO document loads.

**Frameless panel under the experimental route (25.8.7.3 GTK3).** Two fresh Office
processes loaded `b6983de0…` with a test-only preload replacing `postFinishAttach`.
The survivor posted from a worker, but the guarded source on the shared default
context ran on the Office UI thread. Disposing a hidden peer there synchronously
entered the installed panel’s `finishAttach → … → createView`: PID equalled TID,
Office reported main thread, and both SolarMutex ownership checks were true.
Each survivor created one browser, handshook, and hid. The disposed panel’s
callback also ran but `finishAttach` returned without creating a browser;
this is **not** cancellation of the source. Both processes exited 0 without dumps.
Recheck: `python3 /tmp/ph-actualpanel.ZbzHhj/check.py /tmp/ph-actualpanel.ZbzHhj/run.*/`.
Both installed libraries matched the archived candidate (`a5c6a61e…`). The
lifecycle gate now checks the entire event sequence through Office exit; offline
replay rejected an extra creation between panels or after hide. Neither run
forced a worker to dispatch this specific panel source. Worker *posting* is not
worker *delivery*. The unmodified production route and real deck remain unproven.

**Forced worker dispatch, real frameless panels, private GLib contexts.** On 25.8.7.3
the test-only dispatcher retained each panel and attached its guarded source to a separate
private context. The Office UI thread marked it ready; a worker then iterated that context
1,000 times. For each panel the worker owned the context and dispatched that exact source
once (`g_main_current_source() == src`). Both rejected delivery with zero worker payloads.
A subsequent UI iteration delivered the same source. The survivor created one browser
under both SolarMutex ownership checks, completed the handshake, and hid. The disposed
panel still received a UI callback, but created no browser. Two independent processes
passed this gate and exited 0 without a dump (`run.EAUAKz`, `run.O9jDCs`).
Recheck: `python3 /tmp/ph-forced-panel.qBAFWrqP/check.py /tmp/ph-forced-panel.qBAFWrqP/run.*/`;
installed library SHA-256 `a5c6a61e…` matches private OXT `b6983de0…`.
This establishes rejection and later delivery on a controlled context, **not** source
cancellation, scheduling fairness on the shared GTK context, or a production fix.

**Using the panel child instead of allocating a hidden peer.** On 25.8.7.3 GTK3 a private
OXT (`25df5bd4…`) omitted the constructor's immediate show. A preload registered a listener
on the existing child and called `setVisible(true)` on the UI thread, without a hide/show
cycle. The surviving frameless panel received one synchronous `windowShown`; the disposed
panel had no child and never created a browser. The active Calc PluginHostDeck reached the
1.5 s fallback and received **two** synchronous shown notifications during one show call.
Only the first entered attachment. Both survivors created one floating browser on the Office
UI thread with both SolarMutex checks true, handshook, and hid. Both processes exited 0.
Receipts: `/tmp/ph-firstshow.iaJNZk/{run.HkthUd,run.nYv311}/{entries,host,gate}.log`.
The deck handshake verifies browser startup, not document editing or docking. These runs
did not force worker dispatch, cover Writer, or establish that a child is always initially hidden.

**Writer control rules out relying on a show event.** On the active Writer PluginHostDeck,
the deferred-show OXT emitted two synchronous notifications, but created one browser,
handshook and hid. With the same preload and the parent OXT (`b6983de0…`, constructor
already showed the child), repeating the show emitted no synchronous notification and no
browser was created. Both private processes exited 0. See
`/tmp/ph-writer-show.mZUnGE/{run.wGgbiq,run.VQiQ0F}/{entries,host,gate}.log`.
This is a visibility control, not a document-action test.

**Linux UI source regression (no Office).** `python3 tests/test_linux_ui_source.py` compiles
the product source helper against GLib. On 2.74.6, a worker took one ready turn primed
by the UI without running the payload; its next 1,000 nonblocking iterations found no
work. The UI subsequently delivered once. Cancelling a re-primed source instead delivered
nothing. Each callback's destroy notification ran once. This isolated-context test checks
thread selection and cancellation, not panel ownership or the SolarMutex.

**Private hybrid candidate (25.8.7.3 GTK3, not promoted).** OXT SHA-256
`fadd37dd363b0a72ca6c68198d2dd1a8af744f3beb7914a6ef126692150eafc1`,
library `d382f786…`, build and source hashes in `/tmp/ph-hybrid.DaEr0cZl/`.
Normal VCL delivery checks the actual thread and attaches directly; only a misdelivered
callback arms the guarded UI source and uses the hidden peer. The uninstrumented frameless
gate passed through shutdown: no browser for Doomed, one create/handshake/hide for Survivor.
The first uninstrumented seven-document IPC run **failed** (timeout, status 124).
It passed the first two Calc cases; the third browser was created but never handshook.
It did not reach Writer. This localizes the missing signal, not the cause.
Receipts: `/tmp/ph-hybrid-gate.dsi4ha29/{frameless.VsZ2nTyz,ipc.nVw6OpcY}/`.

In the same directory the corrected observation probe (`witness.PFI25WeC`) saw normal
frameless creation on the Office UI thread with both SolarMutex checks true. When the probe
forwarded the panel receiver to a worker (`force.F70vONRi`), the product attached its own
source to the shared default context. That exact source subsequently created one survivor
browser on the locked UI thread; none was created on the worker. In `cancel.yYm46ciS`
disposal destroyed the already-attached source before UI delivery; a subsequent survivor
handshook and hid. All three exited cleanly. The original observation probe rejected a
tail-call frame (77); only the corrected probe identifies the installed library independently
of that frame. These runs force receiver delivery, **not** theft of the shared context itself.

Matched parent `b6983de0…` (`ipc.KOoD7QYJ`) reached three Calc handshakes and three
successful commands, then timed out opening the next Calc document by IPC (exit 1).
Neither build completed this comparison. The two failures reached different phases.

**Isolating the IPC and browser phases.** The GetSelectedText gate accepts
`--open=ipc --case single_cell_newline` or `--open=ipc --case writer` in a fresh
profile. Flushed timestamps record document-open entry and return, deck request,
handshake, and command. Omit `--case` for the seven-document gate.

The prior scratch OXT was unavailable. A fresh extension-only build using the official
LibreOffice 25.8.7.3 SDK and prebuilt runtime produced private OXT
`1b4f4e005138c84835a011ba24b3c6f4f9ec1797d912b5ef2985ea9e0be2714e`,
with native test hooks off and installed library `787fe8bd…`. Under GTK3/X11,
two fresh-profile diagnostics exited cleanly with no dumps. Calc returned the exact
embedded newline in all three output cells (IPC model in 0.698 s). Writer replaced its
selection with `sel=Hello selected text 456` (IPC model in 1.510 s). Evidence in
`/tmp/ph-102-live.dUqb527U/{single_cell_newline.pdCWl7WW,writer.rJNtGC6A}/`.

The same OXT passed all seven IPC cases in one fresh profile (`full.VRG3oNt3`).
The four Calc cases covered displayed values and separators, literal tabs and newlines,
and empty selection. The three Writer cases produced `sel=Hello selected text 456`,
`Hello sel=selected text 456`, and `Psel=\nQ`. Seven browser creations, handshakes,
and successful commands were captured. Each IPC open returned a model in
0.486–1.245 s. Office exited 0 with no new dump. Neither earlier timeout recurred
in this run. Their causes remain open.

On the same OXT, a physical click on the pinned upstream Serbian Text Converter's
**Convert to Latin** button changed Calc B2 from `Жена` to `Žena`. C2 retained
formula `="Жена"`. D2 and E2 retained their seeded values. One Undo restored all four
typed snapshots and Redo replayed the conversion. Office exited 0 with no new dump
(`serbian.6DzgoLoa`). All 33 plugin files matched the pinned upstream Git blobs at
`82f3349aaa9d6baa7201a4bf309d0763afd23cb8`. A private Python wrapper selected the
existing IPC opener for this run and reused the physical-click and content assertions
from `tests/test_upstream_serbian_converter.py`. The Calc gate now calls the same-profile
IPC opener directly. Running the checkout script in another fresh profile on the same OXT
repeated the physical click, formula preservation, Undo/Redo and clean Office exit
(`serbian-checkout.EZvOmxTP/live.capture`).

The same OXT passed the uninstrumented frameless lifecycle gate (`frameless.LO8kF6HF`).
The disposed panel created no browser. The survivor created one browser, handshook,
and hid. Office exited 0 with no new dump. The installed native library and runtime
script matched the OXT in all five accepted profiles.

**Matched Writer close.** On a fresh X11 display, the same-title baseline lost
`-PRIOR` before reaching the candidate's close state. A separate control,
`tests/test_command_rollback_matched_close.py`, uses a noncolliding prior edit on
both packages. After Undo/Redo, both selected `-PRIOR` at offset 22, with one Undo,
no Redo, PropertyDeck active, the document unmodified, and neither PRIMARY nor
CLIPBOARD owned. All three baseline/candidate pairs closed and exited 0 without
a dump (private receipts `control-selection-{red,green}.*`). The historical
clipboard owners were not recorded. This did not reproduce or explain the SIGSEGV.

On 2026-12-08 the same-title functional gate (`tests/test_command_rollback.py`) recorded
its own snapshot on 25.8.7.3, private OXT `203a2c2f…`, without changing Office teardown.
Immediately before close, `-PRIOR` was selected at offset 22; the only Undo title was
`Plugin command #1`, Redo was empty, PropertyDeck was active and the document was unmodified.
Neither X11 selection had an owner. All four functional cases passed, exit 0, no profile dumps.
Receipt: `/tmp/ph-writer-observe.x47zCxfY/live.capture`. These are observations of a clean
run, not evidence of clipboard ownership at the historical crash.

Separately, the first physical Writer attempt (`greenwriter.L5Tq`) had
two document handshakes and no conversion in the target; the cause is unconfirmed. The synthetic
formatting gate also had two no-handshake attempts; it now switches back to PropertyDeck after each
callback so a new document is seeded before the next fixture starts. No Office crash fix is claimed.

**Reproduce** from the repo root, using the [existing `run_action` setup](#earlier-baseline-three-unmodified-writer-actions-linux-2026-12-01)
and one fresh profile, private XDG runtime (mode 700), Xvfb/D-Bus session and unused UNO port per invocation.
Define the helper without running its Stage 15 example. Set `PH_OXT` explicitly to the candidate, not `dist/`.

```bash
r=/tmp/ph-writer-C032zt
export LO_PROGRAM="$r/lo/opt/libreoffice25.8/program" PH_OXT="$r/green/pluginhost-linux_x86_64.oxt"
export PLUGINHOST_PLUGINS_DIR="$r/pin/sdkjs-plugins/content"
unset PLUGINHOST_TEST_MODE PLUGINHOST_API_DIR AT_SPI_BUS_ADDRESS
export PLUGINHOST_PLUGIN=serbian-text-converter PLUGINHOST_ATSPI_PYTHON=/usr/bin/python3.11
PLUGINHOST_PORT=39491 XDG_RUNTIME_DIR=$(mktemp -d) run_action tests/test_upstream_serbian_converter.py --writer
PLUGINHOST_PORT=39492 XDG_RUNTIME_DIR=$(mktemp -d) run_action tests/test_upstream_serbian_converter.py
export PLUGINHOST_PLUGINS_DIR="$PWD/tests/plugins"
PLUGINHOST_PORT=39493 PLUGINHOST_PLUGIN=serbian-writer-para NO_AT_BRIDGE=1 GTK_MODULES= \
  XDG_RUNTIME_DIR=$(mktemp -d) run_action tests/test_serbian_writer_para.py
PLUGINHOST_PORT=39494 PLUGINHOST_PLUGIN=command-rollback-refused \
  XDG_RUNTIME_DIR=$(mktemp -d) run_action tests/test_command_rollback.py
PLUGINHOST_PORT=39495 PLUGINHOST_PLUGIN=command-rollback-refused \
  XDG_RUNTIME_DIR=$(mktemp -d) run_action tests/test_command_rollback_matched_close.py
PLUGINHOST_PORT=39496 PLUGINHOST_PLUGIN=get-selected-text \
  XDG_RUNTIME_DIR=$(mktemp -d) run_action tests/test_get_selected_text.py --open=ipc
# The remote-UNO reproducer is the same command with --open=uno and a fresh port/profile.
```

**Coverage.** `M2136` is the Writer-only `executeMethod` row (MLR-73). A separate ledger
correction moved four other live dispatch claims off homonymous object-method rows; see
[dispatch IDs and scopes](FULL_API_STATUS.md#coverage-tracking-state-updated-2026-12-07).
Verified static total: 23 DONE + 119 MAPPED-LIMITED + 1,998 TODO = 2,140; not a plugin pass rate.

**Earlier packaging incident:** `PH_OUT_DIR` is not a switch for `scripts/pack.sh`. A previous
run unintentionally replaced the ignored `dist/pluginhost-linux_x86_64.oxt` (MD5
`d01c941b…` → `64874ac3…`); the original was not recovered bit-for-bit. Always use
`PH_DIST_DIR` for candidates. No release promotion is implied by these gates.

## Linux OXT loader paths

The canonical OXT and private `1b4f4e00…` contained absolute ELF RUNPATH entries for the
build SDK and a Windows WebView2 directory. Linux now links against the SDK without emitting
a runtime search path. Packing the previous ELF was refused and a pre-existing archive compared
byte-for-byte equal afterwards. The packer also writes the zip beside the destination and renames it into place on success.
The packaging regression injects a partial zip write and exit 23, checks that the previous
OXT survives byte-for-byte, and validates a successful retry with `unzip -tq`.
Run `python3 -I tests/check_linux_packaging.py`.

One incremental link produced private hooks-off OXT
`203a2c2fbfe7295377114fc990c548b831c8c0c688e351bfa91000a2403fcd44`.
The archived library (`5bc3d03f…`) had neither RPATH nor RUNPATH in `readelf -dW`.
On prebuilt 25.8.7.3 GTK3/X11, `tests/test_get_selected_text.py` with no arguments logged
four Calc and three Writer IPC opens and passed the seven content assertions. Explicit
`--open=uno` remains the remote-open diagnostic. In a separate profile the unmodified
Serbian Converter's physical click changed B2 to `Žena`, kept C2's formula, and passed
one Undo/Redo and clean Office shutdown. Receipts under `/tmp/ph-pack103.RhwBbJEV/`
include `dynamic.txt`, `negative.log`, `get_selected_text.ywESLz/live.capture` and
`upstream_serbian_converter.4P2TuR/live.capture`. Both runs used the 25.8 program
directory for runtime libraries.

On the official Linux 25.2.3.2 prebuilt (archive SHA-256
`4c8af6c73f9133c33db5853e8d4bc7290b6255d90c341651dfbce0b1c6b4736a`), the same
OXT passed `tests/test_upstream_serbian_converter.py` in a fresh GTK3/X11 profile. Clicking
**Convert to Latin** changed B2 from `Жена` to `Žena`, left C2's formula `="Жена"` intact,
and passed one Undo and one Redo. Exit 0; no profile dumps. Process maps showed the installed
candidate library and 25.2 UNO libraries. Receipts: `/tmp/ph-qual25.Rka7TwcN/{driver.log,live.capture,loaded-maps.txt}`.
A separate 25.2.3.2 run on 2026-12-08 installed the same OXT into a new profile and
verified the installed library hash. The default `tests/test_get_selected_text.py` gate
opened four Calc and three Writer documents via same-profile IPC. All seven content
checks passed, including an embedded newline in Calc and a selected paragraph mark in
Writer. Exit 0; no profile dumps. Receipts: `/tmp/ph-matrix25.UrB21AnA/{install.log,live.capture,host.log}`.
Worker delivery was checked separately from these document assertions.

**Forced-worker delivery, 25.8.7.3.** In a separate fresh profile with the same OXT,
`PLUGINHOST_PLUGIN=hello PLUGINHOST_PLUGINS_DIR="$PWD/tests/plugins" run_action tests/test_panel_worker_delivery.py`
delivered two real panel callbacks from controlled workers without changing the product.
Disposing the first panel removed its pending GLib source before UI delivery. The second
source requested its hidden peer on the Office main thread; only one browser was created,
handshook and hid. Clean exit, no new dump. Receipts:
`/tmp/ph-force103.I8nxCH2M/trial.TZxrONeQ/{driver.log,live.capture,host.log}`.
The probe checks thread identity and cancellation, not SolarMutex ownership or the cause of the
remote-UNO and Writer crashes in item 102.

The same probe passed on 25.2.3.2 (2026-12-08) in a fresh GTK3/X11 profile. Installed
`pluginhost.so` and `runtime.js` matched the candidate archive byte-for-byte. Source 25
was absent after disposal; source 28 requested the surviving panel's hidden peer on the
Office main thread. One browser was created, handshook and hid; exit 0, no profile dumps.
Receipts: `/tmp/ph-worker25.RklqDzYe/trial.b6lO7MkA/{driver.log,live.capture,host.log}`.

**Writer, physical Serbian Converter, 2026-12-08.** `tests/test_upstream_serbian_converter.py --writer`
now reuses the same-profile IPC opener for each Writer document. On both prebuilts the pinned plugin
converted `Жена` to `Žena` with a leading or trailing paragraph mark selected. Both neighboring
paragraphs (`KEEP`, `AFTER`) survived; each change took one Undo and one Redo. Exit 0, no profile dumps.
Under `/tmp/ph-writer-ipc.YIczrcTi/`, receipts are `trial.ao7TEBQi` (25.8.7.3) and
`trial.LnQrfoIo` (25.2.3.2); installed library and runtime script matched OXT `203a2c2f…`.
The functional passes were not warning-free: `live.capture` contained 2,132 and 2,100 ATK/GLib
critical messages respectively. Skipping unrelated top-level document frames in the AT-SPI walk
changed neither count (`trial.QcFm4K6Q`, `trial.YUrawT75`); that experiment was reverted.
Cause and performance impact of these diagnostics are unverified.

**Writer no-click comparison (25.8.7.3 only).** Two fresh GTK3/X11 profiles used the same
candidate, accessibility settings, two IPC Writer documents and three-second post-handshake
observation window. Neither arm clicked. Both verified unchanged paragraphs, an empty Undo
history and clean Office shutdown. These are diagnostic controls, not conversion passes.

| After each plugin handshake | ATK/GLib critical lines |
|---|---:|
| Wait without querying the accessibility tree | 0 |
| Locate the visible, enabled **Convert to Latin** button with the existing AT-SPI finder | 2,132 |

In the discovery arm all criticals appeared during the second document: 176 between the deck
request and observed handshake, and 1,956 during button discovery. The click, text mutation
and Undo/Redo are therefore not required to see the warnings. This comparison does not isolate
the emitting component or establish a user-visible delay. Keep accessibility enabled and the
physical click gate unchanged.

Scratch driver and receipts: `/tmp/ph-writer-noaction.LRB1Gbh8/{control.py,run.sh}`,
`trial.4w5hOndC/live.capture` (wait) and `trial.GXMzzKY3/live.capture` (discovery).
From the checkout, replay with `bash /tmp/ph-writer-noaction.LRB1Gbh8/run.sh "$LO_PROGRAM" <free-port> untouched`
or substitute `discovery` for `untouched`.

**Date Picker ISO qualification, 2026-12-08.** The same private candidate ran
`tests/test_upstream_datepicker.py --iso-format` in fresh GTK3/X11 profiles. The 50 plugin
files matched upstream tree `9150f13531491d632e296d9b35a9ec4a57e25e57` at commit `82f3349…`;
installed `pluginhost.so` and `runtime.js` matched the OXT. Both versions recorded `2026-12-08` in the widget
and `command|ok` after the physical click; those observations alone do not verify cell contents. On 25.8.7.3, the numeric dates, one Undo
and persisted ODS state passed, with clean exit. On 25.2.3.2 the 220-second process limit
expired (124) without the reopen or PASS marker. The last logged command does not locate the
blocked call or prove Undo or persistence. No retry. Receipts under `/tmp/ph-datepicker-iso.LkyHpfsp/`:
`trial.Ap3FWTGj` (25.8) and `trial.oRQhnzoy` (25.2); see `host.log` and `live.capture`.

**Packaging follow-up.** `scripts/pack.sh` now rejects a relocatable object renamed `.so`
before replacing the previous archive, and resolves a relative build directory before entering
staging. `python3 tests/check_linux_packaging.py` covers both cases using scratch paths, including
paths with spaces. These checks do not qualify a library's UNO ABI or change the tested OXT.

### Linux runtime bring-up on LibreOffice 24.2.7 (2026-12-08)

First measurable runtime on this machine: Ubuntu 24.04.3, LibreOffice **24.2.7.2** and its SDK from the
distribution packages, GTK3, system `python3` with `uno`. Working tree at commit `05814bc` (after the
recovered slice set and the Date Picker step markers). No LibreOffice source tree was present, so
`tests/check_xml.py` kept its schema check skipped.

| Step | Command | Result |
|---|---|---|
| UNO headers | `bash scripts/gen_uno_headers.sh` | `GEN-EXIT=0` |
| Native build | `bash scripts/build.sh` | `BUILD-EXIT=0`; `build/bin/pluginhost.so` SHA-256 `0819fbd22198cd7d121a55caa18a3bb45478afc62f71bd38034eb1fa4110e9b3` |
| Package | `bash scripts/pack.sh` | `dist/pluginhost-linux_x86_64.oxt` SHA-256 `9c078c3b4fd21baedf075d65f6c48a97d23d053f26d027c09e157da8215ddda9` |
| Static gate | `bash scripts/run_stage_tests.sh` | PASS (expected skips) |
| Live undocked smoke | `tests/linux_undocked_live.py`, Xvfb, `hello` fixture | **PASS**: `panel|created`, `webhost|plug-rejected|parent is not a GtkSocket`, `webhost|ready|mode=floating`, one `webhost|created`, handshake, `webhost|loaded` |

**Date Picker ISO flow (plan item 104) on 24.2.7.** `tests/test_upstream_datepicker.py --iso-format`
with the pinned `onlyoffice.github.io` `sdkjs-plugins/content` checkout (`82f3349`), a fresh profile and
`dbus-run-session` + Xvfb reached every flushed marker: command `ok`, date checks, one Undo title,
ODS store, Undo, post-case assertions, close, reopen, reopened-state read and close. It printed
`ISO date ODS reopen verified: B3:D3 dates and E3 sentinel`, `PASS Date Picker iso-format` and exited 0.
On the extracted 25.2.3.2 runtime (`bbb074479178df812d175f709636b368952c2ce3`, same OXT
`9c078c3b…`) the same flow also reached every marker, printed `PASS Date Picker iso-format` and exited 0
in four consecutive runs (one initial plus three retries); the earlier 25.2.3.2 timeout did not
reproduce. The item stays open because the original failure was not re-observed, not because a run failed.

**25.8.7.3 ISO attempt on `9c078c3b…`: blocked before the click.** Ran
`python3 -u tests/test_upstream_datepicker.py --iso-format` on local XWayland `:0` with GTK3,
accessibility enabled and the isolated `ph-flake-profile`. Its installed library (`0819fbd2…`) and
runtime (`f09296db…`) matched the OXT. The Date Picker checkout was clean at `82f3349…` (plugin
tree `9150f135…`). The plugin handshook, but the physical-click helper exited `-5` with
`AT-SPI: Couldn't connect to accessibility bus` before it could operate the form. There was no
plugin command result. Test exit **1**; **Office exit 0, no new profile minidump**. Neither numeric
dates, Undo nor ODS reopen was tested. Host log: `/opt/d3/tmp/opencode/ph-date-iso-258-local.log`.
This is separate from the 25.2 post-command timeout.

**25.8.7.3 ISO follow-up on the same OXT: PASS.** In the same test profile, `xvfb-run -a`
and `dbus-run-session` supplied a private display and activated `org.a11y.Bus`. The unchanged
`tests/test_upstream_datepicker.py --iso-format` physically selected ISO and clicked **Insert date**.
Calc held numeric date serials with the widget's ISO display in B3:D3; E3 retained `=8+9`.
The gate saved the edited ODS, required exactly one Undo action, restored the original B3:E3
snapshots with one Undo, then reopened the saved copy in a different model and checked the dates,
format strings, fills, notes and E3 formula. Test exit **0**, Office exit **0**, **no new dump**.
GTK/ATK warnings were present. Host log `/opt/d3/tmp/opencode/ph-date-iso-258-private.log`:
`22:28:12.548|protocol|handshake|datepicker` and `22:28:14.391|command|ok|datepicker`.

**25.8.7.3 Serbian Converter, Calc (same archive, fresh profile): pre-click failure.** The pinned
plugin loaded, registered its menu and logged a command, but the physical helper exited 1 without
finding a clickable **Convert to Latin** control. No conversion or Undo/Redo was verified. Office
exit **0**, no new dump. Capture and host log: `/opt/d3/tmp/opencode/serbian258-calc-qual.{capture,host.log}`.

**25.8 Serbian Calc: compare the floating window with the matcher.** On `9c078c3b…`, a no-click
probe ran the gate through its normal B2:C2 selection and handshake, then inspected the private
Xvfb/D-Bus desktop. At both 2 and 10 seconds, the original matcher returned `frame:Plugin Host`
→ `document web:Serbian text converter` → `push button:Convert to Latin`. The frame and document
were `(0,0,1165,924)`; the button was visible, showing, sensitive and enabled at `(14,134,1137,41)`.
A separate fresh-profile physical retry nevertheless timed out locating the target: test exit 1,
Office exit 0, no new dump. Its helper did not capture the button state in that run.

A second no-click control reproduced a mismatch in the correct frame and web document. The actual
button was **`Convert`**, visible and showing but neither sensitive nor enabled, at `(14,120,1137,41)`.
Both the existing AT-SPI client and a newly started client saw that state. The matcher correctly
refused it. The upstream Calc detection command reads `GetActiveCell().GetValue()` and catches
exceptions as `''`; `src/api_bridge.cxx` refuses `calc.activeCell` for multi-cell selections.
That gives a concrete path to a disabled button on B2:C2, but the control did not trace which
selection was read during initialization. Keep the matcher strict. Compare a B2-only detection
control against B2:C2 before changing the host. No conversion, formula or Undo claim on this hash.
Receipts in `/opt/d3/tmp/opencode/`: `serbian258-tree-qual.capture`, `serbian258-aftertree.capture`,
`serbian258-cache-control.capture`, with a corresponding `.host.log` for each.

**25.8.7.3 Serbian Calc: B2 versus B2:C2 during initialization (`9c078c3b…`).** Two fresh
profiles used the same OXT, plugin, private Xvfb/D-Bus setup and seed (B2 text `Жена`, C2 formula
`="Жена"`). Each arm selected its target before showing the deck. UNO returned the same address
before the deck, immediately after observing the handshake, and at the final read. The selection
listener reported no intervening change. Two post-handshake AT-SPI reads per arm agreed:

| UNO selection | Plugin detection text | Actual button | Enabled / sensitive |
|---|---|---|---|
| `$Sheet1.$B$2` | `Cyrillic` | `Convert to Latin` | yes / yes |
| `$Sheet1.$B$2:$C$2` | `No text selected` | `Convert` | no / no |

Both host logs recorded a post-handshake `command|ok`; neither log identifies the operation or
return value. The contrast supports the multi-cell `GetActiveCell()` refusal on a Calc refresh.
It does not prove which callback ran: nonblank `init(text)` can enable the button directly, and
the pinned plugin can refresh detection again when the dictionary settles. Both probes exited 0,
Office exited 0, no new dumps appeared, and both Undo lists stayed empty. No click was sent.
Local script: `/opt/d3/tmp/opencode/serbian-selection-pair.py`; captures and host logs in the same
directory: `serbian-selection-{seed,range}.{capture,host.log}`.

### Calc cursor inside a selection and Serbian Converter candidate (2026-12-08)

On **25.2.3.2 and 25.8.7.3**, [`test_calc_cursor_status.py`](../tests/test_calc_cursor_status.py)
subscribed once to `.uno:GoToCell` on the Calc frame, without executing the command. The first
enabled status arrived synchronously. Both releases reported the same results on a non-first sheet:

| How B2:C2 was selected | Status from that frame |
|---|---|
| Start at B2, extend right | `$B$2` |
| Start at C2, extend left | `$C$2` |
| Keep the latter selection; bring another document at F8 to the front | `$C$2` (other frame: `$F$8`) |
| Directly select B2:C2 as in the upstream Calc gate | `$B$2` |

The probe checked that the selection and Undo history survived the status read. In an exploratory
25.8 control the model's structured view data stayed at `(0,0)` as the cursor moved; the controller's
opaque view record changed. The host uses **frame status**, not either serialized snapshot or VBA.

**Private hooks-off OXT:** `622897dc76e3a5440842c9b48e52f1ee0164b7e6b62232bc867500ca50af51ca`,
`/opt/d3/tmp/opencode/cursor-host-dist/pluginhost-linux_x86_64.oxt`. Installed `pluginhost.so`
(`b947275a…`) and `content/runtime.js` (`f09296db…`) matched in both release profiles. The selection
size, sheet and single-rectangle checks still apply. For rectangles larger than one cell the host
requires one view of the session model and an absolute A1 status address inside that selection.
It captures the cell in the returned range; it does not dispatch a move or guess the upper-left cell.

| Gate on that private OXT | 25.2.3.2 and 25.8.7.3 observations |
|---|---|
| Unmodified Serbian Converter, physical Calc **Convert to Latin**, B2:C2 selected | B2 `Жена` → `Žena` (TEXT); C2 remained FORMULA `="Жена"`, displaying `Жена`. D2 `42` and E2 `sentinel-e2` stayed intact. One Undo restored all four cells; Redo reproduced their converted state. |
| Same plugin, Writer | Leading and trailing paragraph-mark selections both produced `KEEP`, `Žena`, `AFTER`; Undo restored `Жена`, Redo restored `Žena`, paragraph breaks intact. |
| Active-cell fixture | C3 selected alone and C3 active at the right of B3:C3 both read C3's distinctive value. Each wrote `PASSED` in A1, then one Undo cleared A1 without touching either seeded cell. |
| Date Picker ISO | Numeric dates in B3:D3, one Undo, saved ODS reopened with the dates and unchanged E3 formula. |
| Default selection fixture | All seven same-profile IPC documents passed (four Calc, three Writer). |
| Forced worker delivery | Disposing the first panel removed its pending source; the surviving panel created the browser, handshook and hid. |

These gates exited **0**, Office exited **0**, and no new profile minidump appeared. GTK/ATK warnings
remain. The original `9c078c3b…` package is unchanged and does not inherit these passes. The distinct
remote-open and Writer shutdown failures in item 102 remain unresolved.

**Other regression receipts:** On 25.2, a thrown command rolled back the note, the stale comment
handle was refused and the earlier Undo still worked. On 25.8, the genuinely discontiguous C4/E4
selection was refused with `selection must be a single rectangular cell range`, preserving data,
notes and prior Undo. Its first run in a reused profile missed the fresh handshake (test 1, Office
0, no dump); a fresh installation passed. The first active-cell fixture also stopped before dispatch
on both releases because the VBA service was unavailable (test 1, Office 0, no dump). The passing
fixture checks C3 with the controller view record as a test-only oracle on these builds.

Captures under `/opt/d3/tmp/opencode/`: `cursor{252,258}-{status,serb,writer,method,method-fixed,date,selection,worker}.capture`,
`cursor258-{multiarea,neg-fresh}.capture`, `cursor252-rollback.capture`, `cursor258-dirtest.capture`.
The extension runs have matching `.host.log` files. Static gate: `scripts/run_stage_tests.sh` exited 0.

### Writer Text Highlighter: physical Apply and Revert on a selected span

**PASS on Linux GTK3/X11, LibreOffice 25.2.3.2 and 25.8.7.3.** Both fresh profiles used the same
hooks-off cursor candidate `622897dc76e3a5440842c9b48e52f1ee0164b7e6b62232bc867500ca50af51ca`
(installed library `b947275a…`, runtime `f09296db…`). The upstream `texthighlighter` 1.0.0 tree
`1ab39f9d…` was clean at marketplace commit `82f3349a…`.

[`test_upstream_text_highlighter.py`](../tests/test_upstream_text_highlighter.py) opened Writer
by same-profile IPC and selected the **second** `mark` in `KEEP mark and mark AFTER [prior edit]`.
AT-SPI identified the `Apply` and `Revert` buttons in the floating `Plugin Host` frame by the
web document's URI (`pluginhost://texthighlighter.plugin.invalid/index.html`); `xdotool` physically
clicked each. UNO read the body and every character's highlight and shading after each click:

| State | First `mark` | Selected `mark` | Document language | Selected span's proofing language | Undo stack (newest first) |
|---|---|---|---|---|---|
| Before | green | cyan | en-US | de-DE | prior typing |
| Apply | green | yellow | fr-FR | de-DE | `Plugin command #1`, prior typing |
| Revert | green | cyan | en-US | de-DE | prior typing |

Both runs retained the exact body, including ` [prior edit]`, and unchanged highlights outside the
four selected characters. A subsequent native Undo removed only that prior edit. Both tests and
Office exited **0** with **no new dump**. Each capture ends `PASS physical Text Highlighter
Apply/Revert; prior edit survived`; GTK emitted a GtkPlug warning. Captures/host logs:
`/opt/d3/tmp/opencode/highlight-{252,258}-622.{capture,host.log}`. This covers the upstream buttons
with the default yellow on a selected span; the older collapsed-selection search fixture is separate.

**Handshake race in `tests/test_get_selected_text.py` (fixed).** The test took its log mark *after*
opening the document, but the panel can handshake during `loadComponentFromURL`, before the deck
request. The handshake then fell before the mark and the test reported `No fresh handshake` while a
post-mark fixture command was visible. The mark now precedes document creation at all four call
sites. Eight launches sharing one initially fresh profile on 25.8.7.3: **0 handshake races**, 6 PASS, 1 empty-reply failure
(`A1`–`A3` all `""`, office exit 0) and 1 remote-UNO open hang.

**GetSelectedText empty replies (25.8.7.3, remote UNO).** A subsequent 12-run batch on one
profile had 11 passes and one multi-cell mismatch (run 8); no handshake failures or hangs.
In that run, the intended Calc sheet contained `sep=""`, `def=""`, and `pipe="cell-a|42.00|37.5%|3"`.
UNO reported `B3:E3` both after selection and after the command. The post-open log had one fixture
session, and the office exited 0 without a dump. The last read and write reached the intended sheet;
the log does not sample the selection at the first two reads. The fixture started all three reads
from `init`, which could run before selection. The gate now waits for the page to register its read
handler, marks the log, then dispatches one **Read selection** action to the owning frame. The pass
criterion remains the document contents and clean shutdown.

**Revised fixture, default seven-document IPC gate.** On 25.8.7.3, the formerly flaky profile
`ph-flake-profile` passed all four Calc and three Writer cases on the available X11 display.
The installed `pluginhost.so` (`0819fbd2…`) and `content/runtime.js` (`f09296db…`) matched the
files in `9c078c3b…`. B3:E3 produced newline, tab and pipe variants of `cell-a`, `42.00`, `37.5%`,
`3`; the partial-word result was `Hello sel=selected text 456` and the paragraph mark produced
`Psel=\nQ`. `get_selected_text: PASS` includes Office status 0 and no new dump. GTK/a11y warnings
were present. Host log: `/opt/d3/tmp/opencode/ph-selection-dispatch-258.log`. One passing run
verifies those edits, not a failure rate. The 25.2.3.2 attempt using `ph-dp252-profile` stopped
**before any case**: `soffice.bin X11 error: Can't open display` and UNO connection refused after
60 s (test exit 1).

**25.2.3.2 follow-up: PASS on local XWayland `:0`.** With GTK3/X11 and the existing display's
authorization, a separate IPC preflight observed `Untitled 1 — LibreOffice Calc`, visible at
1174×907. Then `python3 tests/test_get_selected_text.py` (no flags) ran in `ph-dp252-profile` with
build `bbb07447…`; the installed library and runtime hashes matched `9c078c3b…` as above.
Calc returned `cell-a`, `42.00`, `37.5%`, `3` joined by newline, tab and pipe respectively;
the other sheets returned `a\tb`, `a\nb` and the empty string for all three separator options.
Writer returned `sel=Hello selected text 456`, `Hello sel=selected text 456` and `Psel=\nQ`
(one literal newline). `get_selected_text: PASS`; test and Office exit 0, no new profile minidump.
GtkPlug and accessibility-bus warnings were present. Host log:
`/opt/d3/tmp/opencode/ph-selection-dispatch-252-xwayland.log`. This was a fixture run, not a
physical upstream plugin action or a native-Wayland test.

The GTK3 sidebar seam is unchanged (`plug-rejected`, floating window). ATK/GLib critical lines appear
during the Date Picker run and do not change its exit status; a child process printed
`A connection to the bus can't be made` after the PASS line.

**Item 102 recheck on 25.8.7.3 (`30742500f2d3…`), 2026-12-08.** Same OXT `9c078c3b…`, fresh profiles,
hooks off, GTK3 under Xvfb and a private D-Bus session.

- **Document-open abort, remote UNO** (`tests/test_get_selected_text.py --open=uno`,
  `get-selected-text`): six trials, **5 PASS and 1 FAIL**, **0 crashes and 0 dumps**. The failure
  (`ph-102a-run2.log`) was a panel handshake race: the test found a stale
  `command|ok|get-selected-text` line instead of a fresh handshake, the office exited 0 and wrote no
  dump. It is not the recorded SIGABRT on `cppu_threadpool`. Ten further trials gave 8 PASS and
  2 timeouts (rc=124) whose last line was `document open begin mode=uno kind=calc`; both hung inside
  the remote-UNO open (consistent with the recorded clipboard-wait hang) and were killed by the outer
  timeout with no dump. Across sixteen trials: 13 PASS, 2 open hangs, 1 handshake race, and
  **no SIGABRT or dump**. A watcher then attached `gdb` to the stuck `soffice.bin` 30 s after
  `document open begin mode=uno kind=calc` in trial 9 of a further run: thread `cppu_threadpool`
  was in `g_main_loop_run` ← `gtk_clipboard_wait_for_contents` ← `gtk_clipboard_wait_for_targets`
  ← `TransferableDataHelper::InitFormats` ← `SfxShell::GetSlotState` ← `Menu::Activate` ←
  `SystemWindow::SetMenuBar` ← `framework::Desktop::loadComponentFromURL`. **No host frame is on the
  stack**. This matches the recorded `thirdchecked-uno` hang and the item-14 ownership map; the run
  was stopped by the watcher after the capture (`/opt/d3/tmp/hang/stacks-run9.txt`, 47 threads).
- **Remote-open abort signature (separate runs from the live hang).** Trial 25's last marker was
  `document open begin mode=uno kind=writer`; by the time `gdb` attempted to attach, the process had already
  aborted (`Unable to attach: program terminated with signal SIGABRT`). A fresh minidump was written
  within 5 s and the office died: `bd9bb7cf-c5b3-4d9a-25a5cb91-e43d5535.dmp` (1,476,488 bytes,
  SHA-256 `51e4d89ab892802bea34b5c53035e5ffc4080a886fc3afe6c5b2cfc2a5118df7`). The exception stream
  records `EXCEPTION_SIGIOT` on thread `0x31ce77`. Two more independent dumps from Calc opens
  (`975a169a-9469-44cf-7f749cb6-77365b46.dmp`, SHA-256
  `91575303dee9e1cdac61403056ee9d2ec3f8299ab99415cd1e1297ed4d3ae016`; and
  `e3939d87-3ea7-4266-311c3089-a0370d1f.dmp`, SHA-256
  `2031c28362d4c172d6f8ee6934dc1a81760dd02fab36040722eb97622c376943`) share the same libc
  instruction offset (`+0x9ebec`) and leading module-relative stack words, including JSC `+0x18f6180`
  and WebKit `+0x71746f`. This comparison scans stack memory; it is not a symbolized unwind.
  It supports a recurring abort signature. No live stack and later dump were captured from the same
  process to establish the transition from clipboard wait to abort. In the last batch, seven of nine
  launches passed, one missed the handshake and one aborted during Calc open.
- **Writer shutdown SIGSEGV** (`tests/test_command_rollback.py`, `command-rollback-refused`): seven runs,
  all **PASS**, office exit 0, **no dump**. Six were plain; the seventh kept a live X11 clipboard owner
  (`xclip`) for the whole run (the wrapper's 143 came from its own `pkill -f` matching its shell, after
  the test had printed PASS). The `SwFEShell::GetObjCntTypeOfSelection` fault did not recur under
  either condition. The matched-close control (`tests/test_command_rollback_matched_close.py`) also
  passed on 25.8.7.3 (exit 0, no dump, empty X11 clipboard owners). A targeted probe (an embedded
  graphic selected, a live clipboard owner kept through shutdown) produced **no minidump**: the
  office was still alive 6 s after `terminate()`, but text-selection and no-clipboard-owner controls
  behaved the same, and the captured main thread was idle in the GTK event loop with no Writer
  clipboard frame. That shutdown delay is therefore not attributed to the recorded
  `SwFEShell::GetObjCntTypeOfSelection` fault. Ten more trials with a fresh profile each (five
  same-title command runs and five matched-close runs with PropertyDeck, Undo/Redo and a cleared
  modified flag) all passed with no dump: **eighteen shutdown runs** without a recurrence.

The later batch added ten passing Writer trials with no dump. None of the three **open** dumps is
evidence about the **shutdown** fault. Keep the original reproducers and collect the first new stack
with the pre-close state on recurrence; more clean shutdown counts alone cannot attribute a cause.

### R7: проверка только открытия 85 пакетов

LibreOffice 7.5.3.2 Linux x86_64, OXT `4df0e2ac8486e0f66d334a6df7fd35e4d57025003a1c1e2d30130f49609e04fb` ([сборка](../build/r7-runs/open-only._zxnei6_/setup.json)). Для каждой поставки — пустой документ, отдельный профиль и только открытие Plugin Host. **Окно создано для 85/85; 81/85 завершили загрузку страницы и рукопожатие.** В течение 15 секунд `r7c-chatllm`, `slider-diagram` и `slider-query` ответили на рукопожатие, но WebKit не сообщил о завершении загрузки; для `youtube` не получен ни один из двух сигналов. Это ограниченное по времени наблюдение, не доказательство окончательного отказа. [Все 85 результатов](../build/r7-runs/open-only._zxnei6_/summary.jsonl) · [Команда повтора](R7_CATALOG.md#быстрая-проверка-открытия).

**Уточнение для `slider-query` 09.26.03.02:** при `R7_OPEN_SECONDS=45 python3 tests/test_r7_open.py slider-query` в свежем профиле Calc на том же OXT подтверждена ошибка входной страницы. Через 78 мс после создания окна запрос `pluginhost://slider-query.plugin.invalid/index.html` завершился с `plugin resource not found`; хост показал `failure-page`, а через 4 мс зарегистрировал рукопожатие. За 45,08 с успешной загрузки не было. Установленный `config.json` указывает `variations[0].url = index.html`, но такого файла в пакете нет. `store.commercial.landingUrl` — внешняя страница продукта, а не файл запуска. [Хронология](../build/r7-runs/open-only.yqw9zqej/slider-query/host.log) · [Результат проверки](../build/r7-runs/open-only.yqw9zqej/slider-query/open.json).

**Уточнение для `r7c-chatllm`: открытие подтверждено.** `R7_OPEN_SECONDS=45 python3 tests/test_r7_open.py r7c-chatllm` в свежем профиле Writer на том же OXT завершился с кодом 0 за 2,0 с наблюдения. В [журнале](../build/r7-runs/open-only.5ol68hdn/r7c-chatllm/host.log) после создания окна в `18:45:01.245` зарегистрированы рукопожатие в `18:45:01.579` и `webhost|loaded` в `18:45:01.690`. Ошибок загрузки в журнале нет. Причина отсутствия `loaded` в [первом прогоне](../build/r7-runs/open-only._zxnei6_/r7c-chatllm/host.log) не установлена. С учётом этого повтора открытие подтверждено хотя бы один раз для 82 из 85 пакетов на этой сборке. [Результат теста](../build/r7-runs/open-only.5ol68hdn/summary.jsonl).

**Уточнение для `slider-diagram` 10.0.0: открылось окно хоста со страницей ошибки.** В свежем профиле Impress 7.5.3.2 на том же OXT `R7_OPEN_SECONDS=45 python3 tests/test_r7_open.py slider-diagram` вернул код 1 (`failure-page`). В установленном `config.json` для `slide` указан `variations[0].url = plugin-main.html`; проверка `stat` подтвердила отсутствие этого файла. В [журнале](../build/r7-runs/open-only.82z05e27/slider-diagram/host.log) в `18:45:57.974` запрос `plugin-main.html` завершился с `plugin resource not found`, в `18:45:58.019` хост показал `failure-page`, в `18:45:58.024` зарегистрировал рукопожатие. За 45,06 с успешной загрузки не было. [Результат](../build/r7-runs/open-only.82z05e27/summary.jsonl) · [Сборка](../build/r7-runs/open-only.82z05e27/setup.json). Итог остаётся 82 из 85: у двух пакетов Slider отсутствует входной файл, для YouTube загрузка не подтверждена.

#### Страница ошибки хоста больше не регистрирует рукопожатие

В Linux-обработчике `WebHostLinux::onScriptMessage` сообщения не передаются в протокол плагина, пока отображается страница ошибки хоста. Успешная страница по-прежнему может отправить рукопожатие до события `loaded`.

Проверка двух установленных пакетов в отдельных свежих профилях LibreOffice 7.5.3.2, на [одном кандидатном OXT](../build/r7-runs/open-only.zkdw2nkx/setup.json), SHA-256 `fdd089cee6f77dbd122b2ac69743c5485eac6fbaa57eefb8851fa40e784187ac`:

| Пакет | Загрузка | Рукопожатие |
|---|---|---|
| [Slider Diagram, Impress](../build/r7-runs/open-only.zkdw2nkx/slider-diagram/host.log) | Отсутствует `plugin-main.html`; хост показал `failure-page` | Нет за 45,12 с наблюдения (на [прежней сборке](../build/r7-runs/open-only.82z05e27/slider-diagram/host.log) было после `failure-page`) |
| [Hello World, Writer](../build/r7-runs/open-only.zkdw2nkx/hello-world/host.log) | `loaded` в 18:53:54.059 | Есть, в 18:53:53.777 |

С `PH_OXT`, указывающим на `build/r7-catalog/failure-page-host-dist/pluginhost-linux_x86_64.oxt`, команда `R7_OPEN_SECONDS=45 python3 tests/test_r7_open.py slider-diagram hello-world` вернула 1: открытие отсутствующей страницы ожидаемо не прошло. [Оба результата](../build/r7-runs/open-only.zkdw2nkx/summary.jsonl) соответствуют проверке исправления. Остальные пакеты на этом OXT не перепроверялись.

#### Полный каталог после исправления страницы ошибки

Проверены все 85 установленных пакетов, каждый в отдельном свежем профиле LibreOffice 7.5.3.2 Linux x86_64. На [OXT `fdd089cee6f77dbd122b2ac69743c5485eac6fbaa57eefb8851fa40e784187ac`](../build/r7-runs/open-only.nfamf3xt/setup.json) все 85 создали окно; **82 завершили загрузку и рукопожатие за один прогон**. [Сравнение по идентификаторам](../build/r7-runs/open-only.nfamf3xt/comparison.json) с прежним OXT `4df0e2ac…` ([полный прогон](../build/r7-runs/open-only._zxnei6_/summary.jsonl) и [повтор `r7c-chatllm`](../build/r7-runs/open-only.5ol68hdn/summary.jsonl)): набор открывшихся пакетов совпал, потерь и новых открытий нет.

| Пакет | Результат на новом OXT | Рукопожатия в журнале |
|---|---|---|
| [Slider Diagram · Impress](../build/r7-runs/open-only.nfamf3xt/slider-diagram/host.log) | Нет `plugin-main.html`; показана страница ошибки | 0 |
| [Slider Query · Calc](../build/r7-runs/open-only.nfamf3xt/slider-query/host.log) | Нет `index.html`; показана страница ошибки | 0 |
| [YouTube · Writer](../build/r7-runs/open-only.nfamf3xt/youtube/host.log) | За 45,08 с нет события `loaded` | 0 |

[Все 85 результатов](../build/r7-runs/open-only.nfamf3xt/summary.jsonl). Код выхода 1 соответствует трём неоткрывшимся пакетам. Проверка касается только открытия. Команда из корня проекта:

```bash
R7_OPEN_SECONDS=45 LO_PROGRAM="$PWD/build/lo753target/root/opt/libreoffice7.5/program" \
  PH_OXT="$PWD/build/r7-catalog/failure-page-host-dist/pluginhost-linux_x86_64.oxt" \
  PLUGINHOST_PLUGINS_DIR="$HOME/.local/share/PluginHost/plugins" python3 tests/test_r7_open.py
```

### Qt5 VCL: первое открытие в Writer 7.5.3.2

На ветке `qt.7.5` проверен существующий OXT `fdd089cee6f77dbd122b2ac69743c5485eac6fbaa57eefb8851fa40e784187ac` без замены браузера: свежий профиль официального Writer 7.5.3.2, Xvfb, `SAL_USE_VCLPLUGIN=qt5 QT_QPA_PLATFORM=xcb GDK_BACKEND=x11`. [Проба](../build/r7-runs/qt5-review-probe.py) выбрала `soffice.bin` по URI профиля и проверила `/proc/<pid>/maps`: единственная библиотека VCL-плагина — `libvclplug_qt5lo.so`. При открытии Hello World родитель не оказался `GtkSocket`; [хост](../build/r7-runs/qt5-review.um0djwod/host.log) выбрал `mode=floating`, зарегистрировал рукопожатие и `loaded`. `xdotool search --onlyvisible` нашёл окно `Plugin Host` (XID `4194318`), после закрытия проверка завершилась с кодом 0. [Снимок](../build/r7-runs/qt5-review.um0djwod/open.json) · [Журнал запуска](../build/r7-runs/qt5-review-probe.log).

Это открытие одного плагина с WebKitGTK внутри процесса Office на X11. Работу на сборке заказчика, в закреплённой панели, на native Wayland или без установленных библиотек GTK этот опыт не подтверждает. Сравнение 82/85 выше относится к VCL `gtk3`.

### ADR-004: штатный AlterOffice запускается с Qt5; открытие Plugin Host заблокировано

Проверено 2026-12-09 на Linux x86_64 / Xvfb с раздельными профилями Writer и Impress. Кандидат `build/r7-catalog/failure-page-host-dist/pluginhost-linux_x86_64.oxt`, SHA-256 `fdd089cee6f77dbd122b2ac69743c5485eac6fbaa57eefb8851fa40e784187ac`; оба пакета из ревизии `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`. Для повторения из корня проекта:

```sh
export LO_EXECUTABLE=/usr/local/bin/alteroffice
export PH_OXT="$PWD/build/r7-catalog/failure-page-host-dist/pluginhost-linux_x86_64.oxt"
export PLUGINHOST_PLUGINS_DIR="$HOME/.local/share/PluginHost/plugins"
SAL_USE_VCLPLUGIN=qt5 QT_QPA_PLATFORM=xcb python3 tests/test_r7_open.py --smoke
```

- **AlterOffice 2026.2.1.1**, build `6d96de8aff889cb0e33766577a7a2a9f4fe0f9d5`: `unopkg list` подтвердил регистрацию OXT. В [первом прогоне](../build/r7-runs/open-only.bmkckej1/hello-world/office.log) ошибка возникла при выборе `PluginHostDeck`, до создания окна и рукопожатия. Отдельно: при завершении Impress — статус 134. В [проверке с Qt/xcb](../build/r7-runs/open-only.14yxzdjj/summary.jsonl) `/proc` для каждого профиля показал только VCL `qt5`, а список доступных панелей в обоих редакторах был пуст. При [запуске Writer без SAL_USE_VCLPLUGIN](../build/r7-runs/open-only.0tfdrawh/summary.jsonl) также загружен `qt5`. Версия GTK, движок JavaScript и работоспособность плагинов не выводятся из этих наблюдений.
- **Диагностика, не решение:** попытка открыть пустую панель командой `.uno:Sidebar` привела к `Signal 6` в [Writer](../build/r7-runs/open-only.mz0c0qpc/hello-world/office.log) и [Impress](../build/r7-runs/open-only.mz0c0qpc/slider-diagram/office.log). Тест оставляет отсутствующую панель явной ошибкой. Открытие каталога на AlterOffice не запускалось.
- **Контроль LibreOffice 7.5.3.2, Qt5/xcb**, тот же OXT: [exit 0, результаты](../build/r7-runs/open-only._hwk4s2i/summary.jsonl). Hello World: отображённое окно, `loaded`, рукопожатие, фокус перешёл в плагин и обратно в Writer. Закрытие документа убрало окно; в новом документе появилось окно с новым рукопожатием. Slider Diagram: окно с ошибкой отсутствующего `plugin-main.html`, без `loaded` и рукопожатия за 15 секунд. Оба редактора штатно завершились. Проверка не имитирует закрытие кнопкой заголовка; документ не редактировался, Undo не применим.
### ADR-004: регистрация Sidebar и контекст активного окна AlterOffice

[Диагностический скрипт](../tests/probe_sidebar_registration.py) прочитал конфигурацию UNO из запущенного AlterOffice 2026.2.1.1 в тех же двух профилях `open-only.14yxzdjj`, без повторной установки OXT и без команды открытия панели. В обоих процессах подтверждены VCL `qt5` и активность проверяемого окна.

| Профиль | Модуль и контекст по событию контроллера | Конфигурация → панели активного окна |
|---|---|---|
| [Writer, Hello World](../build/r7-runs/open-only.14yxzdjj/hello-world/sidebar-frame.json) | `com.sun.star.text.TextDocument` / `Text` | 15 дек и 53 панели в реестре → `frame_decks: []` |
| [Impress, Slider Diagram](../build/r7-runs/open-only.14yxzdjj/slider-diagram/sidebar-frame.json) | `com.sun.star.presentation.PresentationDocument` / `DrawPage` | 15 дек и 53 панели в реестре → `frame_decks: []` |

У `PluginHostDeck` и `PluginHostPanel` одинаковые `ContextList`: `WriterVariants, any, visible`, `Calc, any, visible`, `Impress, any, visible`; `DeckId` панели равен `PluginHostDeck`, `ImplementationURL` ведёт к `private:resource/toolpanel/org.example.pluginhost/PluginHostPanel`. Встроенная `PropertyDeck` с `any, any, visible` также присутствует в реестре и отсутствует в списке окна. Таким образом, регистрация XCU дошла до живой конфигурации, а замена `Text` или `DrawPage` в правилах плагина не объяснила бы отсутствие встроенной деки. Причина пустого списка на уровне окна не установлена. После чтения данных завершение процессов не прошло проверку: Writer — статус 139, Impress — 134, без новых дампов профилей. Плагины в этом опыте не открывались.
### ADR-004: контроль в новых профилях AlterOffice без OXT

Тот же `tests/probe_sidebar_registration.py`, AlterOffice 2026.2.1.1, Xvfb, Qt5/xcb и те же способы открытия документов. Для каждого редактора создан отдельный профиль в новом каталоге `build/r7-runs/adr004-control-no-oxt`; `unopkg` не запускался. Сравнение живой конфигурации с профилями `open-only.14yxzdjj`:

| Активное окно / контекст | Реестр: деки / панели (без OXT → с OXT) | `Sidebar.Decks.ElementNames` (без OXT → с OXT) |
|---|---|---|
| Writer / `Text` | [14 / 52](../build/r7-runs/adr004-control-no-oxt/writer.json) → [15 / 53](../build/r7-runs/open-only.14yxzdjj/hello-world/sidebar-frame.json) | `[]` → `[]` |
| Impress / `DrawPage` | [14 / 52](../build/r7-runs/adr004-control-no-oxt/impress.json) → [15 / 53](../build/r7-runs/open-only.14yxzdjj/slider-diagram/sidebar-frame.json) | `[]` → `[]` |

Во всех четырёх случаях окно активно, фактический VCL — `qt5`, а `PropertyDeck` присутствует в реестре. Без OXT отсутствуют именно `PluginHostDeck` и `PluginHostPanel` из проверяемых записей. Пустой список дек воспроизводится без Plugin Host; это не доказывает, что в обычном графическом сеансе боковая панель недоступна. После чтения данных [Writer](../build/r7-runs/adr004-control-no-oxt/writer.log) завершился со статусом 139, [Impress](../build/r7-runs/adr004-control-no-oxt/impress.log) — 134, новых дампов профилей нет. Те же статусы наблюдались с OXT. Критерии открытия плагинов не достигнуты.
### ADR-004: штатная панель «Свойства» на рабочем столе AlterOffice Writer

Свежий профиль `build/r7-runs/adr004-real-desktop/profile`, без OXT. Штатный `/usr/local/bin/alteroffice --writer`, рабочий стол GNOME/XWayland `:2` (не Xvfb), Qt5/xcb. Во всех трёх измерениях один документ «Без имени 1», PID `2703870`, XID `33554456`. В живом реестре 14 дек, `PropertyDeck` присутствует, `PluginHostDeck` отсутствует.

| Действие | Видимое состояние | `Sidebar.Decks.ElementNames` активного окна |
|---|---|---|
| Запустить Writer | [Боковой панели нет](../build/r7-runs/adr004-real-desktop/before.png) | [`[]`](../build/r7-runs/adr004-real-desktop/start.json) |
| Активировать штатный пункт «Вид → Боковая панель» через действие элемента интерфейса | [Справа появилась полоса значков](../build/r7-runs/adr004-real-desktop/after.png) | [7 дек, включая `PropertyDeck`](../build/r7-runs/adr004-real-desktop/after.json) |
| Активировать кнопку «Свойства (Ctrl+Alt+1)» на этой полосе | [Развёрнута панель «Свойства»: «Стиль», «Символы», «Абзац»](../build/r7-runs/adr004-real-desktop/properties.png) | [Те же 7 дек](../build/r7-runs/adr004-real-desktop/properties.json) |

Использованы действия доступности самих элементов GUI, без прямой диспетчеризации `.uno:Sidebar`. В этом Writer пустой список до включения боковой панели не означает отсутствия зарегистрированных дек; после включения список уже заполнен, даже когда видна только полоса значков. Окно оставлено открытым. Результат не проверяет Plugin Host, Impress или завершение процесса.
### ADR-004: Hello World открыт в AlterOffice Writer на рабочем столе

AlterOffice 2026.2.1.1, GNOME/XWayland `:2`, Qt5/xcb. Кандидат `build/r7-catalog/failure-page-host-dist/pluginhost-linux_x86_64.oxt` (SHA-256 `fdd089cee6f77dbd122b2ac69743c5485eac6fbaa57eefb8851fa40e784187ac`) установлен штатным `unopkg` в новый профиль `build/r7-runs/adr004-desktop-oxt/profile`: [регистрация](../build/r7-runs/adr004-desktop-oxt/install.log). Плагин `hello-world` 1.0.1 из установленного каталога. Первый раздельный замер сохранил пустой список, но при следующем подключении активное окно уже не было доступно. Повторный запуск в том же изолированном профиле выполнил чтение и активацию в одном соединении UNO.

1. Writer (PID `2713551`, XID `33554452`): [список дек пуст до открытия](../build/r7-runs/adr004-desktop-oxt/cycle.json). Действие доступности штатного пункта **Вид → Боковая панель** вернуло `true`.
2. То же окно: [после открытия UNO перечислил 9 записей](../build/r7-runs/adr004-desktop-oxt/activate.json), в том числе `PluginHostDeck`; `activate(True)` для этой деки вернулся успешно.
3. [Журнал хоста](../build/r7-runs/adr004-desktop-oxt/host.log): `mode=floating`, `created|hello-world`, `handshake|hello-world` в 22:33:56.636, затем `webhost|loaded` в 22:33:56.791. [Окно](../build/r7-runs/adr004-desktop-oxt/window.json) `Plugin Host` принадлежит тому же PID; на [снимке](../build/r7-runs/adr004-desktop-oxt/hello-world.png) видны заголовок Hello World, поле `No text selected` и чеклист плагина.

Подтверждено первое открытие, а не только активация деки. Окно оставлено открытым. Переключение фокуса, закрытие/повторное открытие, завершение Office и отрицательный контроль Slider Diagram в Impress этим опытом не проверялись. Документ не изменялся.
### ADR-004: два контроля AlterOffice на рабочем столе через повторяемый runner

`tests/test_r7_open.py --desktop --smoke` использует текущий дисплей и сессионную шину, запускает редакторы последовательно в разных новых профилях и ищет видимое окно `Plugin Host` по PID редактора. Для AlterOffice при пустом списке дек runner один раз активирует штатный пункт **Вид → Боковая панель**, ждёт появления дек и активирует `PluginHostDeck`. При повторном открытии уже включённая панель не переключается. Воспроизведение на XWayland из корня проекта (с действующими `DISPLAY` и `XAUTHORITY` рабочего стола):

```sh
LO_EXECUTABLE=/usr/local/bin/alteroffice SAL_USE_VCLPLUGIN=qt5 QT_QPA_PLATFORM=xcb \
  PH_OXT="$PWD/build/r7-catalog/failure-page-host-dist/pluginhost-linux_x86_64.oxt" \
  PLUGINHOST_PLUGINS_DIR="$HOME/.local/share/PluginHost/plugins" \
  python3 tests/test_r7_open.py --desktop --smoke
```

AlterOffice 2026.2.1.1, дисплей `:2`; [параметры и SHA-256 OXT](../build/r7-runs/open-only.mn72ix4_/setup.json), [профили, фактический VCL `qt5`, ревизии и сводка](../build/r7-runs/open-only.mn72ix4_/summary.jsonl). **Итог: код 1.**

- **Hello World / Writer:** [рукопожатие и `loaded` в двух разных документах](../build/r7-runs/open-only.mn72ix4_/hello-world/host.log). Подтверждены видимое окно, фокус в плагине и затем обратно в документе, исчезновение окна при закрытии документа и открытие в новом. Отдельно: [при завершении](../build/r7-runs/open-only.mn72ix4_/hello-world/office.log) `corrupted double-linked list`, статус 134, новых дампов профиля нет. Это не чистое завершение.
- **Slider Diagram / Impress:** диагностическое открытие пустой презентации через remote UNO. В списке появилась `PluginHostDeck`. [Журнал](../build/r7-runs/open-only.mn72ix4_/slider-diagram/host.log) зафиксировал отсутствие `plugin-main.html` и `failure-page`, без успешной загрузки или рукопожатия. К концу 15-секундного наблюдения видимого окна этого PID уже не было; [процесс аварийно завершился](../build/r7-runs/open-only.mn72ix4_/slider-diagram/office.log) со статусом 134. Видимая страница ошибки не подтверждена.
- Одно диагностическое изменение — запрос `--impress` через штатный launcher и IPC того же профиля вместо remote UNO — [истекло по тайм-ауту](../build/r7-runs/open-only.p2qf_sxd/slider-diagram/office.log) до активации плагина. Такой маршрут в runner не включён. Сравнение каталога не запускалось. Документы не редактировались, Undo не применим.

### ADR-004: завершение Writer после двух документов без OXT

[Контрольный скрипт](../tests/probe_writer_properties_cycle.py) запущен через `/opt/alteroffice2026.2/binaries/python` на том же рабочем столе `:2` с новым `PLUGINHOST_PROFILE_DIR`, без установки OXT. AlterOffice 2026.2.1.1 загрузил `qt5`; в реестре 14 дек, `PluginHostDeck` отсутствует. Вместо отдельного окна плагина фокус проверялся **внутри** окна Writer: ввод «Базовый» встроенной панели «Свойства» получил фокус, затем фокус вернулся в абзац первого документа. Документ UID `1` закрыт; через обычный IPC открыт другой Writer-документ (UID `2`), в нём показаны «Свойства», документ закрыт. [Протокол фокуса, документов и завершения](../build/r7-runs/writer-properties-focus-control/control.json).

Только после этих действий проверка завершения [вернула статус **139**](../build/r7-runs/writer-properties-focus-control/office.log), без новых дампов профиля. В прогоне [с OXT](../build/r7-runs/open-only.mn72ix4_/hello-world/office.log) статус был **134** (`corrupted double-linked list`), также без новых дампов. Таким образом, аварийное завершение возможно и без расширения; совпадение причин или воспроизведение ошибки аллокатора этим не доказано. [Первый неполный контроль](../build/r7-runs/writer-properties-exit-control/office.log) остановился при попытке передать фокус кнопке панели: его статус 0 не относится к полному циклу. Для полного цикла использовалось поле ввода. Проверка чистого выхода остаётся обязательной.
### ADR-004: нативные стеки завершения Writer с OXT и без него

AlterOffice 2026.2.1.1, дисплей `:2`, Qt5/xcb, отдельный новый профиль на запуск. С OXT использован тот же кандидат `fdd089cee6f77dbd122b2ac69743c5485eac6fbaa57eefb8851fa40e784187ac` и Hello World. [Диагностический драйвер](../tests/trace_writer_shutdown.py) запускает прежние циклы и подключает GDB по PID и профилю `aoffice.bin` **после закрытия второго документа, перед `desktop.terminate()`**. При сигнале сохраняет стек остановленного потока и краткие стеки остальных, затем передаёт сигнал процессу. Для результата Office читать `native.log` вместе с `cycle.log`: успешное завершение команды GDB не означает чистого выхода Writer.

| Цикл | Действия до выхода | Результат завершения |
|---|---|---|
| Свежий профиль без OXT | [Фокус в «Свойствах» и возврат в документ, оба документа закрыты](../build/r7-runs/writer-native-v3/properties/control.json) | [SIGSEGV, основной поток, `FT_Done_Face`](../build/r7-runs/writer-native-v3/properties/native.log); статус 139 |
| С OXT | [Hello World: фокус, повторное открытие и рукопожатие](../build/r7-runs/writer-native-v1/hello-world/open.json) | [SIGSEGV, основной поток, `FT_Done_Face`](../build/r7-runs/writer-native-v1/hello-world/native.log); статус 139 |
| С OXT, дополнительная попытка поймать прежний SIGABRT | [Цикл завершён](../build/r7-runs/writer-native-v3/hello-world/open.json) | [SIGSEGV в `libQt5XcbQpa.so.5`](../build/r7-runs/writer-native-v3/hello-world/native.log); статус 139 |

В первой паре стек от точки сбоя одинаков на уровне функций и библиотек: `FT_Done_Face` ← `libQt5XcbQpa.so.5` ← `QThreadStorageData::finish` ← `QCoreApplicationPrivate::cleanupThreadData` ← деструкторы `QApplication` и `QtInstance` ← `DeInitVCL`. Третий стек совпадает от `QThreadStorageData::finish` вниз. Это указывает на общий путь освобождения ресурсов при выходе, но не показывает, где и когда память впервые оказалась повреждена. Исходный `corrupted double-linked list` / 134 с OXT не пойман под GDB; общего стека SIGABRT для него нет.

Отдельно: [первый контроль без OXT с поздним подключением](../build/r7-runs/writer-native-v2/properties/control.json) вышел со статусом 0. [Ранняя попытка подключения](../build/r7-runs/writer-native-v1/properties/native.log) остановилась внутри `VM_Version::get_processor_features` до завершения цикла; её стек не использован как свидетельство сбоя при выходе. Критерий чистого выхода не выполнен, код очистки хоста по этой диагностике не менялся.
### ADR-004: что видно при ошибке Slider Diagram в Impress

AlterOffice 2026.2.1.1, рабочий стол `:2`, Qt5/xcb, OXT `fdd089cee6f77dbd122b2ac69743c5485eac6fbaa57eefb8851fa40e784187ac`, Slider Diagram ревизии `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`. Для каждого запуска — новый профиль. [Наблюдатель](../tests/capture_slider_failure.py) выбирает видимое окно `Plugin Host` по PID Office из профиля и сохраняет изменившиеся кадры при появлении `webhost|failure-page`. Нулевой код наблюдателя не проверяет текст снимка: кадры просмотрены отдельно.

| Открытие презентации | Видимое сообщение и протокол | Завершение |
|---|---|---|
| Прежний smoke: пустая презентация через remote UNO | [Окно Impress PID 2726877](../build/r7-runs/slider-desktop-capture2/capture.json), [кадр через 78 мс](../build/r7-runs/slider-desktop-capture2/frame-01.png): `plugin resource not found`. В [журнале](../build/r7-runs/slider-desktop-capture2/host.log) отсутствует `plugin-main.html`, рукопожатий 0. | Через 15 с [окно уже отсутствовало](../build/r7-runs/slider-desktop-capture2/open.json); [статус процесса 134](../build/r7-runs/slider-desktop-capture2/office.log), новых дампов профиля нет. |
| Однослайдовый `control.fodp`, [обычное открытие файла через IPC](../tests/probe_slider_file_ipc.py) | [Окно Impress PID 2727911](../build/r7-runs/slider-desktop-file1/capture.json), [кадр через 77 мс](../build/r7-runs/slider-desktop-file1/frame-01.png): тот же текст; `plugin-main.html` указан в [журнале](../build/r7-runs/slider-desktop-file1/host.log), рукопожатий 0. | [Через 15 с тот же XID виден, документ закрыт, статус Office 0, новых дампов нет](../build/r7-runs/slider-desktop-file1/open.json). |

На обоих снимках видна ошибка ресурса, **но не имя `plugin-main.html`**. Полный текст резервной страницы и URL визуально не подтверждены. Первый вариант наблюдателя на Wnck сохранил [кадр](../build/r7-runs/slider-desktop-capture1/frame-00.png), затем аварийно завершился сам; в двух табличных запусках применён поиск XID через `xdotool`. Результат с файлом не снимает ограничений smoke. Каталог не запускался.

### ADR-004: URL отсутствующей страницы виден в Impress

`WebHostLinux::onLoadFailed` передавал отказ в `LoadState`; при исчерпании попыток `applyLoadAction` вызывал `showFailurePage`, который ставил на загрузку HTML с экранированным URL. Однако обработчик возвращал `FALSE`: по [контракту WebKitGTK](https://webkitgtk.org/reference/webkit2gtk/stable/signal.WebView.load-failed.html) это оставляет включённой штатную страницу ошибки. Теперь обработчик основного окна возвращает `TRUE`, оставляя выбор страницы хосту. Текст страницы больше не называет отсутствие ресурса перезапуском рендерера.

На том же рабочем столе `:2` команда `/usr/bin/python3 tests/capture_slider_failure.py --file-ipc` повторила открытие `control.fodp` в новом профиле AlterOffice 2026.2.1.1 (`qt5`), Slider Diagram ревизии `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`. [Новый кандидат OXT](../build/r7-runs/slider-handled-file/dist/pluginhost-linux_x86_64.oxt), SHA-256 `c5d0c45ec173e412294f20b6bf816760aeea7f2b1663a52d5bc6ec32ecbb219b`, собран в Release с SDK 7.5.3.2, без тестовых хуков.

- [До исправления](../build/r7-runs/slider-desktop-file1/frame-01.png): только `plugin resource not found`. [После, через 74 мс](../build/r7-runs/slider-handled-file/frame-01.png): в окне Impress видны **Plugin host could not load the plugin** и **`https://slider-diagram.plugin.invalid/plugin-main.html`**.
- [Протокол захвата](../build/r7-runs/slider-handled-file/capture.json) и [журнал](../build/r7-runs/slider-handled-file/host.log): PID `2758583`, XID `35651601`, `failure-page`, ноль рукопожатий и ни одного `webhost|loaded`. [Через 15 секунд](../build/r7-runs/slider-handled-file/open.json) тот же XID оставался видим; документ закрылся, Impress вышел со статусом 0, новых дампов нет.

Файловый отрицательный контроль пройден для указанного хеша; Writer на этом кандидате не проверялся. Открытие документа не изменяло содержимое, Undo не применим.

### ADR-004: цикл Writer на том же кандидате, что и файловый контроль Impress

В новый профиль `build/r7-runs/writer-handled-file/profile` [установлен](../build/r7-runs/writer-handled-file/install.log) тот же [OXT с SHA-256 `c5d0c45ec173e412294f20b6bf816760aeea7f2b1663a52d5bc6ec32ecbb219b`](../build/r7-runs/writer-handled-file/candidate.sha256). На рабочем столе `:2` выполнена команда `/opt/alteroffice2026.2/binaries/python tests/test_r7_open.py --open writer --cycle`: AlterOffice 2026.2.1.1, Hello World (ревизия `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`), [загруженный VCL `qt5`, PID 2759690](../build/r7-runs/writer-handled-file/open.json).

- **Действия прошли:** видимое окно Plugin Host получило фокус и вернуло его Writer. После закрытия первого документа окно исчезло; в новом документе открылось снова. [Журнал](../build/r7-runs/writer-handled-file/host.log) фиксирует две разные сессии, в каждой `handshake`, `loaded`, затем `hidden`.
- **Завершение не прошло:** [Writer вышел со статусом 139, новых дампов профиля нет](../build/r7-runs/writer-handled-file/office.log); код runner — 1. Стек этого запуска не снимался. Чистый выход Impress на том же OXT не заменяет проверку Writer; сравнение каталога не запущено.

**Повтор с GDB на этом же OXT.** Перед установкой в новый профиль `writer-handled-native/profile` команда `sha256sum -c build/r7-runs/writer-handled-file/candidate.sha256` вернула `OK`. На дисплее `:2` команда `python3 tests/trace_writer_shutdown.py hello-world build/r7-runs/writer-handled-native` подключила GDB к [Writer PID 2760638, VCL `qt5`](../build/r7-runs/writer-handled-native/target.json) после закрытия второго документа, перед `desktop.terminate()`. [Проверки рукопожатия, загрузки, возврата фокуса и повторного открытия прошли](../build/r7-runs/writer-handled-native/open.json).

[GDB с кандидатом](../build/r7-runs/writer-handled-native/native.log) и [GDB без OXT](../build/r7-runs/writer-native-v3/properties/native.log) остановились в основном потоке на `SIGSEGV` в `FT_Done_Face`. Кадры `#0`–`#13` до `soffice_main` совпадают по показанным функциям и библиотекам после удаления абсолютных адресов (`diff -u` двух списков пуст); два кадра Qt XCB не имеют имён функций. В стеке видны `QThreadStorageData::finish`, `QApplication::~QApplication`, `QtInstance::~QtInstance` и `DeInitVCL`. [Writer с кандидатом завершился с кодом 139, новых дампов нет](../build/r7-runs/writer-handled-native/cycle.log). Совпадение показывает общий путь аварийного завершения, но не причину исходного повреждения. Код очистки хоста не менялся, сравнение каталога остаётся заблокированным.
### ADR-004: штатный выход Writer и `desktop.terminate()` без OXT

После прежнего цикла «Свойства → фокус в документ → закрыть → открыть другой документ → закрыть» у AlterOffice [нет ни одного окна](../build/r7-runs/writer-properties-ui-quit/quit.json): буквальная замена последнего вызова на «Файл → Выход» невозможна. В первой попытке команда **не отправлена**; статус 139 получен уже при очистке теста через UNO. Отдельная [попытка открыть стартовый центр](../build/r7-runs/writer-properties-center-ui/cycle.log) также не дошла до команды выхода.

Для сопоставимой пары после закрытия UID `1` и `2` в обоих запусках через штатный IPC открыт один пустой неизменённый документ Writer (UID `3`). Свежие профили без OXT, AlterOffice 2026.2.1.1, дисплей `:2`, VCL `qt5`, позднее подключение GDB. В обоих случаях `TRACE_WRITER_QUIT_FRAME=1 python3 tests/trace_writer_shutdown.py properties RUN_DIR`; единственное различие в процедуре — `TRACE_WRITER_UI_QUIT=1` или `0`.

| Финальное действие | Результат Office | Нативная диагностика |
|---|---|---|
| [Файл → Выйти из AlterOffice](../build/r7-runs/writer-properties-frame-ui/quit.json), `doAccessibleAction(0)` вернул `true` | [Статус 0, новых дампов нет](../build/r7-runs/writer-properties-frame-ui/control.json) | [GDB: `exited normally`](../build/r7-runs/writer-properties-frame-ui/native.log) |
| `desktop.terminate()` из того же состояния | [Статус 139, новых дампов нет](../build/r7-runs/writer-properties-frame-uno/control.json) | [SIGSEGV](../build/r7-runs/writer-properties-frame-uno/native.log): верхний кадр `0x870` без символа, затем Qt XCB → `QThreadStorageData::finish` → `QCoreApplicationPrivate::cleanupThreadData` → деструкторы `QApplication`, `QtInstance` → `DeInitVCL` |

Путь очистки Qt согласуется с [прежним стеком без OXT](../build/r7-runs/writer-native-v3/properties/native.log); в новой паре верхний кадр не идентифицирован как `FT_Done_Face`. Один чистый выход через меню не доказывает, что другой способ выхода всегда приводит к сбою, и не квалифицирует OXT. Каталог не запускался.
### ADR-004: Hello World и штатный выход Writer с установленным кандидатом

AlterOffice 2026.2.1.1 на `:2`; в [новый профиль](../build/r7-runs/writer-handled-ui-quit/target.json) [установлен](../build/r7-runs/writer-handled-ui-quit/install.log) тот же [OXT `c5d0c45ec173e412294f20b6bf816760aeea7f2b1663a52d5bc6ec32ecbb219b`](../build/r7-runs/writer-handled-ui-quit/candidate.sha256), что и для файлового контроля Impress. Hello World ревизии `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`. Для Writer явно запрошен и фактически загружен VCL `qt5`. Команда: `TRACE_WRITER_QUIT_FRAME=1 TRACE_WRITER_UI_QUIT=1 python3 tests/trace_writer_shutdown.py hello-world build/r7-runs/writer-handled-ui-quit`.

[Открытие, загрузка, рукопожатие, фокус и повторное открытие прошли](../build/r7-runs/writer-handled-ui-quit/open.json). После закрытия второго документа открыт [третий пустой документ UID 3](../build/r7-runs/writer-handled-ui-quit/quit-frame.json); [Файл → Выйти из AlterOffice](../build/r7-runs/writer-handled-ui-quit/quit.json) вернул `true`. **Writer вышел со статусом 139, новых дампов профиля нет** ([проверка процесса](../build/r7-runs/writer-handled-ui-quit/cycle.log)); критерия чистого выхода это не удовлетворяет. В отличие от прежнего падения в `FT_Done_Face` на основном потоке, здесь [GDB остановился на SIGSEGV в `Thread-118`](../build/r7-runs/writer-handled-ui-quit/native.log), вершина стека без символа.

[Журнал хоста](../build/r7-runs/writer-handled-ui-quit/host.log) показывает, что третий документ был пустым, но в нём автоматически создалась **ещё одна сессия Hello World**. Для неё события `panel|disposed` и `webhost|hidden` предшествуют `init-data-failed` и `handshake` с тем же идентификатором сессии. Это основание проверить обработку поздних сообщений при выходе, но не доказательство причины SIGSEGV. В контроле без OXT из такого же третьего окна выход был чистым. Сравнение каталога не запущено.

### ADR-004: поток позднего `ready` при выходе Writer

Тот же Release OXT `c5d0c45ec173e412294f20b6bf816760aeea7f2b1663a52d5bc6ec32ecbb219b`, AlterOffice 2026.2.1.1, дисплей `:2`, Qt5, Hello World той же ревизии. В двух новых профилях повторён выход через меню из третьего документа. Для воспроизведения после установки OXT в `RUN_DIR/profile`: `TRACE_WRITER_MESSAGES=1 TRACE_WRITER_UI_QUIT=1 TRACE_WRITER_QUIT_FRAME=1 python3 tests/trace_writer_shutdown.py hello-world RUN_DIR` с окружением предыдущего запуска. [Точки GDB](../tests/writer_message_probe.gdb.py) наблюдают поставленный бинарник, не меняя OXT.

- **Почему обработка продолжается.** `HostService::parkAttachment` скрывает окно и отсоединяет родителя, сохраняя WebView для повторного открытия. `WebHostLinux::onScriptMessage` по-прежнему принимает сообщение `ready` от `runtime.js`. Обработчик `HostService::createSession` передаёт ключ сессии и JSON через `postToMainThread`; `Task::notify → runSerial → ProtocolAdapter::onPageMessage → handleReady` не проверяет, закрыт ли документ. Для текстового `initData` выполняется `GetSelectedText`; исключение даёт `init-data-failed`, затем хост отправляет пустой `init` и пишет `handshake`. Эта запись не подтверждает доставку ответа странице.
- **Позднее сообщение.** [GDB](../build/r7-runs/writer-message-trace1/native.log) записал на основном LWP `2783093` порядок `disposed → hidden → onScriptMessage → onPageMessage → handleReady → init-data-failed → handshake`. Значит, даже входной WebKit callback пришёл после скрытия, а не только ранее поставленная задача UNO. [Журнал](../build/r7-runs/writer-message-trace1/host.log) связывает `hidden` и `handshake` с третьей сессией. Первый `SIGSEGV` наблюдался **до** этих событий, на другом LWP `2783464` (`Thread-117`, без символа); после продолжения процесса [Writer вышел со статусом 139, без новых дампов](../build/r7-runs/writer-message-trace1/cycle.log). Первый перехваченный сигнал сам по себе не идентифицирует последний фатальный сигнал.
- **Другой порядок при той же процедуре.** Во [втором запуске](../build/r7-runs/writer-message-trace2/native.log) `handshake` прошёл на основном LWP `2784013` **до** `disposed/hidden`; на LWP `2784369` последовали `SIGSEGV` и `SIGABRT`. В стеке `SIGSEGV`: `BigPtrArray::Index2Block ← SwPosition ← SwPaM ← SwUnoInternalPaM ← … ← JNI_proxy_dispatch_call`. Java-инициатор не установлен. После повторного `SIGABRT` GDB потерял доступ к регистрам; [независимый статус Writer — 134, новых дампов нет](../build/r7-runs/writer-message-trace2/cycle.log).

Поздний `ready` реален, но для воспроизведённого сбоя при выходе не обязателен. Стек `handleReady` и стек потока, получившего сигнал, различны. Причинная связь с обработчиком хоста не установлена; критерий чистого выхода остаётся открытым, каталог не проверялся.

### ADR-004: Java-вызов при закрытии третьего документа Writer

На том же OXT `c5d0c45ec173e412294f20b6bf816760aeea7f2b1663a52d5bc6ec32ecbb219b`, AlterOffice 2026.2.1.1 (`qt5`, `:2`), Hello World ревизии `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`. Для двух запусков использованы отдельные профили. В [первой попытке](../build/r7-runs/writer-jni1/native.log) GDB подключился после открытия третьего документа: видны `dispose`, `Invalidate` и деструктор `SwDoc`, но вход Java в `SwUnoInternalPaM` не пойман; [Writer вышел с кодом 139](../build/r7-runs/writer-jni1/cycle.log).

Для захвата стека GDB подключён **до** открытия третьего документа. После установки кандидата в `RUN_DIR/profile` команда — `TRACE_WRITER_JNI=1 TRACE_WRITER_MESSAGES=1 TRACE_WRITER_QUIT_FRAME=1 TRACE_WRITER_UI_QUIT=1 python3 tests/trace_writer_shutdown.py hello-world RUN_DIR` с тем же окружением. [Диагностические точки](../tests/writer_message_probe.gdb.py) запрашивают стек текущего Java-потока через HotSpot `ps()`; OXT не пересобирался. Время ниже — по монотонным меткам GDB, с учётом остановок отладчика, не оценка длительности производственного вызова.

| Наблюдение | Доказательство |
|---|---|
| Поток `GrammarChecking` (Linux TID `2802216`, в HotSpot `Thread-116` с тем же `nid`) вошёл в Writer через `JNI_proxy.dispatch_call`. Инициатор — `org.languagetool.openoffice.Main.doProofreading`. При обновлении `DocumentCache` он вызвал `DocumentCursorTools.getCursor:130 → createTextCursorByRange`. | [Java-стек](../build/r7-runs/writer-jni2/cycle.log), [нативный стек у входа в `SwUnoInternalPaM(SwDoc&)`](../build/r7-runs/writer-jni2/native.log) |
| `SwDoc&` при создании курсора — `0x5ff0cbbcb2c0`. Затем основной поток `2802127` вошёл в `SwXTextDocument::dispose` (через 211 мс), `Invalidate` и `SwDoc::~SwDoc` с `this=0x5ff0cbbcb2c0` (через 1213 мс после входа курсора). Это тот же документ; обращения из Java **после** уничтожения не зафиксировано. Момент возврата JNI не измерялся. | [`WRITER_TRACE` в журнале GDB](../build/r7-runs/writer-jni2/native.log), [единственный открытый документ UID 3](../build/r7-runs/writer-jni2/quit-frame.json) |
| До `dispose` GDB поймал на рабочем потоке `SIGSEGV` без символа; после продолжения процесса сработали точки уничтожения документа и позднего `ready`. Последний `SIGSEGV` — **на основном потоке**, Qt XCB → `QThreadStorageData::finish` → деструкторы Qt. | [Сигналы и LWP](../build/r7-runs/writer-jni2/native.log), [File → Quit принят](../build/r7-runs/writer-jni2/quit.json), [статус Office 139, новых дампов профиля нет](../build/r7-runs/writer-jni2/cycle.log). После исчезновения процесса GDB не смог прочитать регистры. |

Захват идентифицирует Java-вызов в новом воспроизведении, а не восстанавливает Java-стек прежнего запуска `134`. Он не устанавливает причину повреждения или основание менять очистку Plugin Host. Сравнение каталога остаётся заблокированным.

### ADR-004: возврат JNI до уничтожения документа Writer

На OXT `c5d0c45ec173e412294f20b6bf816760aeea7f2b1663a52d5bc6ec32ecbb219b` повторён тот же цикл Hello World в свежем профиле AlterOffice 2026.2.1.1 (`qt5`, `:2`). К команде предыдущего раздела добавлен `TRACE_WRITER_RETURN=1`. [Проба GDB](../tests/writer_message_probe.gdb.py) при входе в `SwUnoInternalPaM` находит охватывающий кадр `JNI_proxy.dispatch_call` и ставит одноразовую точку на инструкцию после этого вызова в HotSpot, с фильтрами по потоку и указателю стека вызывающей стороны. Первая [попытка](../build/r7-runs/writer-jni-return1/native.log) остановилась из-за повторного `silent` в командах GDB; она не измерила возврат. Исправлена только команда наблюдателя.

В [измеренном запуске](../build/r7-runs/writer-jni-return2/native.log) `CURSOR_ENTRY` и `JNI_RETURN` относятся к LWP `2819153`, адресу возврата `0x7d97304c4d0f` и стеку `0x7d9653efae80`. [Стек HotSpot](../build/r7-runs/writer-jni-return2/cycle.log) на том же `nid` показывает `DocumentCursorTools.getCursor:130 → createTextCursorByRange → JNI_proxy.dispatch_call`. Сравнение по монотонным меткам GDB:

| Событие | Поток Linux | Время от возврата JNI |
|---|---:|---:|
| Управление вернулось из нативного JNI в HotSpot (`JNI_RETURN`) | 2819153 | 0 |
| Вход в `SwXTextDocument::dispose` | 2819070 | +133,8 мс |
| `SwXTextDocument::Invalidate` на том же объекте модели | 2819070 | +1134,9 мс |
| Вход в `SwDoc::~SwDoc`; `this` равен аргументу `SwDoc&` при создании курсора (`0x6097c6ec4030`) | 2819070 | +1135,2 мс |

Это порядок событий под отладчиком, не оценка задержек обычного выхода. Измеренный нативный вызов **уже вернулся до начала `dispose`** единственного [документа UID 3](../build/r7-runs/writer-jni-return2/quit-frame.json); время последующего использования возвращённого курсора не измерялось. После возврата был сигнал на рабочем потоке, затем после уничтожения документа — `SIGSEGV` на основном потоке в цепочке Qt XCB → `QThreadStorageData::finish`. [File → Quit принят](../build/r7-runs/writer-jni-return2/quit.json), [код Office 139, новых дампов профиля нет](../build/r7-runs/writer-jni-return2/cycle.log). Причина падения не установлена, каталог не запускался.

### ADR-004: первое ошибочное обращение в паре Memcheck

AlterOffice 2026.2.1.1, VCL `qt5`, рабочий стол `:2`, Valgrind 3.22.0. Два запуска последовательно, раздельные профили: без OXT — панель «Свойства»; с [кандидатом](../build/r7-runs/slider-handled-file/dist/pluginhost-linux_x86_64.oxt) `c5d0c45ec173e412294f20b6bf816760aeea7f2b1663a52d5bc6ec32ecbb219b` — Hello World ревизии `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`. Для обоих: два документа Writer через штатный IPC, панель, возврат фокуса, закрытие; затем третий пустой документ и команда выхода из меню. Репродуктор: `/opt/alteroffice2026.2/binaries/python tests/memcheck_writer_quit.py {properties,hello-world} RUN_DIR` (для Hello World сначала установить OXT в `RUN_DIR/profile`). Он запускает `/usr/local/bin/alteroffice --valgrind`, фиксирует фактический PID Writer и смещения в его отдельном отчёте. Анализировались адресные ошибки; проверка неинициализированных значений и поиск утечек отключены. Логи начального процесса регистрации и WebKit-процессов в сравнение не входят.

| Наблюдение в процессе Writer | Без OXT, [PID 2837286](../build/r7-runs/writer-memcheck1/properties/vg.2837286.log) | С OXT, [PID 2841527](../build/r7-runs/writer-memcheck2/hello-world/vg.2841527.log) |
|---|---|---|
| Самая первая адресная ошибка | 15,132 с, `Invalid write of size 4`, 4096 байт ниже указателя стека, инициализация классов HotSpot | 14,986 с, тот же размер, смещение и стек JVM при открытии первого документа |
| Первое обращение, не относящееся к записям ниже указателя стека | 3:55,938, чтение 4 байт по `0x8` в цепочке JVM/JNI и `libht-liblnglo`; Memcheck не описывает адрес как ранее выделенный блок | **1:53,185**, основной поток, `webkit_javascript_result_unref`: чтение 4 байт со смещением 8 в **уже освобождённом блоке размером 16 байт**; первый документ, до первого закрытия |

В [первой попытке с OXT](../build/r7-runs/writer-memcheck1/hello-world/vg.2839192.log) та же ошибка возникла через 1:52,204. На втором документе под Memcheck истёк 120-секундный тайм-аут ожидания рукопожатия; выход через меню не выполнялся. Зависший при очистке тестовый процесс остановлен, это не результат File → Quit. Повтор — в свежем профиле, с увеличенными тайм-аутами наблюдателя и другим изолированным UNO-портом.

Стек освобождения блока с OXT ведёт через `g_value_unset → … → g_signal_emit`; тот же отчёт содержит стек выделения в WebKit. Это соответствует конкретной ошибке владения в [WebHostLinux::onScriptMessage](../src/webhost_linux.cxx): обработчик `script-message-received` вызывает `webkit_javascript_result_unref(result)`, хотя сигнал [передаёт аргумент без передачи владения](https://webkitgtk.org/reference/webkit2gtk/stable/signal.UserContentManager.script-message-received.html) (`transfer-ownership="none"` в установленном `WebKit2-4.1.gir`). Это ошибка до завершения Qt, отдельная от падения при очистке Qt XCB: без установленного расширения Memcheck тоже зафиксировал чтение 8 байт из невыделенного блока на пути `QThreadStorageData::finish → … → DeInitVCL` и `SIGSEGV`. Эта пара не проверяет исправленный OXT.

**Завершение.** В обоих случаях меню вернуло `true` ([без OXT](../build/r7-runs/writer-memcheck1/properties/quit.json), [с OXT](../build/r7-runs/writer-memcheck2/hello-world/quit.json)). Без OXT отчёт Memcheck показывает фатальный `SIGSEGV`, но 20-секундный тайм-аут [наблюдателя](../build/r7-runs/writer-memcheck1/properties.log) не дал получить обычный код процесса до очистки. С OXT [обе сессии открылись и закрылись, третий документ получил File → Quit, статус Writer 139](../build/r7-runs/writer-memcheck2/hello-world/memcheck.json); в точке `SIGSEGV` — `FT_Done_Face` под Qt XCB. Новых дампов профилей нет. Связь между ранней ошибкой WebKit и более поздним падением в Qt не установлена. Каталог остаётся заблокированным.

### ADR-004: проверка исправления владения результатом WebKit

`WebHostLinux::onScriptMessage` больше не снимает ссылку с аргумента сигнала. [Собранный OXT](../build/r7-runs/borrowed-result/dist/pluginhost-linux_x86_64.oxt): SHA-256 `e087739f70d15f83e1ebdf832d1fdcaa9c453ea7cbe4fc187474f1ba35b2c281`. Оба контроля — AlterOffice 2026.2.1.1, явно запрошенный и проверенный `qt5`, X11 `:2`, плагины ревизии `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`, отдельные свежие профили `borrowed-result/{writer,impress}/profile`.

- **Writer, память:** `/opt/alteroffice2026.2/binaries/python tests/memcheck_writer_quit.py hello-world build/r7-runs/borrowed-result/writer`. В [полном отчёте Writer, PID 2844303](../build/r7-runs/borrowed-result/writer/vg.2844303.log) стек `webkit_javascript_result_unref` больше не встречается (был в [PID 2841527](../build/r7-runs/writer-memcheck2/hello-world/vg.2841527.log)). [Сводка](../build/r7-runs/borrowed-result/writer/summary.json): `first_freed: null`. Ошибки адресации остались: первое чтение вне сообщений о стеке JVM — 4 байта по `0x8` в цепочке JNI/`libht-liblnglo`, как в контроле без OXT.
- **Writer, выход:** в двух последовательных документах Hello World загрузился, прошёл рукопожатие и проверку фокуса. В третьем документе [«Файл → Выйти из AlterOffice» вернуло `true`](../build/r7-runs/borrowed-result/writer/quit.json). [Статус до очистки — 139, новых дампов нет](../build/r7-runs/borrowed-result/writer/memcheck.json); Memcheck зафиксировал `SIGSEGV` в `FT_Done_Face` при очистке Qt XCB. Устранения ошибки владения оказалось недостаточно для чистого выхода.
- **Impress, Slider Diagram:** `/usr/bin/python3 tests/capture_slider_failure.py --file-ipc`. [Кадр](../build/r7-runs/borrowed-result/impress/frame-01.png) побайтно совпал с [проверенной страницей ошибки](../build/r7-runs/slider-handled-file/frame-01.png): видны `Plugin host could not load the plugin` и адрес отсутствующего `plugin-main.html`. [Рукопожатий 0](../build/r7-runs/borrowed-result/impress/capture.json); [тот же XID видим через 15 секунд, статус Impress 0, новых дампов нет](../build/r7-runs/borrowed-result/impress/open.json).

Контроль Impress пройден на новом хеше. Критерий штатного завершения Writer не пройден; сравнение каталогов не запускалось.

### ADR-004: первое ошибочное чтение Qt XCB при выходе Writer

Сравнение сохранённых отчётов **процесса Writer** после «Файл → Выход». В обоих случаях Qt при очистке данных потока берёт из таблицы указатель на объект шрифта, но поля этого объекта уже лежат в невыделенной памяти. Это видно **до передачи `face` в `FT_Done_Face`**.

| Наблюдение | [Без OXT, PID 2837286, строки 14349–14478](../build/r7-runs/writer-memcheck1/properties/vg.2837286.log#L14349) | [Исправленный OXT `e087739f…`, PID 2844303, строки 14580–14780](../build/r7-runs/borrowed-result/writer/vg.2844303.log#L14580) |
|---|---|---|
| Первое чтение Qt XCB (8 байт), PC `0x124F1B7C` | 6:16,303; адрес `0xfe93ac0`, смещение 1616 в невыделенном блоке арены размером 2272 байта | 6:26,540; адрес `0x56b89750`, смещение 2144 в невыделенном блоке размером 2160 байт |
| База объекта; следующие обращения | `0xfe93260`; чтение соседнего поля `0xfe93ab8`, запись в оба поля, чтение самой базы (невыделенный блок 368 байт) | `0x56b88ef0`; чтение `0x56b89748`, запись в оба поля, чтение самой базы (тот же невыделенный блок 2160 байт) |
| Где пути расходятся | Зафиксирована запись в базу после вызова FreeType; позднее недопустимый переход на `0x241`, `SIGSEGV`. Конкретная инструкция перехода в отчёте не указана. | Ошибочное чтение внутри `FT_Done_Face` по `0x1405ead0`, затем по `0x1405eb10`; `SIGSEGV` при чтении по `0x2800000088`. |

**Как идентифицирован объект.** На установленной `libQt5XcbQpa.so.5.15.13` (SHA-256 `99b473388b35f877f455f8c9f58ac2e9a3ac0945b619a809888e8fb783c92e5c`) проверить: `gdb -nx -batch /usr/lib/x86_64-linux-gnu/libQt5XcbQpa.so.5.15.13 -ex 'disassemble 0xd8b78,0xd8bd7'`. Цикл обходит `QHashData::nextNode`: загружает указатель в `%r12`, читает и обнуляет поля `+0x860` и `+0x858`, затем загружает `(%r12)` как аргумент `FT_Done_Face`. Смещения от базы объекта одинаковы в обоих отчётах; смещения, напечатанные Memcheck, отсчитываются от границы **блока арены**. В [исходнике Qt 5.15.13](https://github.com/qt/qtbase/blob/v5.15.13-lts-lgpl/src/platformsupport/fontdatabases/freetype/qfontengine_ft.cpp) этому соответствует `QtFreetypeData::~QtFreetypeData()` → `QFreetypeFace::cleanup()` (`hbFace.reset()` перед `FT_Done_Face(face)`).

**Предел адресной истории.** До указанного чтения ни один отчёт не содержит строки `Address` в интервале от базы объекта до конца первого поля (`[base, base+0x868)`). Для этих полей Memcheck пишет `unallocated block` и не приводит стек выделения/освобождения. Стек `_PyBytes_Resize` в исправленном запуске относится к другому адресу: уже внутри FreeType чтение оказалось на 2 байта за соседним 94-байтным блоком. Это не стек освобождения объекта шрифта. Чтобы установить владельца ошибки, следующий контроль должен связать **один и тот же** `QFreetypeFace*` с добавлением в кэш, удалением/освобождением и обходом кэша при выходе, фиксируя поток каждого события. Начать можно без OXT: первая ошибка Qt там та же.

### ADR-004: один адрес шрифта в двух потоках Writer без OXT

В контроле без расширения последний `release` выполнил поток `cppu_threadpool`. Он искал запись **в своём кэше**, не нашёл её и освободил объект. При выходе основной поток прочитал указатель из исходного узла, всё ещё находившегося **в кэше основного потока**.

AlterOffice 2026.2.1.1, Linux x86-64, `DISPLAY=:2`, явно запрошенный VCL `qt5`, свежий профиль `build/r7-runs/writer-font-cache2/profile`, без OXT (`plugin_deck: null`). Команда: `python3 tests/trace_qt_font_cache.py build/r7-runs/writer-font-cache2` с окружением контрольного запуска выше; для повтора нужен новый каталог. [Проба GDB](../tests/qt_font_cache.gdb.py) проверяет хеш библиотеки Qt и подключается перед первым открытием документа. Первая попытка [не подключилась](../build/r7-runs/writer-font-cache1/native.log), документов не открывала; во второй GDB запущен заменой родительского процесса, без изменения системных настроек.

Из [протокола событий](../build/r7-runs/writer-font-cache2/faces.jsonl), только `face == 0x5e51cc41ff10`, в порядке наблюдения:

| Событие | LWP | Кэш и узел |
|---|---:|---|
| Вставка первого объекта | 2848998 (основной) | Кэш `0x5e51c6b7b8b0`, узел `0x5e51cc3f8810` |
| Последний `release`, поиск для удаления, возврат из `delete` | 2849026 (`cppu_threadpool`) | Кэш `0x738f7c0086a0`; `node == sentinel == 0x738f7c012930`. Ветка `erase` пропущена. |
| Повторное использование того же адреса: новая вставка | 2848998 | Тот же основной кэш, **другой** узел `0x5e51cc3a83d0` |
| Второй последний `release`, поиск для удаления, возврат из `delete` | 2849026 | Снова поиск до `sentinel` в кэше рабочего потока; `erase` пропущен. |
| Обход при завершении | 2848998 | Основной кэш, **первый** узел `0x5e51cc3f8810`, значение `0x5e51cc41ff10`; это произошло после обоих освобождений. |

В [контроле](../build/r7-runs/writer-font-cache2/control.json) первые два документа закрылись, [третий был единственным фреймом](../build/r7-runs/writer-font-cache2/quit-frame.json), [«Файл → Выйти из AlterOffice» принят](../build/r7-runs/writer-font-cache2/quit.json). [GDB: SIGSEGV](../build/r7-runs/writer-font-cache2/native.log); статус Office `139`, новых дампов профиля нет. Это подтверждает механизм появления висячей записи **без OXT**. Конкретный вызов UNO, вызвавший последний `release` в рабочем потоке, не записывался; чтобы выбрать изменение в проекте, нужен стек рабочего потока в момент промаха удаления. Критерий чистого выхода остаётся открытым, каталог не запускался.

### ADR-004: какой вызов UNO освобождает шрифт в рабочем потоке

В контроле **без OXT** оба промаха пришлись на синхронный вызов клиента `doc.close(True)` (`XCloseable.close`) — по одному на каждый из первых двух документов, до «Файл → Выйти» в третьем. Команда: `python3 tests/trace_qt_font_cache.py build/r7-runs/writer-font-miss-stack`, окружение как выше. Свежий профиль, AlterOffice 2026.2.1.1, VCL `qt5`, PID `2850056`, `plugin_deck: null`.

При `node == sentinel` GDB записал **стек того же потока**, а клиент — границы вызова на общих монотонных часах. [Интервалы клиента](../build/r7-runs/writer-font-miss-stack/control.json) и [события со стеками](../build/r7-runs/writer-font-miss-stack/faces.jsonl):

| UID | `close_begin_ns` < запись стека при промахе < `close_end_ns` | `QFreetypeFace*` | LWP |
|---|---|---|---|
| 1 | `69187498101335 < 69188556335037 < 69188558755605` | `0x6175b9c9e110` | 2850101 (`cppu_threadpool`) |
| 2 | `69188919518297 < 69189946263878 < 69189949403849` | `0x6175bab579f0` | 2850101 (`cppu_threadpool`) |

В обоих стеках: `libbinaryurplo → libgcc3_uno → SwXTextDocument::close → SfxBaseModel::close → SwXTextDocument::dispose → SfxBaseModel::dispose → … → SwDoc::~SwDoc → … → OutputDevice::dispose → … → QRawFont::~QRawFont → Qt XCB`. После возврата из `delete` для второго адреса основной LWP `2850056` снова прочитал его при обходе кэша. [Меню приняло команду выхода](../build/r7-runs/writer-font-miss-stack/quit.json); Writer завершился со статусом `139`, новых дампов нет. Измерен **удалённый UNO-способ закрытия документов в тесте**. Для проверки обычного пользовательского пути следующий контроль — закрыть первые два документа через интерфейс Writer, сохранив ту же трассировку и выход через меню в третьем документе. Каталог остаётся закрыт до штатного завершения на проверяемом OXT.

### ADR-004: сравнение способов закрытия Writer без OXT

При закрытии первых двух документов через **«Файл → Закрыть»** освобождение шрифтов во время закрытий прошло на основном потоке. Промахов при удалении из кэша не было, Writer штатно завершился. Оба контроля — AlterOffice 2026.2.1.1 без OXT, VCL `qt5`, `DISPLAY=:2`, свежие профили, панель «Свойства», та же проба GDB и выход из меню третьего пустого документа. Интервалы закрытия взяты из `control.json`; промах — `erase-lookup` с `node == sentinel` за весь прогон.

| Закрытие UID 1 и 2 | `last-release` в интервалах закрытия (UID 1 / UID 2) | Промахи / поиски | Выход Writer / новые дампы |
|---|---|---|---|
| [Удалённый `doc.close(True)`](../build/r7-runs/writer-font-miss-stack/faces.jsonl) | 1 / 1, рабочий LWP 2850101 (`cppu_threadpool`) | 2 / 82 | [139 / 0](../build/r7-runs/writer-font-miss-stack/control.json) |
| [«Файл → Закрыть»](../build/r7-runs/writer-font-file-close2/faces.jsonl) | 1 / 6, основной LWP 2851439 | 0 / 128 | [0 / 0](../build/r7-runs/writer-font-file-close2/control.json) |

Воспроизведение: `TRACE_WRITER_UI_CLOSE=1 python3 tests/trace_qt_font_cache.py build/r7-runs/writer-font-file-close2` с окружением предыдущего контроля и новым каталогом для повтора. Обе команды «Закрыть» вернули `true`; проверено отсутствие документа Writer после каждой. При таком закрытии остаётся [стартовый экран](../build/r7-runs/writer-font-file-close2/before-third.json), поэтому в [первой попытке](../build/r7-runs/writer-font-file-close/cycle.log) проверка нулевого числа фреймов остановила тест до выхода из меню. Её статус очистки не засчитан. В полном прогоне через обычный IPC открыт [UID 3, один фрейм](../build/r7-runs/writer-font-file-close2/quit-frame.json); [«Файл → Выйти из AlterOffice» принят](../build/r7-runs/writer-font-file-close2/quit.json), [GDB подтвердил нормальный выход процесса](../build/r7-runs/writer-font-file-close2/native.log).

Это результат контроля без расширения. Следующий контроль — повторить закрытия через меню с Hello World на исправленном OXT `e087739f…`; до его чистого выхода сравнение каталогов не запускать.

### ADR-004: Hello World и штатный выход Writer на исправленном OXT

AlterOffice 2026.2.1.1, Linux x86-64, `DISPLAY=:2`, штатный [unopkg в свежем профиле](../build/r7-runs/writer-hello-file-close/install.log), OXT SHA-256 `e087739f70d15f83e1ebdf832d1fdcaa9c453ea7cbe4fc187474f1ba35b2c281`, Hello World из `390fe671d5ebbe0af0bc60e46a7b06773a4d4295`. Для PID `2852999` явно запрошен и фактически загружен VCL `qt5`. Плавающее окно появилось, фокус вернулся в Writer, при закрытии первого документа окно исчезло, во втором появилось снова. [Протокол открытия и закрытия UID 1 и 2](../build/r7-runs/writer-hello-file-close/open.json) и [журнал отдельных handshake/loaded](../build/r7-runs/writer-hello-file-close/host.log).

Оба документа закрыты командой «Файл → Закрыть»; тест проверил исчезновение каждого UID. После стартового экрана через обычный IPC открылся [UID 3, один фрейм](../build/r7-runs/writer-hello-file-close/quit-frame.json); в нём сохранилась активная панель, поэтому в журнале есть и третий handshake. [«Файл → Выйти из AlterOffice»](../build/r7-runs/writer-hello-file-close/quit.json) принят. [GDB: `process 2852999 exited normally`](../build/r7-runs/writer-hello-file-close/native.log), код `0`; в профиле нет `*.dmp`. Тот же OXT ранее прошёл [контроль страницы ошибки Impress](../build/r7-runs/borrowed-result/impress/capture.json). Сбой при удалённом `doc.close(True)` остаётся отдельным воспроизводимым результатом.

Команда после установки точного OXT в `NEW_RUN_DIR/profile`: `TRACE_WRITER_UI_CLOSE=1 TRACE_WRITER_QUIT_FRAME=1 TRACE_WRITER_UI_QUIT=1 python3 tests/trace_writer_shutdown.py hello-world NEW_RUN_DIR` (окружение AlterOffice/Qt5 как выше).

### ADR-004: каталог AlterOffice/Qt5 по идентификаторам пакетов

На том же OXT `e087739f…` проверены 85 уникальных ID из `docs/r7-catalog.tsv` в отдельных свежих профилях под Xvfb. В каждом обнаружен фактический VCL `qt5`. Сравнение [AlterOffice](../build/r7-runs/open-only.rb72uhtv/summary.jsonl) с [LibreOffice 7.5.3.2 / GTK3, OXT `fdd089ce…`](../build/r7-runs/open-only.nfamf3xt/summary.jsonl) по ключу `plugin`, не по названию или GUID: [машиночитаемые различия](../build/r7-runs/open-only.rb72uhtv/by-id.json).

| Наблюдение | LibreOffice/GTK3 | AlterOffice/Qt5 |
|---|---:|---:|
| `opened` | 82 | 80 |
| Рукопожатие подтверждено | 82 | 81 |
| `failure-page` / `incomplete` | 2 / 1 | 2 / 1 |

- У 83 ID поля состояния, редактора, создания окна, загрузки и рукопожатия совпали. В их числе `slider-diagram` и `slider-query` (нет `plugin-main.html` и `index.html` соответственно) и `youtube` (нет `loaded` и handshake за 45 с).
- **`speech`**: в обеих системах есть `loaded`, handshake и немедленный `protocol|close`. [На Qt5](../build/r7-runs/open-only.rb72uhtv/speech/host.log) к моменту проверки видимого окна уже не было; строка GTK3 имела статус `opened` без поля `windows`. Разница статусов не означает потерю рукопожатия.
- **`translator`**: [подтверждены только PID, профиль и Qt5](../build/r7-runs/open-only.rb72uhtv/translator/open.json); за 100 с проверка не завершилась и журнал хоста не появился. Статус `run-error`, причина тайм-аута не установлена. После записи результата оставшиеся процессы изолированного прогона остановлены; штатный выход для этого ID не засчитан.

84 строки подтвердили штатный выход и отсутствие новых дампов. Код пакетной команды — `1` (не все строки `opened`). Команда с [путями из setup.json](../build/r7-runs/open-only.rb72uhtv/setup.json) и `PH_OXT`, указывающим на тот же кандидат: `SAL_USE_VCLPLUGIN=qt5 QT_QPA_PLATFORM=xcb TRACE_WRITER_UI_CLOSE=1 R7_OPEN_SECONDS=45 python3 tests/test_r7_open.py`. Сверка: `python3 tests/compare_r7_open.py build/r7-runs/open-only.nfamf3xt/summary.jsonl build/r7-runs/open-only.rb72uhtv/summary.jsonl`. Измерено открытие, не работа кнопок и не совместимость всего API.
