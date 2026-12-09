# Plugin host prototype P-1: active Linux plan

**Branch `7.5.3.2`:** use LibreOffice 7.5.3.2 and its SDK as the target. Writer Highlighter and Calc Serbian Converter have passed on the target package. The next open target-specific gate is the Calc Date Picker shutdown after ODS reopen; preserve the first dump and distinguish it from historical 25.x failures. [Branch results](RESULTS.md#linux-target-7532).

## Current queue (2026-12-08)

1. **Done — qualify the changed selection fixture on one artifact.** All seven same-profile IPC
   cases passed on 25.8.7.3 and 25.2.3.2 with hooks-off OXT `9c078c3b…`, exact document contents,
   clean exit and no new dump. The [matrix](TEST_MATRIX_LINUX_MACOS.md#current-artifact-rows-to-carry-forward-or-measure)
   distinguishes the 25.2 X11 startup failure from the subsequent local XWayland pass.
2. **Done on private cursor candidate `622897dc…`.** Read the owning frame's `.uno:GoToCell`
   status for rectangular selections. Both releases distinguished B2 from C2 for identical bounds.
   Physical Serbian Calc and Writer, Date Picker ISO, the seven-document selection gate and the
   forced-worker/disposal gate all passed on this candidate. See the [artifact-specific matrix](TEST_MATRIX_LINUX_MACOS.md#current-artifact-rows-to-carry-forward-or-measure).
   The failed click on `9c078c3b…` and original 25.2 ISO timeout on `203a2c2f…` are historical receipts.
3. **Keep item 102 as a release hold with distinct observations.** The forced-worker/disposal gate
   passed for the host-owned attach path. For a remote-UNO open failure,
   retain its marker, stack and dump; for a Writer shutdown fault, retain the pre-close selection,
   clipboard owners and faulting thread. Collect on recurrence; another clean batch cannot identify
   the cause. Keep the undocked window; a KDE embedding probe is optional, not an action prerequisite.
4. **Done on `622897dc…` — Writer Text Highlighter Apply/Revert on a selected span.** Physical
   clicks passed on both releases. Only the selected copy changed highlight, document language
   round-tripped, and the previous typing edit and its Undo entry survived Revert.
   [Both receipts](RESULTS.md#writer-text-highlighter-physical-apply-and-revert-on-a-selected-span).

The numbered history below records earlier decisions; the queue above sets the order of work.

1. **Done:** verified the permission and selected-PNG contracts with stages 12 and 14 on prebuilt 25.2 and 25.8 using one test OXT and isolated profiles. [RESULTS](RESULTS.md) records the artifact, retries and reproduction commands.
2. **Implemented: Hello World insertion.** Keep one detached plain-text paragraph and insert through the existing Writer selection in one native write. Appending to an indexed paragraph misses the selection; a rich-content emulator adds unsupported behavior. Selected-word replacement and one Undo passed on both releases. See [RESULTS](RESULTS.md) for empty-document, physical menu and permission outcomes by artifact, including incomplete runs.
3. **Done: Writer search/replace.** The unmodified form passed on prebuilt 25.2 and 25.8: `Ada Lovelace 12 St James Square`, three successful commands and one close request. A second form run on each release replaced repeated uppercase placeholders and left lowercase ones intact. The runtime test checks duplicate, rejected and explicit-callback replies. Scope: literal, case-sensitive Writer replacements, not the general SDK. [Evidence](RESULTS.md).
4. **Done — measured before optimizing:** same OXT on both prebuilt releases, 20/20 physical Writer menu trials each, plus a separate document-effect check. The cold handshake took ~1.72 s, warm deck selection <16 ms across the observed trials. A second ready panel added ~96–97 MiB PSS. See [RESULTS](RESULTS.md) for endpoints, retries and per-release costs; none measure paint.
5. **Decision after measurement:** retain the menu cache, single WebKitGTK backend and document-load safety guard. Pooling renderers would change session isolation; removing the guard would reopen a known restore crash path. Neither is justified by these samples. [ADR-001](adr/ADR-001-plugin-market-go-no-go.md) remains proposed, prototype only.

6. **Done — Calc launch and first click:** use the packaged extension and the bundled local fixture, reuse the installer's minimum-version check, and tolerate a missing XWayland cookie. Physically opening the sidebar plugin produced a separate visible window and a matching hello handshake on both releases. Dismiss the first-run Welcome dialog first. [Quick start](../README.md#status) · [evidence](RESULTS.md).
7. **Done — unmodified upstream Calc cell-value edit.** Date Picker 1.1.0 passed through its visible Insert date control on both prebuilt releases (item 12). Add comment is a separate note operation, verified in item 20.
8. **Done — initial typed Undo check.** One Undo after a 10,000-cell fill restored a formula, literal text and a number on both releases. Item 26 supersedes the earlier decision to keep the bulk implementation: a physical Ctrl+Z exposed a crash that this test did not.
9. **Done — identify a reproducible control.** The pinned offline Date Picker is preferable to a credential-dependent Salesforce import. On the [earlier OXT](RESULTS.md#calc-date-pickers-insert-date-control-2026-12-02), the click logged success without changing B3; keep that regression as the negative control.
10. **Done — honor recalculation opt-out.** Corrected one wire field, retained default recalculation, and repacked without compiling. A dirty formula stayed stale on opt-out and refreshed on opt-in on both releases; the old OXT refreshed it on both calls. [Evidence](RESULTS.md#calc-explicit-recalculation-opt-out-2026-12-02).
11. **Done — selection and Undo prerequisites.** Implemented bounded, session-owned `GetSelection()` without scanning cells. Stage 5 now reads a non-A1 rectangle. Both releases passed the plugin isolation/size/multi-area checks and the separate direct UNO clear/format/date Undo and Redo checks. That selection-only OXT was not sufficient for Date Picker. [Evidence, artifact and limits](RESULTS.md#calc-selected-range-and-formatted-undo-2026-12-02).
12. **Done — insert dates through Calc's native edit and Undo operations.** Both checkbox modes, oversized selection refusal, and caught-error rollback were exercised on both releases. Keep the 256-cell iteration cap separate from the bulk path. No custom formatting snapshots or locale-dependent UI dispatch. [Artifact, controls, scope and commands](RESULTS.md#calc-date-picker-physical-insertion-and-rollback).
13. **Done — repeat on the hooks-off package.** Four physical Date Picker cases passed with the same hooks-off OXT on 25.2 and 25.8. The 25.8 pass was a retry, not a clean stability record. Preserve the separate hook-enabled OXT for stage 5. [Evidence](RESULTS.md#calc-date-picker-physical-insertion-and-rollback).
14. **Done for host scope — functional gate changed; residual classified upstream (see :56-58).** On 25.8 a remote new-sheet call dispatched WebKit work off its main thread while Calc waited for clipboard formats. Matched probes observed off-main waits in 3/3 remote reopens and 0/3 office-IPC reopens. The ordinary Date Picker gate now uses office IPC and passed all four cases on both releases; keep `--cycle` for direct-UNO diagnosis. [Stack, controls and commands](RESULTS.md#calc-close-and-reopen-after-date-picker).
15. **Done — desktop close and new Calc.** Physical Insert date → Ctrl+Z → Ctrl+W → Don’t Save → Start Center → Calc Spreadsheet → second Insert date and Ctrl+Z passed in 2/2 fresh 25.8 offices and 1/1 on 25.2. The same desktop reported no Calc model between sheets; cell readback verified both insertions and restorations. [Test, controls and limits](RESULTS.md#calc-date-picker-through-the-desktop-start-center).
16. **Keep the three routes separate.** Use IPC for the ordinary four-case regression and `--desktop-cycle` for the Start Center gesture. Keep item 14’s remote-UNO abort open; if a desktop run aborts, preserve its dump and compare the thread and stack with item 14 before changing the host. No restart workaround or browser-lifecycle redesign on passing desktop evidence.

17. **Done — fix Linux profile selection and reuse.** Use one standard-library file URI conversion for install, Calc launch and removal. Explicit reuse needs neither the source OXT nor an install call. This fixes two reproduced failures without changing the extension or adding an install cache. Verified the active profile and Hello handshake on 25.2 and 25.8. [Controls and reproduction](RESULTS.md#linux-calc-install-and-reuse-a-prebuilt-extension).
18. **Done — preserve the first desktop-cycle failure.** A dirty scratch sheet blocked private-office shutdown on a save prompt. On failure before Ctrl+W, clear only that fixture’s modified flag and re-raise. Verified the original assertion and normal office exit on both prebuilts; the normal desktop gesture still passed on 25.8. [Control and reproduction](RESULTS.md#calc-date-picker-failure-before-ctrlw).
19. **Done — native Calc active-cell comment and Undo.** The same C4:D4 selection produced a note on D4 or C4 according to its active end, not its bounds. One Undo restored the original notes and cell contents on both Linux prebuilts. This was a native test, not a plugin pass. [Test and controls](RESULTS.md#calc-native-active-cell-comments).
20. **Done — the unmodified Add comment button works on one selected Calc cell.** Both Linux prebuilts passed physical insertion, refusal to overwrite, Ctrl+Z, rollback after an exception, stale-handle refusal and ambiguous-selection refusal. The host captures the address when the plugin reads `ActiveCell`; it neither guesses the active end of a range nor dispatches to a later cursor. [Scope, artifact and reproduction](RESULTS.md#calc-upstream-add-comment-button).

21. **Done — make Date Picker results trustworthy through shutdown.** Startup and IPC now agree on the profile even when its name contains URI delimiters. All four cases passed on both Linux prebuilts with no new dump and office exit 0. Keep IPC for ordinary checks; the experimental dispatcher avoided off-main waits in its three measured reopens but dumped after the last case. No host change or rebuild. [Evidence and reproduction](RESULTS.md#calc-remote-reopen-versus-clean-office-exit).

22. **Done — reopen an ODS saved after an upstream Add comment click.** On both prebuilts the saved copy retained D4’s new note, C4’s existing note and the cell contents, even after Ctrl+Z restored the original. The physical and rollback comment gates now require the same clean office exit as Date Picker. No host change or rebuild. [Evidence and reproduction](RESULTS.md#calc-add-comment-save-and-reopen).

23. **Done — check the real Date Picker boundary and stop ragged writes erasing omitted cells.** The unmodified plugin inserted dates into exactly 256 selected cells; 257 were refused without edits. Separately, a synthetic ragged `SetValue` edits only supplied cells, with one physical Undo/Redo on both prebuilts. Item 26 changed the rectangular implementation, not these limits. [Measured alternatives, limits and reproduction](RESULTS.md#calc-bounded-ragged-writes-and-date-picker-selection-limits).

24. **Done — insert an ISO-formatted date from the upstream picker.** Physical format selection and Insert date produced the expected serial and exact display; one Undo restored the sheet on both prebuilts. The direct-UNO cycle test now preserves an injected failure on a dirty sheet instead of timing out during teardown. No host change or rebuild. [Runs and reproduction](RESULTS.md#calc-date-picker-iso-format-and-failure-cleanup).

25. **Done — save and reopen the date, not just the note.** On both prebuilts the ODS copy retained three numeric ISO dates and an untouched neighbor after Undo restored the original. Date Picker and Add comment now share the same save-copy checks. [Evidence and reproduction](RESULTS.md#calc-iso-date-persistence-and-the-next-plugin).

26. **Done for plain text — Chinese Formatter, Force Full-width.** A physical button click in the detached plugin window converted two selected cells on both releases. Native Undo/Redo preserved their text type, notes and formatting and left an adjacent formula untouched. No native ribbon or per-plugin extension. [Artifacts, failed alternatives and limits](RESULTS.md#calc-chinese-formatter-toolbar-and-undo).

27. **Done — compare a selected formula with upstream ONLYOFFICE.** Force Full-width matched Calc 25.8.7.3 in ONLYOFFICE Desktop Editors 10.0.0-169: changing punctuation replaced the selected formula with numeric 42; already-converted text left it a formula. Keep shared `SetValue` and the plain-text warning. [Saved-workbook checks and reproduction](RESULTS.md#upstream-onlyoffice-reference-selected-formula).

28. **Done — Force Half-width on plain text.** The same physical-button test now exercises either direction. On both Linux prebuilts, Half-width converted B3:C3, preserved formatting, notes and the adjacent formula, and produced one reversible edit. The Full-width control also passed on each release. [Run IDs and reproduction](RESULTS.md#calc-chinese-formatter-toolbar-and-undo).

29. **Diagnosed — Settings originally failed on both Linux prebuilts.** The handler threw at `new window.Asc.PluginWindow()` before reaching `.show()`. Visible feedback for synchronous toolbar failures exposed the problem without changing the plugin, sheet or Undo history. [Historical controls](RESULTS.md#calc-chinese-formatter-settings).

30. **Done — open and close one plugin-local Settings form.** A GTK dialog creates a WebKit view only on demand. An iframe would inherit the parent bridge; a second host session would give the form document access it does not need. Both prebuilts passed a physical Settings click, Escape, Return to reopen from the toolbar, and Save without edits. The sheet and Undo/Redo history stayed unchanged. [Evidence, package and limits](RESULTS.md#calc-chinese-formatter-settings).

31. **Done — Comma off changes the actual Full-width edit.** Both Linux prebuilts kept Comma unchecked when Settings reopened. The comma in `你好,世界!` stayed ASCII, `!` became `！`, and one physical Undo/Redo round trip preserved the cells, notes and formatting. No host or plugin change. [Runs and reproduction](RESULTS.md#calc-chinese-formatter-settings).

32. **Done — Comma off survives a Calc restart for the same saved ODS.** On both prebuilts a new office process reopened the same file and found Comma unchecked; Force Full-width left the ASCII comma intact. No rebuild or extra preference store. [Sequential passes and failed concurrent controls](RESULTS.md#calc-chinese-formatter-settings).

33. **Done — remote shutdown with Settings open no longer aborts.** The retained dumps put SIGABRT in WebKitGTK on the UNO disposal thread; `HostService::release` was hiding/parking the WebKit view inline from that remote thread while the GTK loop held the SolarMutex. `release` now carries a per-attachment id and posts the hide to the existing LibreOffice async main-thread executor (stale ids ignored, so a late release cannot hide a reattached session); the child `load-changed` started/finished events are opt-in log lines only. A new physical `--shutdown-with-settings` gate (form left open, remote `Desktop.terminate`, no retries) passes on both prebuilts with clean exit and no dump, alongside `--restart-comma-off` and `--settings`; the concurrent restart control now also passes. Promoted `dist/pluginhost-linux_x86_64.oxt` `73e56d7c…` (supersedes `ee0f2671…`); only `pluginhost.so` changed, upstream plugin and offices untouched. The earlier partial-form symptom was **not** reproduced and is not claimed fixed. [Cause, gates and limits](RESULTS.md#calc-chinese-formatter-settings-shutdown-fix-2026-12-03). *(Corrected 2026-12-04: the earlier "Cross-document preferences, Smart Convert and item 14 … remain open" tail was itself stale — preferences closed by item 36, Smart Convert by item 39, and item 14 is now a `--cycle` diagnostic, not an open host task.)*

**Item 14 follow-up — host presence ruled out as a requirement for the clipboard wait, not for the crash.** Plain Calc on 25.8 performed two off-main waits per direct-UNO reopen both without Plugin Host and with it installed but unopened (3/3 reopens each). A physical Date Picker failure-injection test now reports office status and new dump names without masking the original exception. [Matched controls and reproduction](RESULTS.md#calc-does-the-off-main-clipboard-wait-require-plugin-host).

**Remaining stability work (item 14):** retain `--cycle action` for direct-UNO diagnosis and office IPC for ordinary checks. On the next failure, preserve the first failing transition, office status and dump; compare its thread and stack with the original WebKit/URP abort and, separately, the accessibility-bridge shutdown abort. Do not retry away the failure or change the host lifecycle on clipboard counts alone.

34. **Deferred attach bounce implemented; its thread-affinity assumption was disproved by item 102.** Both deferred attach entry points (`DeferListener` document events and the 1.5 s `g_timeout_add` fallback) now bounce through `PluginPanel::finishAttachOnMainThread()`, which posts to LibreOffice's existing main-thread executor when the GLib source is dispatched off-main, and `finishAttach()` refuses to attach after `disposing()`. At the time the deployed OXT was `73e56d7c…`: the candidate `d549bfce…` was **not promoted**. Matched runs: baseline 25.8 aborted on cycle 1/3; the candidate passed 3/3 (25.8), 6/6 (25.8) and 3/3, 6/6, 6/6 (25.2) with the `defer-offmain` bounce in the log — but one 25.2 run still aborted on cycle 2/6 with a fresh WebKit/JSC dump and another hit a teardown timeout. The remaining abort is inside LibreOffice's nested `gtk_clipboard_wait_for_targets` loop dispatching WebKit's own default-context sources, which the host cannot move off that context with WebKitGTK 4.1. [Options, ownership map and full run table](REVIEW_2026-12-03.md)

   **Correction (item 102):** In `selected.ptwZ`, the UNO worker dispatched the posted `Task::notify` itself and reached `finishAttach → createView`. The upstream classification below applies to direct WebKit-source stacks, not to this host-owned path.

   **Residual classified as upstream (2026-12-03), not a host task.** The abort is `WTF::RunLoop::mainSingleton().isCurrent()` firing in JSC when the URP worker's nested clipboard loop dispatches WebKit's own default-`GMainContext` sources; the host creates no `GMainContext`, runs no nested loop, and never calls a clipboard wait. WebKitGTK 4.1 exposes no API to bind WebKit to a non-default context, so removing this trace requires an out-of-process web view — an architecture change out of current scope. The two remaining host-owned GTK sources a foreign iteration can also dispatch (`showFloatingIdle` → `gtk_widget_show_all`, `src/webhost_linux.cxx:219`; `finishModal` → `gtk_widget_destroy`, `src/webhost_linux.cxx:631`) were examined and are **not** worth a bounce: `onMainThread()` is false until the first posted task runs (`src/mainthread.cxx:131-135`), so a naive `if (!onMainThread()) post(...)` would wrongly defer them at startup, and `finishModal` is called synchronously in `navigate()` before `m_load.start()`/`webkit_web_view_load_uri`, so deferring its dialog destruction would reorder the modal lifecycle. Keep office IPC as the ordinary acceptance opener and `--cycle` as the diagnostic that may intermittently abort on the upstream path; do not reopen this as host work without new evidence that the foreign loop is dispatching a host-owned source.

35. **Done — two documents using the same plugin no longer share a QuickJS realm.** `CommandEngine` keyed the
   realm by `pluginId`, so doc2's command read doc1's `globalThis`; `dispose()` had no callers, so realms also
   outlived their sessions. The map is now keyed by the full session key and the session-closed path disposes it.
   The new fixture `tests/plugins/engine-isolation` writes the previously observed realm token into A1 and its own
   page token into B1; `tests/test_engine_isolation.py` requires `A1=absent` in both documents with distinct B1
   tokens. Live PASS on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.MJhr`) and 25.8.7.3
   (`/tmp/ph-engine/runs/25.8.7.3.MKCc`); the previous `dist` OXT `29cc0023…` fails the same gate as a negative
   control (`doc2 = doc1`'s token, `/tmp/ph-engine/runs/25.2.3.2.VCzB`). Candidate `119519ac…` is **not
   promoted**; `dist` remains `73e56d7c…`. Realm memory cost is closed by item 37 (≈6 MiB per realm, not a
   scaling problem); per-document *preference* (localStorage) isolation is closed by item 36.
   [Runs and limits](RESULTS.md#quickjs-realm-isolation-per-document-2026-12-03)

36. **Done — per-document preference (localStorage) isolation, proven non-vacuously.** Each session builds its
   own `WebKitWebsiteDataManager` rooted at `pluginDataDir(pluginId, docKey)`, so the origin-scoped
   localStorage store is per document by construction. New fixture `tests/plugins/pref-isolation` writes the
   previously stored preference to A1, its page token to B1, and the store read back to C1.
   `tests/test_pref_isolation.py` requires `A1=absent` **and** `C1=B1` per document: the C1 positive control
   rules out the vacuous pass where localStorage is simply broken and every document sees `absent`. Live PASS
   on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.a8vj`) and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.0lB4`), with
   two separate `…plugin.invalid_0.localstorage` databases on disk. No host change or rebuild; candidate
   `119519ac…` is **not promoted** and `dist` remains `73e56d7c…`. Realm memory cost is closed by item 37.
   Cross-profile isolation is by construction (`src/paths.cxx:64-89`, XDG/`PLUGINHOST_DATA_DIR`); IndexedDB/Cache
   stores share the same per-session data root (`src/webhost_linux.cxx`), unmeasured but not known broken.
   [Runs and limits](RESULTS.md#per-document-preference-localstorage-isolation-2026-12-03)

37. **Done — measured the realm memory cost, and it is not a scaling problem.** `tests/measure_realm_cost.py`
   opens five Calc documents in one office and samples the office process-tree PSS after each, with `hello`
   (no `callCommand` outside test mode, so no realm) as the A/B control. One realm adds ≈6 MiB; the ~113 MiB
   per document is the WebKit session from before the realm change. Realms are also lazy (`engineFor` is
   reached only from `run`), so a document that never runs a command pays nothing. Runs
   `/tmp/ph-engine/runs/25.2.3.2.tb5z` (fixture) and `/tmp/ph-engine/runs/25.2.3.2.UeUS` (control). No host
   change or pooling work is justified. [Method and numbers](RESULTS.md#quickjs-realm-memory-cost-per-open-document-2026-12-03)

38. **Done — forced bad-resource failure classification, and the defects it exposed.** `tests/plugins/bad-resource`
   declares its only variation as `missing.html`, so the host navigates a main-frame `pluginhost://` path that
   `onUriSchemeRequest` finishes with `G_IO_ERROR_NOT_FOUND`. `tests/test_stage10b.py` asserts
   `webhost|load-failed` → `webhost|recovery-exhausted` → `webhost|failure-page` → `webhost|resource-failed`,
   with **no** `webhost|renderer_failed`, and UNO responsive. Live PASS 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.NlTq`)
   and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.Nn8z`). This closed the "forced bad-resource half is open" row and
   found three real defects (all fixed): a missing resource was logged `renderer_failed` (now `FailureKind`
   Resource vs Renderer); a failed attempt's `LOAD_FINISHED` was logged `webhost|loaded` (now `LoadState` requires
   an attempt to start before it can finish); and the recovery load's own `LOAD_FINISHED` was mistaken for success
   (now the recorded `GError` is consumed at `LOAD_FINISHED`). Renderer path (stage 7) and healthy path (stage 10)
   re-measured PASS with correct classification. `dist` stays `73e56d7c…`. [Detail](RESULTS.md#forced-bad-resource-failure-classification-2026-12-03)

39. **Done — Smart Convert end to end, and the two seam defects it exposed.** The unmodified Chinese Formatter
   Smart Convert flow now converts B3:C3 (`你好,世界!` / `中文?` → `你好，世界！` / `中文？`) with one physical
   Undo/Redo and D3's formula preserved, on **both** prebuilts. Finding the pass took three host fixes in the
   plugin-window seam: (a) the report page never ran `init` — the child view now gets a synthetic
   `{type:'init'}` on `WEBKIT_LOAD_FINISHED`; (b) `handleReady` omitted `editorType`, which the plugin's
   dialog branches on; (c) **the important one** — `onModalMessage` capped `action` at 5 bytes, so the 7-byte
   `"command"` was silently rejected and every parent→child command (`onReportPageData`) was dropped, while
   `"show"`/`"close"` still worked. The cap is now 16 bytes, and a command with no `data` field is forwarded
   as JSON `null` instead of being dropped (upstream `winReport.command("onReportWindowClosed")` posts exactly
   that shape). Runs `/tmp/ph-engine/runs/25.2.3.2.5k1C` and `/tmp/ph-engine/runs/25.8.7.3.DNfX`; Settings
   regression re-run on both (`25.2.3.2.mo5K`, `25.8.7.3.kEcq`). Candidate `dcdd9e8b…` is **not promoted**;
   `dist` remains `73e56d7c…`. [Detail](RESULTS.md#calc-smart-convert-plugin-window-command-forwarding-2026-12-03)
   *(Corrected 2026-12-04: no longer open.)* Cross-document preferences were closed by item 36, and the
   item 14 direct-UNO diagnostic exists (`--cycle` in `tests/test_upstream_datepicker.py`).

40. **Done — `GetSelectedContent` on both editors, the second step of Smart Convert.** `executeMethod`
   `("GetSelectedContent", [{type:"text"}])` was unimplemented, so the Chinese Formatter's fallback chain and the
   AI plugin's `GetSelectedContent("text")` broke. It now reads Writer via the view cursor (Writer exposes no
   `text/plain` transferable) and Calc via the controller transferable (Calc has no text cursor). `isReadOnlyMethod`
   includes it for `document.read`. New gate `tests/test_selected_content.py` +
   `tests/plugins/selected-content` runs both editors in one hooks-off release artifact, asserting
   `content=calc-sel-1\tcalc-sel-2\n` on Calc and `content=Hello selected content 123 got=true` on Writer:
   PASS on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.4V4h`) and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.34gK`).
   Smart Convert and Settings regressions PASS on both. Candidate `e8051082…` is **not promoted**; `dist`
   remains `73e56d7c…`. *(Corrected 2026-12-04: slice 14 raised the counts again.)* `docs/API_COVERAGE.csv` holds 2116 data rows — 2084
   `TODO`, 20 `DONE`, 12 `MAPPED-LIMITED` — and `tests/check_coverage.py` (wired at `scripts/run_stage_tests.sh:137`) reads and validates every row; `scripts/check_coverage.py` never existed. The
   earlier "2114 all-`TODO`, no gate reads" drift is closed. *(Regenerated 2026-12-04.)* `docs/API_USAGE.csv` now holds **541**
   members over **56** distinct plugins; **140** of them are absent from `docs/API_INVENTORY.csv` and **173** are
   `in_api_examples=no`. **The "Next ranked API candidates" line that followed here is retracted (2026-12-04):** `Event`/`Callbacks`/`Deferred` are vendored-jQuery/select2 regex artifacts — 0 after the vendor skip (`RESULTS.md:931-937`, `FULL_API_STATUS.md` deviation #5) — never a valid queue. The corrected, measured Writer-first ranking is in item 49. [Detail](RESULTS.md#shim-growth-slice-4-getselectedcontent-on-writer-and-calc-2026-12-03)

41. **Done — the text-plugin decision chain: `GetVersion`, `GetSelectionType`, Writer `ReplaceTextSmart`, and a real Typograf click.** The unmodified Typograf plugin and six translators branch on `GetVersion` -> `GetSelectionType` -> `Api.ReplaceTextSmart`/`PasteText`. Both methods were missing, and `Api.ReplaceTextSmart` was Calc-only, so the writers of that chain could not work in Writer. `GetVersion` now returns the host API level `1.0.0` (deliberately not a LibreOffice version, so incompletely-covered plugins take their conservative path), `GetSelectionType` returns `"text"` for a non-empty Writer selection and any Calc cell selection (`"none"` otherwise), and `Api.ReplaceTextSmart` gains a Writer branch: one native `writer.insertText` over the live selection (one Undo), joined by the caller's `newLine`. Both methods are in `isReadOnlyMethod`. New fixture/gate `tests/plugins/version-probe` + `tests/test_version_probe.py` and a real-plugin gate `tests/test_upstream_typograf.py`:
   - `version_probe` PASS on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.MPG6`) and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.m2x7`), one Undo per editor.
   - unmodified Typograf `'Hello "world"'` -> `'Hello ‘world’'` in Writer PASS on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.WjET`) and 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.KlXc`). Baseline `73e56d7c…` click did nothing (`25.2.3.2.DDTz`, `25.2.3.2.QXvW`), so the methods, not test ordering, fixed it.
   - Regressions on the candidate: Smart Convert PASS (`25.2.3.2.Zs0V`, `25.8.7.3.t6dR`), `ReplaceTextSmart` gate PASS (`25.2.3.2.HNjL`, `25.8.7.3.i9ql`), Settings form PASS (`25.2.3.2.HTwd`, `25.8.7.3.8oya`), `selected_content` PASS (`25.2.3.2.4sNU`), `node tests/test_api_shim.js` / `node tests/test_runtime.js` PASS, `scripts/run_stage_tests.sh` PASS, `git diff --check` clean.
   Candidate `260d2b4d…` is **not promoted**; `dist` remains `73e56d7c…`. [Detail](RESULTS.md#shim-growth-slice-5-getversion-getselectiontype-and-writer-replacetextsmart-2026-12-03)

42. **Done — Calc `PasteText`: the spreadsheet insert path behind Quick Translator and Thesaurus.** The unmodified
   Quick Translator plugin (config `EditorsSupport` includes `"cell"`) calls `executeMethod("PasteText", [text])`
   directly from its physical Insert button with no version/selection gate (`quicktranslator/plugin.js:693,712`);
   Thesaurus does the same on a synonym click (`thesaurus/scripts/synonim.js:60`). The host implemented PasteText
   only for Writer through a view cursor, so a Calc session threw "active document is not a text document" and the
   insert silently did nothing. The paste is now a native Calc branch in `api_bridge.cxx` (`callCalcPasteText`),
   routed from `document_bridge.cxx`, that reuses the bounded per-cell writer's guards and opens its own Undo
   context (one Undo action, rollback on error, no entry for empty input). The payload is split rows on newline
   (CRLF/CR normalised) and columns on tab, with a trailing newline as a terminator; the block's top-left is the
   selection's top-left and its size comes from the payload, so a multi-line paste can extend past the selection
   (matching the ONLYOFFICE spreadsheet clipboard). Text is written with `XTextRange::setString`, so a leading `=`
   stays literal text. New fixture/gate `tests/plugins/paste-text` + `tests/test_paste_text.py`:
   - `paste_text` PASS on 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.rFyJ`) and 25.8.7.3
     (`/tmp/ph-engine/runs/25.8.7.3.j53N`): the seeded B2/C2 are replaced by the 2x3 block, B2's type is TEXT
     (not FORMULA), exactly two Undo actions (paste + the fixture's report callCommand, proving one-step paste),
     and undoing restores the seeds.
   - Negative control: promoted `73e56d7c…` FAILs the same gate (`result=false`, nothing written,
     `/tmp/ph-engine/runs/25.2.3.2.TaUS`), so the gate measures the fix.
   - Regressions on the candidate: `version_probe` PASS (`25.2.3.2.zfn3`, `25.8.7.3.Ox8A`), `selected_content`
     PASS (`25.2.3.2.x1BL`, `25.8.7.3.0tl9`), Smart Convert PASS (`25.2.3.2.15YI`, `25.8.7.3.ADvJ`), Settings
     PASS (`25.2.3.2.ysxn`, `25.8.7.3.tpa3`), real Typograf click PASS (`25.2.3.2.zZUV`, `25.8.7.3.m6kh`),
     static gates PASS.
   Candidate `76f4b1e9…` is **not promoted**; `dist` remains `73e56d7c…`. *(Corrected 2026-12-04: no longer
   open.)* Cross-document preferences were closed by item 36; the item 14 direct-UNO diagnostic exists
   (`--cycle`). [Detail](RESULTS.md#shim-growth-slice-6-calc-pastetext-the-spreadsheet-insert-path-2026-12-03)

43. **Done — slice 7 defect fixes and coverage cleanup (review-driven, no new plugin method).** The inherited
   "compiles clean" claim was false: the earlier duplicate-parse removal had deleted the only top-level
   `parseJson(argsJson, args)` in `callDocumentMethod`, so `scripts/build.sh` failed with `'args' was not
   declared` in three branches. The fix parses once at the top of the function; a first cut that also
   rejected any non-array argument there was **caught as a regression** — upstream calls
   `executeMethod("PasteHtml"/"ResizeWindow", object)` and `Undo(null)`, which must reach
   `method not supported`, not an argument error — so only `GetSelectedContent` requires an array. The
   slice also fixed the honesty seams (`executeMethod` echoes lossless
   `encodeJson`; `endUndoContext` returns false and logs on a failed rollback; `beginUndoContext` now
   logs `undo-begin-failed` instead of swallowing; `GetSelectedContent` refuses a non-`"text"` format
   explicitly) and added `tests/json_roundtrip_check.cxx` to the consolidated gate. Coverage rows
   `M0010/M2071/M2097` moved from the wrong `MLR-5` citation to the new ADR-003 round-3 rules
   `MLR-16/17/18`; `scripts/inventory.py` now skips `vendor/`/`bower_components/`, removing **282
   phantom member names** from the measured 66-plugin unminified corpus (recorded as
   `docs/FULL_API_STATUS.md` deviation #5; the committed `API_USAGE.csv` was built from a 34-plugin
   corpus that is not locally reproducible and was not blindly regenerated). The historical card
   factory is marked as such, and `tests/harness.py` gained `sheet()`/`wait_cell()` while seven
   duplicated helpers were deleted from the touched tests (the harness dedup the 2026-12-01 review deferred). Live regressions on
   candidate `de7208b4…` passed `selected_content`, `version_probe`, and `paste_text` on both prebuilts
   (`25.2.3.2.UgCY/QzrK/diHs`, `25.8.7.3.13o9/dXky/nVY0`; the first 25.8 attempts `…ek13` exit 134 and
   `…u1Sr` exit 124 are the known WebKitGTK shutdown/teardown intermittents, with
   `command|ok|version-probe` present in `u1Sr`'s host log). An interim candidate `33d8bc5b…` re-passed
   `paste_text`/`version_probe` (`25.2.3.2.lA4b/HC8B`, `25.8.7.3.Tdfw`); the corrected final candidate
   `1bfefcc5…` then re-passed `selected_content`, `paste_text` and `version_probe` on both releases
   (`25.2.3.2.y4pC/s9HM/JSqo`, `25.8.7.3.rSMH/6Yyi/ISnC`). The upstream
   Writer form gate was **not** re-run: its pinned sample directory is absent from the local corpus
   (`25.2.3.2.rh5m` failed fast with no plugin package). Candidate is **not promoted**; `dist` remains
   `73e56d7c…`. [Detail and run table](RESULTS.md#defect-fixes-and-coverage-cleanup-slice-7-2026-12-03)

44. **Done — slice 8: Calc `GetSelectedText` and `executeMethod("CloseWindow")`, plus a review-driven correction.** Two plugin-visible gaps. (a) `executeMethod("CloseWindow")` (ai, insertQR, videoembedder, zhipu, doc2md) threw `method not supported`; `extension/content/runtime.js` now maps it to the existing `executeCommand("close")` and reports a truthy callback (`tests/test_close_window.py`, PASS `25.2.3.2.kCTQ`, `25.8.7.3.pEHQ`). (b) Calc `GetSelectedText` (typograf/deepl/apertium/bergamot/thesaurus/grammalecte/languagetool/...) threw "active document is not a text document"; it now reads the controller transferable and returns displayed text. A read-only challenge found two real defects the first cut shipped, re-verified live and fixed: a single-cell selection containing a tab/newline was re-split and corrupted (`25.8.7.3.6mir`, `25.8.7.3.2HLL`), and an empty selection threw instead of returning `""` (`25.8.7.3.S6ak`). Now re-join only a multi-cell rectangle; a single cell is verbatim; an empty/non-text selection returns `""`. Contract recorded as ADR-003 MLR-19 (`M1030` MAPPED-LIMITED, `M2070` DONE). `tests/test_get_selected_text.py` now covers multi-cell display text (`42.00`/`37.5%`/`3`) with three separator requests, single-cell tab and newline verbatim, empty `""`, and the Writer path: PASS `25.2.3.2.YcQE` and `25.8.7.3.2YUw`. Regressions `selected_content` PASS (`25.2.3.2.mbNR`, `25.8.7.3.iUg5`), static gates/`node` tests/`git diff --check` PASS. Candidate `db17eb35…` is **not promoted**; `dist` remains `73e56d7c…`. The first 25.2 attempt (`RfNW`) hung with no output before the kill (exit 124); clean rerun `YcQE` passed — the known teardown intermittent. [Detail](RESULTS.md#shim-growth-slice-8-calc-getselectedtext-and-executemethod-closewindow-2026-12-03)

45. **Done — slice 9: `executeMethod("Undo"/"Redo"/"CanUndo"/"CanRedo")`, plus a review challenge that fixed the gate.** Upstream Text Cleaner (`textcleaner/scripts/textcleaner.js:498`, `:517`) and Text Highlighter (`texthighlighter/scripts/code.js:228`) revert a batch with one `executeMethod("Undo")` per step; the host had no branch, so each call threw `method not supported`, the callback got `undefined`, and the revert loop finished having undone nothing while the plugin reported success. The four names now map onto the document's own `XUndoManager` (`src/document_bridge.cxx` `sessionUndoManager()`); `CanUndo`/`CanRedo` are read-only and `Undo`/`Redo` require `document.edit` (`src/protocol_adapter.cxx`). Gate `tests/test_undo_redo.py` + fixture `tests/plugins/undo-redo` prove the document effect (seed C2 → `SetValue` → `CanUndo`/`Undo`/`CanRedo`/`Redo`/`CanRedo` with C2 asserted): PASS 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.tPZS`) and 25.8.7.3 (`jPbb`, `9z0o`). Negative control: promoted `73e56d7c…` FAILs with all four replies `false` and `method not supported` in `host.log` (`s1yd`), so the gate measures the fix. The first cut made a new edit between Undo and Redo, which clears the redo stack; the gate correctly failed and the fixture was corrected — the test now encodes that a clean redo needs no intervening edit. Contract ADR-003 MLR-20; coverage `M2081/M2089/M2090/M2106` → `DONE`. Regressions `get_selected_text` PASS (`HNiu`), `selected_content` PASS (`g6PQ`), static/`node`/`git diff --check` PASS. Candidate `af6f82a5…` is **not promoted**; `dist` remains `73e56d7c…`. [Detail](RESULTS.md#shim-growth-slice-9-executemethodundoredocanundocanredo-2026-12-04)

46. **Done — slice 10: the plugin shim is top-frame only (review 2.14).** The document bridge and the page shim
   (`Asc.plugin`, `window.chrome.webview.postMessage`) were injected with `WEBKIT_USER_CONTENT_INJECT_ALL_FRAMES`,
   so any same-origin `<iframe>` inside a plugin page could issue `callCommand`/`executeMethod` as that plugin
   session. WebKitGTK 4.1 exposes no frame identity on `script-message-received` (`WebKitJavascriptResult` has no
   frame getter; `webkit_web_view_get_main_frame` does not exist), so the boundary is enforced at injection:
   both sites in `src/webhost_linux.cxx` now use `WEBKIT_USER_CONTENT_INJECT_TOP_FRAME`, and
   `extension/content/runtime.js` `send()` drops every message when `window.top !== window`. The four
   marketplace pages that embed iframes never touch `Asc` from the subframe, so no fixture changes. Gates:
   a new non-top-frame case in `tests/test_runtime.js` (zero `ready`/`callCommand` sends) and a static assertion
   in `tests/check_linux_runtime_hardening.py`; both fail on the previous code. Live regressions PASS
   `undo_redo` 25.8.7.3 (`d75I`), `paste_text` 25.2.3.2 (`NK82`), `selected_content` 25.8.7.3 (`h2BQ`).
   Candidate `49bd9285…` is **not promoted**; `dist` remains `73e56d7c…`.
   [Detail](RESULTS.md#shim-growth-slice-10-top-frame-only-bridge-injection-2026-12-04)

47. **Done — slice 11: `executeMethod("PasteHtml")` (Writer) and `executeMethod("GetDocumentLang")`.** Both
   threw `method not supported`. `GetDocumentLang` now reads the document's default style `CharLocale` and
   answers an exact BCP-47 string (`documentLanguage()`, read-only grant); gate `tests/test_get_document_lang.py`
   PASS 25.8.7.3 (`qSG4`) and 25.2.3.2 (`TLZu`) with a `fr-FR` default style asserted back as `lang=fr-FR`.
   `PasteHtml` inserts at the caret through an in-memory `SequenceInputStream` +
   `FilterName:"HTML (StarWriter)"` on a cloned `XTextCursor` — **no system clipboard**, one Undo; Calc refuses
   explicitly. Gate `tests/test_paste_html.py` PASS on both prebuilts (`NTAC`, `nvIU`): body `seed Hello world`,
   bold run `CharWeight=150.0`, one Undo restores the seed. Negative control on the promoted `73e56d7c…` FAILs.
   Regressions `close_window`, `undo_redo`, `paste_text`, `get_selected_text`, `selected_content` PASS. Contract
   ADR-003 **MLR-22**; coverage `M2079` DONE, new `M2115` MAPPED-LIMITED. Candidate `79651ec2…` is **not
   promoted**; `dist` remains `73e56d7c…`. [Detail](RESULTS.md#shim-growth-slice-11-executemethodpastehtml-and-executemethodgetdocumentlang-2026-12-04)


48. **Done — slice 12: `attachEditorEvent("onTargetPositionChanged")` delivers real Calc selection changes.**
   The page already sent `{type:"attachEditorEvent", name}` but the host dropped it, so Quick Translator
   (`quicktranslator/plugin.js:818`) and Originality (`selection-watcher.js:63-64`) never saw a selection change.
   `src/selection_listener.cxx` now attaches a UNO `XSelectionChangeListener` to the controller's
   `XSelectionSupplier` on first use and posts `onTargetPositionChanged` (payload `{}`) to the page. Measured: Calc
   broadcasts the change on a coalescing timer (~4 s, main thread), so the gate sleeps untouched between moves
   rather than polling tightly. A review of the first passing tree found and fixed two defects: the page fired each
   event twice (`attachEditorEvent` registered the handler in both `listeners` and `event_<name>`; the honest count
   is 5, not 10), and the C++ listener registry held a strong ref to a closed document and stayed silent after a
   reopen (now `WeakReference` supplier + model-bound pruning). Gate `tests/test_target_position.py` PASS 25.8.7.3
   (`2jHX`) and 25.2.3.2 (`Y9IX`), `events=5` each; negative control on promoted `73e56d7c…` (`ea83`) FAILs at
   `attachEditorEvent not received`. Contract ADR-003 **MLR-23**; coverage `M2116` MAPPED-LIMITED. Candidate
   `99ecac93…` is **not promoted**; `dist` remains `73e56d7c…`.
   [Detail](RESULTS.md#shim-growth-slice-12-attacheditoredgeventontargetpositionchanged-2026-12-04)

49. **Done — slice 13: Writer text runs and character properties (`Api.CreateRun`/`CreateTextPr`/`AddElement`).**
   Writer plugins that build formatted text had no run object at all: `ApiParagraph` held a detached plain string,
   `InsertContent` flattened it, and no native command applied `CharWeight`/`CharPosture`/`CharHeight`. The shim now
   models `ApiTextPr` (validated `SetBold`/`SetItalic`/`SetFontSize`/`SetFontFamily`/`SetColor`, all returning
   `this`) and `ApiRun extends ApiTextPr` with one `_text` and one `_props`; `ApiParagraph` keeps an ordered
   `[{text}|{run}]` part list, and `InsertContent` with runs sends one `writer.insertRuns` call. `src/api_bridge.cxx`
   inserts all segment text first and then formats each run's exact character range (see the measured bug below),
   inside the single `CommandEngine::run` Undo context. Gate `tests/test_text_runs.py` + `tests/plugins/text-runs`
   asserts through UNO: body `seed RANTAIL`, `RAN` at `CharWeight 150 / ITALIC / 20pt`, `TAIL` at `100 / NONE /
   12pt`, exactly one Undo restores `seed `. PASS 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.ixfH`) and 25.2.3.2
   (`/tmp/ph-engine/runs/25.2.3.2.6xU8`). Negative control on promoted `73e56d7c…` FAILs with
   `command|error|text-runs|TypeError: not a function` (`/tmp/ph-engine/runs/25.8.7.3.aXLp`). A first live run
   (`gQNX`, `cdzM`) exposed a **real** defect, not a test bug: properties applied during the insertion loop landed on
   the following text (`RAN` plain, `TAIL` bold), because Writer applies character properties on an at-caret range to
   the text typed *after* it; the two-pass insert-then-format rewrite fixed it. Contract ADR-003 **MLR-24**; coverage
   `M0024/M0108/M0046` `DONE`, `M0036/M0092/M0039/M0075/M0082` `MAPPED-LIMITED`. `SetTextPr` (`M0101`) was left `TODO`
   for formatting the *selected* text; slice 14 (item 50) closed it as `MAPPED-LIMITED` MLR-25. Candidate `a49e388c…` is **not promoted**; `dist`
   remains `73e56d7c…`. [Detail](RESULTS.md#shim-growth-slice-13-writer-text-runs-and-character-properties-2026-12-04)

50. **Done — slice 14: Writer `ApiDocument.GetRangeBySelect()` + `ApiRange.SetTextPr` (in-place formatting of the selection).**
   Formatting plugins (texthighlighter, textcleaner, zotero, antidote, ai, mendeley) call
   `Api.GetDocument().GetRangeBySelect()`, guard on `GetText() !== ""`, then `range.SetTextPr(Api.CreateTextPr()…)`.
   Slice 13 built `ApiTextPr`/`ApiRun` but nothing could format *existing* selected text: there was no Writer range
   object and no in-place character write. The shim now has `ApiTextRange` (`GetClassType()=="range"`, `GetText()`
   → `writer.selectionText`, `SetTextPr(textPr)` → `writer.setTextPr` requiring an `ApiTextPr` and returning `this`);
   `ApiDocument.GetRangeBySelect()` returns it on Writer (probing `calc.activeSheetName` to branch) and the Calc
   `ApiWorksheet.GetSelection()` there, whose `SetTextPr` throws `"SetTextPr is not supported on Calc ranges"` (Calc
   cell formatting needs the range's own cell writer, not this path). `src/api_bridge.cxx` adds `writerSelection`
   (clones the **view cursor without** `collapseToEnd()`, so the selected span is preserved) and the
   `writer.selectionText`/`writer.setTextPr` ops that apply the mapped subset via `applyTextProperties` inside the
   one `CommandEngine::run` Undo context. Gate `tests/test_text_pr_range.py` + `tests/plugins/text-pr-range` seeds
   `seed ALPHA beta`, selects `ALPHA` through UNO, and asserts the body text is **unchanged** (in-place, not a
   replacement), `ALPHA` at `CharWeight 150 / CharHeight 20`, `seed `/` beta` still `100 / 12`, exactly one Undo,
   and no portion keeps the properties after it (the gate skips `undo()` on an empty stack, so a no-op fails on
   assertions instead of crashing). The strengthened oracle asserts exact `150/NONE/20` and neighbour `100/12`.
   PASS 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.eU8Q`, strengthened) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.0jiT`);
   `text_runs` regression re-PASS 25.8.7.3 (`25.8.7.3.BJyQ`). A first run
   (`25.8.7.3.cBrm`) FAILed on a **test bug**, not the product: the gate demanded an `ALPHA` portion after Undo, but
   Writer merges the reverted run back into its neighbours; the gate now asserts "no portion kept the properties".
   Contract ADR-003 **MLR-25**; coverage `M0101 SetTextPr` → `MAPPED-LIMITED` (MLR-25), `M0821 GetRangeBySelect` →
   `DONE`. A dead duplicate `ApiTextRange` declaration was removed after an independent verify pass; candidate
   `321f5ec0…` (`/tmp/ph-candidate-slice14b.oxt`) is **not promoted**; `dist` remains `73e56d7c…`.
   [Detail](RESULTS.md#shim-growth-slice-14-writer-getrangebyselect-and-in-place-settextpr-2026-12-04)

51. **Done — slice 15: `ApiDocument.InsertContent(content, isInline)` signature defect; dead generic bridge deleted; class-keyed coverage.** The unmodified `ai` engine library (`ai/scripts/engine/library.js:531`) and `marinamoji` (`composerHandoff.js:180,269`) call `doc.InsertContent([paragraph], true)`; the shim required exactly one argument and threw `TypeError`, so those commands failed with no edit. Upstream's real signature is `InsertContent(content, isInline, pr)` (`word/apiBuilder.js:8088`), where `isInline` only forces an empty-paragraph inline insert (`ForceInlineInsert`, `SelectedContent.js:145-147`) — a **no-op for the non-empty paragraph every corpus caller passes**. The shim now validates the boolean, accepts and ignores it (documented under **MLR-26** Writer-only), and **refuses** arity 3 (`pr.KeepTextOnly`/`OverwriteTableCells`) rather than silently dropping it. Gate `tests/test_inline_insert.py` + `tests/plugins/inline-insert` drives the exact upstream shape and asserts through UNO: body `seed INLINE`, bold `INLINE` at `CharWeight >= 150`, exactly one Undo restores `seed `. PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.3H1g`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.RAfk`, after one spurious exit-124 retry); clean negative control on the promoted `73e56d7c…` FAILs with `command|error|inline-insert|TypeError: not a function` and no edit (`/tmp/ph-engine/runs/25.8.7.3.jYNH`). Coverage `M0361 InsertContent` honesty fix: `editors` `plugin;word` → `word` (only Writer is mapped), `DONE` → `MAPPED-LIMITED`/MLR-26, test `test_api_shim.js` → the live `test_inline_insert.py`.

   **Dead generic bridge deleted (challenge finding #1).** `src/bridge_native.cxx`, `src/bridge_convert.cxx` were never in `PH_SOURCES`; `extension/js/bridge.js`, `bridge_boot.js`, `bridge_allowlist.json` were packed but never loaded (`src/command_engine.cxx` evaluates only `api_shim.js`); nothing called their JS or C++ entry points. All six removed, plus the three tests that only exercised them (`tests/test_bridge.js`, `test_bridge_boot.js`, `test_allowlist.js`). The one live use of `bridge_native.hxx` — the `utf8ToOUString` helper — moved to `src/utf8.hxx` (four includes updated); `scripts/check_card.py` protected/watched paths, `tests/run_member.py` docstring, `README.md`, `docs/LINUX_BUILD.md`, `docs/FULL_API_STATUS.md` F3 row, `docs/UNO_MAPPING.md` and `templates/README.md` corrected. ~1000 lines of misleading dead surface gone. Native rebuild OK (`/tmp/ph-build-relocated/bin/pluginhost.so`, 2 105 008 bytes); `scripts/run_stage_tests.sh` `RESULT: PASS`.

   **Class-keyed coverage (challenge finding #2).** `docs/API_COVERAGE.csv` gains an optional 9th `class` column (`*` = TODO no-claim; a concrete `Api*` class or `n/a` on every finished row). `tests/check_coverage.py` now **rejects** a DONE/MAPPED-LIMITED row whose class is `*`/empty or unknown — proven non-vacuously: patching `M0101` back to `*` makes the gate FAIL (`MAPPED-LIMITED row must name a class, not '*'`). `scripts/init_coverage.py` writes the column (`*` default); all 2116 ids and the 8 existing columns are unchanged. Coverage counts after the InsertContent honesty flip: `DONE=19 MAPPED-LIMITED=13 TODO=2084`.

   Combined candidate `/tmp/ph-candidate-slice16.oxt`, sha256 `a4f7b27336b719db4320e97375df2ad5f39a39981e38ca1d59a14febd4fa0a40`; **not promoted**; `dist/pluginhost-linux_x86_64.oxt` remains `73e56d7c…` (`/tmp/ph-promoted-guard.oxt` matches). Combined live regress on the candidate (25.8.7.3): `inline_insert` (`25.8.7.3.Zft3`) and `text_runs` (`25.8.7.3.uSEq`) PASS; the packed OXT now lists only `js/api_shim.js` under `js/`. [Detail](RESULTS.md#slice-15-insertcontent-signature-dead-bridge-removal-and-class-keyed-coverage-2026-12-04)


52. **Done — slice 16: `ApiParagraph.AddElement(element, nPos)` on a live paragraph, with index-position insert.**
   Upstream is `AddElement(oElement, nPos)` (`word/apiBuilder.js:11484`): `nPos` **undefined** appends before the
   paragraph end; a numeric `nPos` **splices before the child currently at that index** (`Add_ToContent(nPos, …)`,
   `:11494-11501`). The guard is `nPos < 0 || nPos > Content.length - 1` (`:11487`), and `Content` includes the
   ParaEnd mark, so the **valid range is `0..GetElementsCount()`** (`GetElementsCount` = `Content.length - 1`,
   `:11312`); `nPos == count` means insert before ParaEnd (append-equivalent), and only negative or above-count
   values return `false`. Accepted element types are `ApiRun | ApiInlineLvlSdt | ApiHyperlink | ApiFormBase |
   ApiMath` (`private_IsSupportedParaElement`, `:36501-36511`); everything else returns `false`, as does a run
   already in the document. The old shim (`extension/js/api_shim.js`) accepted **one argument only**, was
   **detached-only** (threw `can only add a run to a detached paragraph` on an indexed paragraph) and returned
   `this`. The corpus has **1596 one-arg** calls in 12 files (`cvbuilder` 1571, `ai`, …) and **8 two-arg** calls
   (`ai/scripts/generate.js:60` `0`; `marinamoji/.../kaeriten.js:626/707/953`; `zotero`/`mendeley`
   `citation-doc-service.js`; `onlymath` minified), all non-append. Now `AddElement(element, nPos)` returns a
   **boolean** (never `this`), returns `false` (no throw) for unsupported type / already-added run / out-of-range
   index, splices a detached paragraph's part list, and for a live paragraph sends the new
   `writer.insertRunAt(paragraphIndex, nPos|null, segments)` (null = append). Native: `src/api_bridge.cxx`
   enumerates the paragraph's children, anchors a model cursor at child `nPos` (or the paragraph end),
   `collapseToStart()`s it and reuses the **factored-out** two-pass `insertSegmentsAt` (same one-Undo logic as
   `insertRunsAtCaret`). **Measured limit:** Writer merges adjacent same-format text, so a "child" is a *portion*;
   probe: plain `AB`+plain `CD` → one portion `ABCD`; plain `AB`+underlined `CD` → `["AB","CD"]`; insert `XY` at
   child 1 → `ABXYCD`. Gate `tests/test_paragraph_index_insert.py` + `tests/plugins/paragraph-index-insert`
   (guid `…0019`) seeds two differently-formatted portions, inserts bold `XY` at child 1, asserts body `ABXYCD`,
   `XY CharWeight≥150`, `AB`/`CD` `100`, one Undo restores `ABCD`; PASS on 25.8.7.3 (`25.8.7.3.msOO`) and 25.2.3.2
   (`25.2.3.2.DYcE`), clean negative control on `73e56d7c…` (`25.8.7.3.M4Fa`, `TypeError: not a function`).
   Coverage `M0019 AddElement` → `MAPPED-LIMITED`/**MLR-28**, `editors=word`; `DONE=19 MAPPED-LIMITED=20 TODO=2077`.
   [Detail](RESULTS.md#slice-16-apiparagraphaddelementelement-npos--index-position-insert-on-a-live-paragraph-2026-12-04)
53. **Done — slice 17: `ApiTextPr` getters and `SetUnderline`.** `ApiTextPr` had only setters; the five getters
   (`GetBold/GetItalic/GetFontSize/GetFontFamily/GetUnderline`) now read the detached object's `_props` with **no
   native op** (unset → upstream default `false`/`0`/`""`), and `SetUnderline` is one `applyTextProperties` branch →
   Writer `CharUnderline` = `1` (`FontUnderline.SINGLE`, verified in
   `/usr/lib/libreoffice/sdk/idl/com/sun/star/awt/FontUnderline.idl:36,41`). Gate `tests/test_text_underline.py` +
   `tests/plugins/text-underline` asserts `ALPHA CharUnderline=1`, neighbours `0`, `CharWeight 100` unchanged, one
   Undo clears it; PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.BHDT`) and 25.2.3.2 (`25.2.3.2.S2H5`); clean
   negative control on `73e56d7c…` (`25.8.7.3.JHmi`, `TypeError: not a function`). Coverage `M0128 SetUnderline`
   and `M0351/M0431/M0446/M0483/M0484` getters → `MAPPED-LIMITED`/MLR-27, `editors=word`; `DONE=19
   MAPPED-LIMITED=19 TODO=2078`. [Detail](RESULTS.md#slice-17-apitextpr-character-getters-and-setunderline-2026-12-04)
54. **Done — slice 19: live character-property read.** New native op `writer.getTextPr(target)` reads the
   **document's** character properties for the live selection (`null`), a paragraph **mark**
   (`{kind:"paragraph",index}`, resolved to `paragraph->getEnd()`) or one Writer text portion
   (`{kind:"child",index,child}`), with the existing `ApiTextPr` getters. `ApiParagraph.GetElementsCount()` /
   `GetElement(i)` now answer for a live paragraph (portions, per MLR-28), and `ApiTextRange.GetTextPr()` reads the
   selection. A mixed target returns `null` per differing property; a Calc session is refused. Two defects found
   and fixed while gating it: the paragraph target originally read the range **start** (first portion) instead of
   the mark, and an unset `CharColor = -1` decoded to white `[255,255,255]` instead of `null`. Hooks-off gate
   `tests/test_text_pr_read.py` + `tests/plugins/text-pr-read` seeds plain `AB` + bold/20pt `CD`, asserts every
   read in-command, then appends the marker `PASSED`; through UNO it requires `ABCD` intact (`AB` 100/12, `CD`
   150/20), the marker present and exactly **one** Undo action. PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.5OjJ`)
   and 25.2.3.2 (`25.2.3.2.1TlC`); clean negative control on `73e56d7c…` (`25.8.7.3.MmeZ`, `TypeError: not a function`,
   no edit). Regressions PASS on the candidate: `text_runs`, `text_pr_range`, `text_underline`,
   `paragraph_index_insert`, `inline_insert`. Coverage `M0046 GetTextPr` corrected from `DONE`/`ApiRun`/shim-only to
   `DONE`/`word`/`ApiTextRange`/live test (it was an overclaim); getters `M0351/M0431/M0446/M0483/M0484` now cite the
   live gate under new MLR-29 (`editors=word`). `DONE=19 MAPPED-LIMITED=20 TODO=2077`. Candidate `deac16f2…` is **not
   promoted**; `dist` remains `73e56d7c…`. [Detail](RESULTS.md#slice-19-live-character-property-read-2026-12-04)
55. **Done — permission "conflict" closed as not-a-bug.** The two JSON shapes are already distinguished:
   `hostPermissions` **absent** ⇒ grant `document.read`/`document.edit`/`menu` (ADR-002 option A);
   **present** ⇒ the list narrows, and an empty list grants nothing (`src/protocol_adapter.cxx:75-80`). The
   header comment already says so (`src/plugin_config.hxx:18-20`); only `docs/review/review_forgotten.md:25` was
   stale and is now struck. Remaining gap is a *test*: stage 12 pins only the deny side.
56. **Done — `docs/API_INVENTORY.csv` reconciled with coverage.** Coverage had two rows the inventory never
   generated (`M2115 PasteHtml`, `M2116 onTargetPositionChanged`); both have real corpus demand
   (`PasteHtml` 7 plugins / 8 files, `onTargetPositionChanged` 7 files) and live gates, so they were **appended to
   the inventory** rather than deleted from coverage. Both files now carry 2116 rows with the same ids.
57. **Done — slice 20: paragraph list and current paragraph.** New native read op `writer.currentParagraph`
   returns the index of the body paragraph the view cursor is in (`null` when it is not in an enumerated body
   paragraph, e.g. inside a table cell); the shim maps upstream `ApiDocument.GetAllParagraphs()`
   (`word/apiBuilder.js:6978`) and `GetCurrentParagraph()` (`:7080`) onto it. `writer.paragraphCount` was reused
   for the list, so both answer over the same body-paragraph enumeration (tables skipped, Writer only). Measured on
   25.8.7.3: `XTextRangeCompare.compareRegionStarts(p->getStart(), caret)` is `1` when the paragraph starts before
   the caret, `0` on the same position, `-1` after — so the enclosing paragraph is the **last** paragraph starting
   at/before the caret, which makes a caret on a paragraph end mark belong to that paragraph and matches upstream's
   selection-start rule. Hooks-off gate `tests/test_paragraph_list.py` + `tests/plugins/paragraph-list` seeds
   `ALPHA`/`BETA`/`GAMMA` with the selection spanning `BETA`→`GAMMA`, asserts every read in-command (list length ==
   `GetElementsCount()` == 3, texts match `GetElement(i)`, current paragraph `BETA`), then appends the marker
   `PASSED`; a native same-document check seeds a 1×1 `TextTable` and requires the cell text absent from the body
   list, then asserts a caret at end-of-document maps to the paragraph after the table (`after`). PASS on 25.8.7.3
   (`/tmp/ph-engine/runs/25.8.7.3.qTKW`) and 25.2.3.2 (`25.2.3.2.lrKh`, after a spurious no-output run `ojzR`
   exited without a result); clean negative control on `73e56d7c…` (`25.8.7.3.oLGp`, `TypeError: not a function`,
   body unchanged, zero Undo). Regressions PASS on the candidate: `text_pr_read` (`I0my`), `paragraph_index_insert`
   (`Bwsb`), `text_runs` (`RUdH`). Coverage `M0349 GetAllParagraphs` / `M0352 GetCurrentParagraph` moved from
   `cell;pdf;slide;word`/`TODO` to `word`/`MAPPED-LIMITED`/MLR-30/`ApiDocument`; `DONE=19 MAPPED-LIMITED=22
   TODO=2075`. Candidate `4d5b122c…` is **not** promoted; `dist` remains `73e56d7c…`.
   [Detail](RESULTS.md#slice-20-paragraph-list-and-current-paragraph-2026-12-04)

58. **Done — slice 21: `ApiParagraph.RemoveElement(nPos)` / `RemoveAllElements()`.** Chosen from measured corpus
   demand (`docs/API_USAGE.csv`): `RemoveElement` is called by 6 plugins, `RemoveAllElements` by 5 (textcleaner and
   zhipu rebuild every run, zotero removes a stale `link.element`). Upstream (`word/apiBuilder.js:11359`/`:11380`)
   removes content and then `CorrectContent()` re-adds an empty run, so a paragraph always keeps **at least one**
   element; two native ops (`writer.removeChild`, `writer.clearParagraphChildren`) reproduce that by emptying the
   targeted portion's text. A native probe on 25.8.7.3 measured that deleting a portion's text leaves exactly one
   empty portion with the paragraph count unchanged, i.e. the same observable shape as upstream. Hooks-off gate
   `tests/test_paragraph_remove.py` + `tests/plugins/paragraph-remove` seeds `AB` plain + `CD` bold 150, runs
   `RemoveAllElements` → rebuild → `RemoveElement(0)` → `AddText("PASSED")` with a refused `RemoveElement(99)` in the
   middle, and asserts through UNO: body `CDPASSED`, exactly one remaining portion at `CharWeight 150`, exactly one
   Undo action. PASS on 25.8.7.3 (`25.8.7.3.eFR3`) and 25.2.3.2 (`25.2.3.2.isOp`); clean negative control on
   `73e56d7c…` (`25.8.7.3.8WAO`, `command|error|…|TypeError: not a function`, body `ABCD` unchanged, zero Undo).
   Regressions PASS on the candidate: `text_runs` (`7lAV`), `paragraph_index_insert` (`hjMz`, `VJFz` — one earlier
   abort `Qlar` was a shutdown-time SIGABRT after `command|ok`, reproduced independently of this slice), `text_pr_read`
   (`G9tU`). Coverage `M0079 RemoveAllElements` / `M0326 RemoveElement` moved from `cell;pdf;slide;word`/`TODO` to
   `word`/`MAPPED-LIMITED`/MLR-31/`ApiParagraph`; `DONE=19 MAPPED-LIMITED=24 TODO=2073`, and the widened-editor
   negative control fails the gate. Candidate `0ac6414…` is **not** promoted; `dist` remains `73e56d7c…`.
   [Detail](RESULTS.md#slice-21-paragraph-element-removal-2026-12-04)

59. **Done — coverage-tracking correction: two implemented methods were still `TODO`.** Cross-checking
   `extension/js/api_shim.js` against `docs/API_COVERAGE.csv` found **16 of 41 implemented methods still marked
   `TODO`**, so any "what is left" figure drawn from the table was wrong in both directions. `M0055 GetText` and
   `M0026 GetClassType` are now `word`/DONE/`ApiParagraph`, citing the live gate that asserts them inside a
   passing command (`tests/test_paragraph_list.py` asserts `GetText()` and `GetClassType() === "paragraph"` in
   the paragraph-list fixture before it appends its marker). `python3 tests/check_coverage.py` → `PASS; states:
   DONE=21 MAPPED-LIMITED=24 TODO=2071` (was `19/24/2073`). The remaining nine implemented-but-`TODO` methods
   (`GetRange`, `GetSelection`, `GetValue`, `GetName`, `Clear`, `ForEach`, `GetNumberFormat`, `SetNumberFormat`,
   `SearchAndReplace`) plus `PluginWindow` and `GetSelectionType` (implemented in `extension/content/runtime.js`
   but **absent from the table entirely**) are recorded in the defect register in
   [FULL_API_STATUS.md](FULL_API_STATUS.md#coverage-tracking-state-updated-2026-12-04-after-slice-24) with the
   reason each still needs a decision: the table is keyed by member name, so one row cannot honestly carry a
   Writer claim and a Calc claim at once. Next queue work must add the missing rows and pick that convention
   before more members are ranked.

60. **Done — slice 22: the Calc range read/write surface is proven on a real sheet.** The nine Calc
   `ApiWorksheet`/`ApiRange` members the corpus calls (`GetRange`, `GetSelection`, `GetValue`, `GetName`, `Clear`,
   `ForEach`, `GetNumberFormat`, `SetNumberFormat`) were already implemented and shipped, but no gate proved them
   and every one was still `TODO`. `tests/test_calc_range_read.py` + `tests/plugins/calc-range-read` now assert
   sheet name, rectangle vs bare `GetValue`, row-major `ForEach` and a write through a visited `ApiRange`,
   one-cell `Clear` leaving a neighbour, an applied date code and a refused non-date code, and exactly **one** Undo
   action — read back through UNO. The negative control on the promoted `73e56d7c…` **also passes**, because the
   Calc shim is already in `dist`; this slice therefore claims a tracking correction and documented limits, not new
   behaviour. Eight rows moved to `MAPPED-LIMITED`/MLR-32 (seven here, `GetSelection` via
   `tests/test_replace_text_smart.py`); `check_coverage.py` → `PASS; 21/32/2063`. Two fixture defects were found
   and fixed before the pass: assertions must be declared **inside** the `callCommand` callback (separate QuickJS
   context), and the >256-cell `ForEach` refusal cannot be a real-document assertion because the native throw
   latches `iterationError` and aborts the command (it stays unit-tested at `tests/test_api_shim.js:215`).
   [Evidence, runs and honest limits](RESULTS.md#slice-22-calc-range-readwrite-proof-and-tracking-correction-2026-12-04).
   `SearchAndReplace` (M1104) stays `TODO` (needs a Writer gate); `PluginWindow`/`GetSelectionType` still need
   `scripts/inventory.py` extended before a row can exist.

61. **Done — slice 23: `ApiWorksheet.GetActiveCell` + `ApiRange.GetClassType` on a live Calc sheet.**
   Date Picker, Icons, Pixabay, Random Cat and Serbian Text Converter call
   `Api.GetActiveSheet().GetActiveCell()` and then treat the result as an `ApiRange`; neither member existed, so
   every one of those plugins threw `TypeError: not a function` at its first command. The shim now builds the
   range from the **existing** `calc.activeCell` op (no new native code): the op already returns `[col, row,
   commandTitle]` for a single selected cell and refuses a multi-cell selection. `tests/test_calc_active_cell.py`
   + `tests/plugins/calc-active-cell` seed `C3`, select it, assert in-command that the active cell is a
   `"range"` reading `seed-c3-value` and that `GetActiveCell("C3")` is refused, then write the single marker
   `PASSED` into `A1`. PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.xXUA`) and 25.2.3.2
   (`/tmp/ph-engine/runs/25.2.3.2.96BN`); the negative control on the promoted `73e56d7c…` FAILs with
   `command|error|calc-active-cell|TypeError: not a function` (`/tmp/ph-engine/runs/25.8.7.3.N2F8`); the
   `calc-range-read` regression still passes (`/tmp/ph-engine/runs/25.8.7.3.QrCA`). `M0925` → `cell`/
   `MAPPED-LIMITED`/MLR-34/`ApiWorksheet`. Candidate `/tmp/ph-candidate-activecell.oxt`
   (`a725f071…`); `dist/` is **not** promoted and stays `73e56d7c…`.
   [Evidence](RESULTS.md#slice-23-getactivecell-on-a-live-calc-sheet-2026-12-04).

62. **Done — slice 24: coverage was blind to every member the corpus never calls.** `docs/API_COVERAGE.csv` is
   generated from the ONLYOFFICE *example* corpus, so a member the host really dispatches but no example calls
   had **no row at all** — `GetSelectionType`, `GetImageDataFromSelection` and `PluginWindow` were invisible,
   and `GetVersion` was `DONE` on a claim that did not hold. `tests/check_coverage.py` now greps every
   `src/*.cxx` for `name == "Member"` and requires a coverage row for each reviewed name, with an explicit,
   self-checking `DISPATCH_EXEMPT` map for the two names that must not have one (`LogTest` is a
   `PH_TEST_HOOKS`-only switch; `onSelectionChanged` is **not** an ONLYOFFICE plugin event — only
   `onTargetPositionChanged` is declared in `sdkjs/common/base-plugin-events.js`). Proven to bite: deleting a
   row fails the gate with the `src/` line that dispatches it. Three rows added and one corrected —
   `M2117 GetSelectionType` (MLR-36), `M2118 GetImageDataFromSelection` (MLR-37), and `M0399 GetVersion`
   `DONE` → `MAPPED-LIMITED`/MLR-35 because the reply is the host's own `1.0.0`, not the editor build.
   `GetImageDataFromSelection` had a **stale** gate: `tests/plugins/probe-real` reported `{bytes, head}` while
   `tests/test_stage14.py` expected `{src, width, height}`, so it had never passed. Fixed, and it now passes
   live on a 2×1 PNG (`/tmp/ph-engine/runs/25.8.7.3.ILWS`) with a clean negative control
   (`/tmp/ph-engine/runs/25.8.7.3.DvGC`); it needs the hooks build (`/tmp/ph-candidate-hooks14.oxt`).
   [Evidence](RESULTS.md#slice-24-coverage-blindness-and-the-dispatch-gate-2026-12-04).

63. **Done — slice 25: dialog-surface and toolbar rows; the runtime dispatch gate now sees page-local members.**
   `PluginWindow` was invisible to the slice-24 gate because it never reaches the native bridge: the page
   runtime installs it (`window.Asc.PluginWindow`, `runtime.js:443`) and answers
   `AddToolbarMenuItem`/`UpdateToolbarMenuItem` itself (`runtime.js:495`). `tests/check_coverage.py` now also
   scans `extension/content/runtime.js` for `name === "X"` dispatch and `window.Asc.X = …` exports
   (`_scan_runtime`, `RUNTIME_NAME_RE`, `RUNTIME_EXPORT_RE`), so a page-local member without a coverage row fails
   the build like a native one. Three rows added: `M2119 AddToolbarMenuItem` and `M2120 UpdateToolbarMenuItem`
   (`MAPPED-LIMITED`/**MLR-38**, `editors=cell`), and `M2121 PluginWindow` (`MAPPED-LIMITED`/**MLR-39**,
   `editors=cell`). MLR-38 records that the toolbar is page-local flat HTML text buttons (not the native ribbon;
   only the `{guid,tabs:[{text,items:[{id,type:"button",…}]}]}` button shape is accepted, click via
   `attachToolbarMenuClickEvent`) — this is why OnlyMath's `"big-button"`/nested payload is refused, not a code
   bug. MLR-39 records the `PluginWindow` native GTK-dialog contract (allowed option keys, `isVisual===true`,
   1–2 buttons ≤160 UTF-8 bytes with ids 0/1 and -1→1, `.html`-only same-origin URL, size 100–4000, one dialog at
   a time from a current toolbar opener, non-modal report windows survive a button press). `python3
   tests/check_coverage.py` → `PASS; DONE=20 MAPPED-LIMITED=40 TODO=2061`; deleting `M2121 PluginWindow` fails the
   gate at `runtime.js:443` (negative control). Live evidence is the existing Chinese Formatter gates
   (`test_smart_convert.py` two-dialog Apply & Save + one Undo; `test_upstream_chinese_formatter.py --settings`
   native form open/Escape/reopen/Save with unchanged cells). Candidate `/tmp/ph-candidate-smart6.oxt`
   (`dcdd9e8b…`); **`dist/` is not promoted** and stays `73e56d7c…`.
   [Evidence](RESULTS.md#slice-25-dialog-surface-and-toolbar-coverage-2026-12-04).

64. **Done — slice 26: the `ApiRange` row/column address getters are answered read-only.**
   `GetRow` (6 plugins), `GetCol` (5), `GetRowsCount` (3) and `GetColumnsCount` (2) are real dependencies of
   Icons, Pixabay, Random Cat, Salesforce, Serbian Text Converter, Curly, AI and Zhipu. Upstream
   (`/tmp/sdkjs2/cell/apiBuilder.js:10991,11006,11173,11195`) defines them as **1-based top-left**
   (`bbox.r1+1`, `bbox.c1+1`) and **size** (`getHeight()`, `getWidth()`), not as an end index.
   The new native `calc.rangeBounds(sheet, addr)` (`src/api_bridge.cxx:963-969`) returns zero-based
   `[startCol, startRow, endCol, endRow]` from `XCellRangeAddressable::getRangeAddress()`, normalised with
   `min`/`max` so a reversed address (`"C3:B2"`) does not depend on UNO preserving input order; the shim
   (`extension/js/api_shim.js:103-116`) translates at the boundary and never parses an address string, so
   `"A:A"`/`"1:1"` stay correct. It is a **separate op on purpose**: `calc.iterationBounds` requires a command
   Undo context, an unprotected sheet and ≤256 cells because it bounds `ForEach` writes, and a read-only getter must
   not inherit those write preconditions. Rows `M0042/M1460/M0491/M0479` →
   `cell`/`MAPPED-LIMITED`/**MLR-40**, gated by `tests/test_calc_range_read.py`.
   `python3 tests/check_coverage.py` → `PASS; DONE=20 MAPPED-LIMITED=44 TODO=2057`; usage-weighted coverage
   **402/1142 = 35.2%** (was 385/1142 = 33.7% / 386 = 33.8%). Live PASS on 25.8.7.3
   (`/tmp/ph-engine/runs/25.8.7.3.O562`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.Sw1g`); negative control on
   the promoted guard (`/tmp/ph-engine/runs/25.8.7.3.WBFv`) fails with
   `command|error|calc-range-read|TypeError: not a function`. Candidate
   `/tmp/ph-candidate-slice26b.oxt` (`f85f5705…`, supersedes `26d5b5e8…`) is **not promoted**; `dist/` stays
   `73e56d7c…`.
   **Parked, not done here:** `AddContextMenuItem` (`M2064`) is marked `DONE` on a JS-only test while
   `UpdateContextMenuItem` (`M2075`) is `TODO`; both are the same `extension/content/runtime.js:506` branch, and the
   live `tests/test_stage15.py` gate needs a `context_menu_example` fixture absent from the pinned corpus.
   [Evidence](RESULTS.md#slice-26-apirange-rowcolumn-address-getters-2026-12-04).

65. **Done — slice 27: the context-menu pair renders and clicks a real native menu; rows re-stated honestly.**
   `AddContextMenuItem` (`M2064`) and `UpdateContextMenuItem` (`M2075`) share `extension/content/runtime.js:506`.
   A local fixture (`tests/plugins/context-menu-live`) and a physical gate (`tests/test_context_menu_live.py`) prove
   the full chain without the absent upstream `context_menu_example`: two `protocol|contextMenu|…|items=1`
   registrations, a **physical** right-click running the native interceptor (`ctxmenu|returned`), the plugin item
   exposed as a **visible** `ROLE_MENU_ITEM` via AT-SPI, and a **physical** click dispatching
   `ctxmenu|click|…|live-update` and writing `B1`; the Add handler survives Update (internal dispatch writes `A1`).
   Rows `M2064/M2075` → `cell`/`MAPPED-LIMITED`/**MLR-41** (nested submenus are flattened; the parent grouping is
   the honest difference). `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=46 TODO=2056`;
   usage-weighted **403/1142 = 35.3%**. Live PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.pkSF`) and 25.2.3.2
   (`/tmp/ph-engine/runs/25.2.3.2.4mt1`), run against the promoted guard `73e56d7c…`; `dist/` unchanged, nothing
   promoted or committed. [Evidence](RESULTS.md#slice-27-context-menu-renders-and-clicks-a-real-native-menu-2026-12-04).

66. **Done — slice 28: Writer paragraph properties (`ApiParaPr` + `ApiParagraph` pass-throughs).**
   Candidate **A** from the consolidation below. `ApiParagraph.GetParaPr()` now returns a fresh `ApiParaPr`
   snapshot over six fields (`jc`, `spacingBefore`, `spacingAfter`, `indLeft`, `indRight`, `indFirstLine`) and the
   matching setters write through the new `writer.getParaProps` / `writer.setParaProps`
   (`extension/js/api_shim.js:334-374`, `src/api_bridge.cxx:661-734`). Twips ⇄ 1/100 mm is
   `round(twips*2540/1440)`, matching upstream `private_Twips2MM`; `jc` maps to `ParaAdjust`
   LEFT/RIGHT/CENTER/BLOCK. Unknown keys, wrong types and non-Writer sessions are refused; detached paragraphs
   throw instead of pretending to format. Direct `ApiParagraph.SetJc`/`SetSpacingAfter`/… are an **extension**
   beyond upstream sdkjs (which only defines them on `ApiParaPr`); they are answered so the plugin's later read
   matches, but recorded as MAPPED-LIMITED, never DONE of a real sdkjs method.
   13 coverage rows (`M0034/M0056/M0190/M0223/M0258/M0279/M0280/M0355/M0428/M0429/M0430/M0438/M0439`) →
   `word`/`MAPPED-LIMITED`/**MLR-42**. `python3 tests/check_coverage.py` →
   `PASS; DONE=19 MAPPED-LIMITED=59 TODO=2043`; usage-weighted **432/1142 = 37.8 %** (was 403/1142 = 35.3 %).
   Live PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.pXhR`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.d1ot`):
   `FirstPASSED`, `ParaAdjust=CENTER`, `ParaBottomMargin=423`, exactly one Undo, formatting+text restored.
   Negative control on the promoted guard (`/tmp/ph-engine/runs/25.8.7.3.Fk6H`) exits 1 with
   `command|error|paragraph-props|TypeError: not a function`. Candidate `/tmp/ph-candidate-slice28.oxt`
   (`3d230ac6…`) is **not promoted**; `dist/` stays `73e56d7c…`.
   **Live-proven subset only:** indexed `jc` + `spacingAfter`; the selection (`null`) path, `spacingBefore`,
   `indLeft`, `indRight` and `indFirstLine` are implemented and unit-gated but not live-proven.
   [Evidence](RESULTS.md#slice-28-writer-paragraph-properties-2026-12-05).

67. **Done — slice 30: Calc `ApiRange.GetAddress` + `Api.GetSelection`; Calc `Select` deferred.**
   Candidate **D** was re-measured and split: **Calc `ApiRange.Select` has zero real callers** (all eight `.Select()`
   sites in the pinned marketplace corpus are Writer `ApiParagraph`/content-control calls), so it is deferred, and
   the slice became the two Calc members that *are* called — `Api.GetSelection()` (7 plugins) and
   `ApiRange.GetAddress(...)` (`ai`, `serbian-text-converter`, `salesforce`). Both are a **pure JS shim** over the
   existing `calc.selection` / `calc.rangeBounds` reads; **no native change**, so `scripts/pack.sh` was enough.
   `Api.GetSelection` is `Api.GetActiveSheet().GetSelection()` (upstream `cell/apiBuilder.js:1227`), reusing MLR-32
   preconditions; `GetAddress` formats the native bounds as xlA1 and refuses xlR1C1/`External`/`RelativeTo` before
   any native call (`extension/js/api_shim.js:166-194,598-600`). Row `M0118` → `cell`/`MAPPED-LIMITED`/**MLR-43**;
   `M0085 Select` stayed `TODO` here *(superseded by item 68: the Writer `ApiParagraph` member is now `MAPPED-LIMITED`/MLR-44; the Calc/other-editor `Select` members remain `TODO`)*.
   `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=60 TODO=2042`; usage-weighted recomputed fresh
   **435/1142 = 38.1 %** (was 432/1142 = 37.8 %). Live PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.nuAg`) and
   25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.vZvD`); negative control on the guard
   (`/tmp/ph-engine/runs/25.8.7.3.Wzv1`) exits 1 with `TypeError: not a function`; `calc-range-read` regression
   (`/tmp/ph-engine/runs/25.8.7.3.8Bak`) PASS. Candidate `/tmp/ph-candidate-slice30.oxt` (`421a3d52…`) is **not
   promoted**; `dist/` stays `73e56d7c…`.
   **Live-proven subset only:** xlA1 with no `External`/`RelativeTo`; the refusals are unit-gated only.
   [Evidence](RESULTS.md#slice-30-calc-apirangegetaddress-and-apigetselection-2026-12-05).

68. **Done — slice 31: Writer `ApiParagraph.Select()`; `ApiRange`/content-control `Select` deferred.**
   Candidate **E**, narrowed after re-measurement. Upstream `word/apiBuilder.js:12847` is
   `RemoveSelection(); Paragraph.SelectAll(); Document_SetThisElementCurrent();` — a **selection move, not an
   edit**. It is mapped to one new native op `writer.selectParagraph(index)` (`src/api_bridge.cxx:1255-1276`) that
   resolves the paragraph through the existing body enumeration and calls `XSelectionSupplier.select(paragraphRange)`
   on the view controller; the shim (`extension/js/api_shim.js:430-443`) validates arity and refuses a detached
   paragraph before any native call. No Undo context is opened, so `Select()` contributes **zero** Undo actions.
   Writer-only; a Calc session is refused. Row `M0085 Select` is **narrowed** from
   `cell;form;pdf;plugin;slide;word`/TODO to `word`/`MAPPED-LIMITED`/**MLR-44**/`ApiParagraph`.
   **Deliberately out of this slice:** `ApiRange.Select` (needs a native `writer.search`; `originality`'s
   `Search()[0].Select()`), and the content-control `Select` members (need an `ApiContentControl` object model
   with `GetAllContentControls`/`GetInternalId`), so the Calc/slide/pdf `Select` rows remain `TODO`.
   Because the change touches `src/`, this slice **rebuilt** (`bash scripts/build.sh`) and repacked.
   `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=61 TODO=2041`; usage-weighted recomputed
   fresh **443/1142 = 38.8 %** (was 435/1142 = 38.1 %). Live PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.zBL4`)
   and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.EMNU`): selection reads `"BRAVO"`, paragraphs
   `ALPHA`/`BRAVO`/`CHARLIEPASSED`, one Undo (the marker edit). Negative control on the guard
   (`/tmp/ph-engine/runs/25.8.7.3.LRWo`) exits 1 with `TypeError: not a function`; `paragraph-props` regression
   (`/tmp/ph-engine/runs/25.8.7.3.tgIc`) still PASSes. Candidate `/tmp/ph-candidate-slice31.oxt` (`86c124c8…`) is **not
   promoted**; `dist/` stays `73e56d7c…`.
   [Evidence](RESULTS.md#slice-31-writer-apiparagraphselect-2026-12-05).

69. **Done — slice 32: Writer `ApiParagraph.Delete()`; `ApiRange`/`cell`/`pdf`/`slide` `Delete` deferred.**
   Upstream `word/apiBuilder.js:11397` returns `false` when the paragraph has no parent, else removes one
   element from the parent content. Mapped to one native op `writer.deleteParagraph(index)`
   (`src/api_bridge.cxx:846-860`, dispatched `:1401-1408`) over `XText::removeTextContent(paragraphRange)`;
   the shim (`extension/js/api_shim.js:494-510`) validates arity and answers the native boolean. **Measured
   (probe on the 25.8.7.3 prebuilt):** the op deletes the paragraph text **and its mark** (`ALPHA/BRAVO/CHARLIE`
   → `ALPHA/CHARLIE`, body `"ALPHA\nCHARLIE"`), one Undo restores it, deleting the **only** paragraph is a
   silent no-op, and a **stale** range silently deletes a neighbour — so the op re-resolves the live index on
   every call and returns `false` for the only paragraph (the one enumerated value difference from upstream).
   The delete joins the single `CommandEngine::run` context, so a `callCommand` stays **one** Undo action
   (measured title `Plugin command #N`, not the raw `Delete Paragraphs`). Writer only; Calc refused. Row
   `M0084 Delete` narrowed from `cell;pdf;slide;word`/TODO to `word`/`MAPPED-LIMITED`/**MLR-45**/`ApiParagraph`;
   `ApiRange.Delete` (zotero's `margin.Delete()`) needs the same range-identity model as `Search` and stays TODO.
   Because the change touches `src/`, this slice **rebuilt** and repacked.
   `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=62 TODO=2040`; usage-weighted recomputed
   fresh **450/1142 = 39.4 %** (was 443/1142 = 38.8 %). Live PASS on 25.8.7.3
   (`/tmp/ph-engine/runs/25.8.7.3.pdel2.e9Jx`) and 25.2.3.2
   (`/tmp/ph-engine/runs/25.2.3.2.pdel2.3119732`): seed `ALPHA/BRAVO/CHARLIE`, after deletes `ALPHAPASSED`,
   exactly one Undo (`Plugin command #1`), `undo.undo()` restores `ALPHA/BRAVO/CHARLIE`. Negative control on the
   guard (`/tmp/ph-engine/runs/25.8.7.3.pdelneg.dQJT`) exits 1 with
   `command|error|paragraph-delete|TypeError: not a function`. Candidate `/tmp/ph-candidate-slice32.oxt`
   (`febbe5ed…`) is **not promoted**; `dist/` stays `73e56d7c…`. **Live-proven subset:** both prebuilt releases
   above; no other release is claimed.
   [Evidence](RESULTS.md#slice-32-writer-apiparagraphdelete-2026-12-05).

70. **Done — slice 33: `ApiDocument.Push(paragraph)` appends a block to the Writer body.**
   **Challenge pass on slice 32 and the queue (2026-12-05).** Done well: `Delete` measured the native primitive
   *before* mapping (`removeTextContent` removes the mark, one Undo, stale range deletes a neighbour) and that
   measurement changed the contract (`false` on the only paragraph, per-call index re-resolution). Worst: the
   slice-32 evidence block shipped claiming "25.8.7.3 only" long after the 25.2.3.2 rerun had actually passed —
   a documentation lag, corrected this turn; and the roadmap's own "uncovered" framing was stale, since
   `GetElement`/`AddElement`/`GetElementsCount`/`InsertContent`/`CreateParagraph`/`CreateRun` are already DONE.
   Forgotten: `ApiDocumentContent` is not modelled at all (no `GetContent`, no block-`Push`), which is invisible
   on the coverage CSV because the row is name-keyed. Over-engineering avoided: no `ApiTable`/`ApiDrawing`/
   content-control model, no slide host, no range-handle registry invented just to raise the number.
   **Four candidate solutions measured against the corpus and upstream `sdkjs`:**
   (A1) block `Push` on a live `ApiDocument` with a detached paragraph — cvbuilder (`oDocument.Push(oParagraph)`,
   ~28 sites), zhipu, curly's `insertText` fallback; one native block append, no new object model; **smallest**.
   (A2) paragraph `Push` of an existing *element* between paragraphs — termef's footnote path; needs a
   move/remove semantic (`IsUseInDocument` guard upstream), **medium**.
   (B) `GetContent`/`ApiDocumentContent` object model — needed by A2/ai/slides; **large**, only meaningful once
   tables/drawings exist. (C) `AddDrawing`/`CreateImage` — largest cluster (9+9) but needs a drawing/image model
   and a graphic insert; **large**, out of the current one-action-one-Undo budget. (D) `ApiRange.Search`/`Select`
   — still blocked on a range-identity registry; **deferred**. (E) `GetStyle`/`SetStyle` — needs an `ApiStyle`
   model; **deferred**.
   **Cherry-pick: A1.** It is the smallest complete change (one native `writer.appendParagraph` that reuses
   `insertSegmentsAt` + `applyParagraphProperties` on a new body paragraph), it unblocks a real, self-contained
   plugin outcome (a generated CV builds its paragraphs), it introduces no speculative model, and it is exactly
   the receiver the two highest-site plugins use. A2 and B are recorded as the immediate follow-ups that A1's
   surface will make cheap.
   **Plan (write set):** `src/api_bridge.cxx` (new op `writer.appendParagraph(segments, paraProps)` +
   dispatch, reusing `insertSegmentsAt`/`applyParagraphProperties`); `extension/js/api_shim.js`
   (`ApiDocument.prototype.Push` for a detached paragraph; refuse an element receiver and a live paragraph with a
   `TypeError` before any native call, and refuse Calc); `tests/test_api_shim.js` (one native call, arity,
   wrong-receiver refusals with zero native calls); `tests/plugins/paragraph-push/`; `tests/test_paragraph_push.py`
   (live Writer gate: body grows by one paragraph, run formatting preserved, exactly one Undo, one Undo removes
   it). Docs: new **MLR-46**, `M0012 Push` narrowed to `word`/`MAPPED-LIMITED`/MLR-46/`ApiDocument`,
   `SCOPED_MLRS["MLR-46"]={"word"}`, RESULTS slice-33 entry. `dist/` stays `73e56d7c…`; nothing committed.
   **Outcome (measured 2026-12-05):** A1 shipped as `writer.appendParagraph(segments, paraProps)`
   (`src/api_bridge.cxx:873-917`, dispatched `:1465-1474`). Three standalone UNO probes fixed the contract before
  the mapping (`/tmp/ph-engine/runs/probe33.5JnT`, `probe33.Tycf`, `probe33.XrYb`): one `PARAGRAPH_BREAK` at
   `body.getEnd()` adds exactly one paragraph (even after a trailing table), the two-pass insert splits
   `BRAVO`/`CHARLIE` at CharWeight 150/100, and one `enterUndoContext` yields exactly one `Plugin command #1`
   Undo with `ParaAdjust=3`/`ParaBottomMargin=423` restoring `['ALPHA']`. The shim's
   `ApiDocument.prototype.Push` (`extension/js/api_shim.js:663-693`) sends one native call, carries the detached
   ParaPr's six MLR-42 properties, and answers `false` (zero calls) on a repeat Push while refusing every wrong
   receiver with a `TypeError` before any native call. `MLR-46` records the contract and **lifts** MLR-42's old
   detached-formatting refusal. `M0012 Push` is narrowed from `cell;pdf;plugin;slide;word`/TODO to
   `word`/`MAPPED-LIMITED`/MLR-46/`ApiDocument`; `SCOPED_MLRS` gains `MLR-46`.
   `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=63 TODO=2039`; usage-weighted recomputed
   fresh **457/1142 = 40.0 %** (was 450/1142 = 39.4 %). Live PASS, hooks-off, in-command assertions, candidate
   `/tmp/ph-candidate-slice33.oxt` (`ab958dc8…`): 25.8.7.3
   (`/tmp/ph-engine/runs/25.8.7.3.HTep`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.bVhc`) both give paragraphs
   `["ALPHA","BRAVOCHARLIEPASSED",""]`, pushed portions `[("BRAVO",150.0),("CHARLIEPASSED",100.0)]`,
   `ParaAdjust=3`, `ParaBottomMargin=423`, exactly one Undo (`Plugin command #1`), one `undo()` restoring
   `["ALPHA"]`. Negative control against the promoted guard `73e56d7c…`
   (`/tmp/ph-engine/runs/25.8.7.3.CV70`) exits 1 with `command|error|paragraph-push|TypeError: not a function`.
   Candidate is **not** promoted; `dist/` stays `73e56d7c…`, nothing committed. **Live-proven subset:** Writer
   `ApiDocument` on both prebuilt releases only; `ApiParagraph.Push(run)`, `ApiDocumentContent`, table/sdt Push
   and the `cell`/`pdf`/`slide` Push members remain `TODO`.
   [Evidence](RESULTS.md#slice-33-writer-apidocumentpush-2026-12-05).

71. **Done — slice 34: character-property setters/getters (`ApiTextPr` and its `ApiRun`/`ApiParagraph`/
   `ApiTextRange` inheritors).** Implemented `strikeout`/`doubleStrikeout`/`caps`/`smallCaps`/`spacing` in the
   two existing `src/api_bridge.cxx` tables (`applyTextProperties`, `readTextProperty`) plus the five
   `Set*`/`Get*` pairs on the shim's `ApiTextPr` (inherited by `ApiRun`, the live child run,
   `ApiParagraph.GetTextPr()`, and `ApiTextRange.GetTextPr()/SetTextPr()`). Conversions: `strikeout` ->
   `CharStrikeout` `SINGLE`=1 / `NONE`=0; `doubleStrikeout` -> `DOUBLE`=2 / `NONE`=0; `caps` -> `CharCaseMap`
   `UPPERCASE`=1 / `NONE`=0; `smallCaps` -> `SMALLCAPS`=4 / `NONE`=0; `spacing` = `round(twips * 2540 / 1440)`
   (1/100 mm), `null` -> 0, read back in TWIPS, mixed selection -> `null`. `MLR-47` records the contract
   (Writer only, per-run, `SetHighlight` **NOT** covered, and `CharStrikeout`/`CharCaseMap` are single UNO
   properties so a pair collapses to the last write). All **ten** name-keyed rows are narrowed (the plan's
   "7 members" counted distinct name pairs): `M0210`/`M0495`, `M0154`/`M0578`, `M0115`/`M0577`,
   `M0232`/`M0583`, `M0226`/`M0584` to `word`/`MAPPED-LIMITED`/MLR-47/`ApiTextPr`; `SCOPED_MLRS` gains `MLR-47`.
   `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=73 TODO=2029`; usage-weighted recomputed
   fresh **470/1142 = 41.2 %** (was 457/1142 = 40.0 %). Live PASS, hooks-off, in-command assertions, candidate
   `/tmp/ph-candidate-slice34.oxt` (`053efeea…`): 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.DfmC`) and 25.2.3.2
   (`/tmp/ph-engine/runs/25.2.3.2.ogL0`) both give `after=["ALPHA","BRAVOPASSED"]`, `BRAVO` portion
   `CharStrikeout=1`, `CharCaseMap=4`, `CharKerning=423`, `CharWeight=100.0`, `ALPHA` all `0`, exactly one
   Undo (`Plugin command #1`), one `undo()` restoring `["ALPHA","BRAVO"]` with all three properties back to `0`.
   Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.4Jkq`) exits 1 with
   `command|error|text-pr-extra|TypeError: not a function`; `tests/test_text_pr_read.py` regression
   (`/tmp/ph-engine/runs/25.8.7.3.mcrS`) still PASSes. Candidate is **not** promoted; `dist/` stays
   `73e56d7c…`, nothing committed. **Live-proven subset:** Writer `ApiTextPr` on both prebuilt releases only;
   `SetHighlight`/`GetHighlight`, the separate caps-vs-small-caps boolean distinction, and the
   `cell`/`pdf`/`slide` editors remain `TODO`. [Evidence](RESULTS.md#slice-34-writer-apitextpr-character-properties-2026-12-05).
   **Challenge pass on slice 33 and the queue (2026-12-05).** Done well: `Push` probed the primitive *before*
   writing the op (one `PARAGRAPH_BREAK` at `body->getEnd()`, re-resolve the last paragraph, format while empty,
   then insert runs) and that probe changed the implementation order (`applyParagraphProperties` first); the
   negative control against the promoted guard proves the gate measures new code. Worst, and it is the same
   defect as slice 32: the shipped plan text still said "in progress" after the work was green, and the
   evidence block only became true because a later turn reconciled it — the queue now states done-with-run-dirs
   in one edit. Forgotten: the shim models exactly six character properties (`bold`, `italic`, `fontSize`,
   `fontFamily`, `color`, `underline`) while `ApiTextPr` upstream has 13+, so real plugins
   (texthighlighter, styletemplates, zotero, mendeley, marinamoji) reach a `TypeError: not a function` on
   strikeout/caps/small-caps/double-strikeout/character-spacing/highlight. Over-engineering avoided: no
   `ApiStyle` model, no `ApiTable`/drawing model, no range-identity registry, no slide host.

72. **Done — slice 35: paragraph-flow members (`ApiParaPr` + `ApiParagraph` pass-through).** Implemented
   `SetSpacingLine`/`GetSpacingLineValue`/`GetSpacingLineRule`, `SetKeepNext`/`GetKeepNext`,
   `SetKeepLines`/`GetKeepLines`, `SetOutlineLvl`/`GetOutlineLvl` on the shim's existing `ApiParaPr` (and the
   direct `ApiParagraph` pass-through), recording into the **same** detached `ApiParaPr` so `Push` carries them
   and a live paragraph issues exactly one `writer.setParaProps`. Native side: the four keys are converted in
   `applyParagraphProperties` and read back in `getParaPropsJson` (`src/api_bridge.cxx`), riding the existing
   `writer.setParaProps`/`writer.getParaProps` ops (no new native op). Conversions recorded in **MLR-48**:
   `spacingLine` `auto` -> `ParaLineSpacing{PROP, round(n*100/240)}` (percent, `100`=1 line); `atLeast`/`exact`
   -> `{MINIMUM|FIX, round(twips*2540/1440)}` (1/100 mm, **not** twips); `keepNext` -> `ParaKeepTogether`;
   `keepLines` -> **`ParaSplit` inverted** (`true` -> `ParaSplit=false`); `outlineLvl` 1..9 -> `OutlineLevel`
   **identity** (`ParaOutlineLevel` does not exist), `null`/absent -> `0`. Shim clamps `Height<=0` and rejects a
   non-`auto|atLeast|exact` rule; refuses non-integer/out-of-range outline levels.
   `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=82 TODO=2020`; usage-weighted recomputed
   fresh **478/1142 = 41.9 %** (was 470/1142 = 41.2 %); covered usage names 83, uncovered 451 (of 534).
   `bash scripts/run_stage_tests.sh` → `RESULT: PASS (no failures)`; `node tests/test_api_shim.js`/`test_runtime.js`
   → PASS; `bash scripts/build.sh` rebuilt `pluginhost.so`. Candidate `/tmp/ph-candidate-slice35.oxt` sha256
   `87bd9bc9602be6a0ea8a9d153786ba7a8c38e5aac1ac68c8c2f68b2631fa3b0c`; `dist/` restored and re-verified at
   `73e56d7cd11e568c118340851ba97c273dd19c5388df3d17be4378a7387ad21f` (**not** promoted), nothing committed.
   Live, hooks-off, in-command assertions on a real Writer document (seed `First`; plugin sets exact-360-twip
   line spacing + KeepNext + KeepLines + outline level 2, reads them back, appends `PASSED`):

   | Release | Run dir | Status | Proof |
   | --- | --- | --- | --- |
   | 25.8.7.3 | `/tmp/ph-engine/runs/25.8.7.3.iGj6` | 0 | `body="FirstPASSED"`, `ParaLineSpacing=[3,635]` (FIX, 1/100 mm), `ParaKeepTogether=true`, `ParaSplit=false`, `OutlineLevel=2`, `undoTitles=1`, `restored=true`; `para_flow: PASS` |
   | 25.2.3.2 | `/tmp/ph-engine/runs/25.2.3.2.lhdp` | 0 | identical observed values; `para_flow: PASS` |

   Negative control against the promoted guard `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.q3u1`) exits **1** with
   `command|error|para-flow|TypeError: not a function`, proving the gate measures the new code. Regression
   `tests/test_paragraph_props.py` on the candidate (`/tmp/ph-engine/runs/25.8.7.3.OsFd`) still PASSes.
   **Defect caught by the live gate, not by the unit test:** the first live attempt
   (`/tmp/ph-engine/runs/25.8.7.3.Kq3f`, `25.2.3.2.YTui`) failed with
   `TypeError: unknown paragraph property: spacingLineRule` because the generic twips loop threw on the new keys
   before the dedicated flow block ran; the JS unit test stubs `call`, so it structurally could not see a
   native-side key rejection. Fixed by routing the five flow keys past the distance loop (`kParaFlowKeys`
   guard in `src/api_bridge.cxx`). **Live-proven subset:** Writer only, both prebuilt releases; the
   `cell`/`pdf`/`slide` paragraph-flow members remain `TODO`.
   [Evidence](RESULTS.md#slice-35-writer-paragraph-flow-properties-2026-12-05).

73. **Done — slice 36: `ApiStyle` named paragraph/character style catalogue.** Implemented `ApiDocument.GetStyle`
   (handle or `null`), `ApiDocument.CreateStyle(name, "paragraph"|"run")` (idempotent), `ApiStyle.GetName`/
   `GetType`, `GetTextPr`/`GetParaPr` as **write-through** property bags (the real styletemplates plugin mutates
   the returned Pr and never calls a style setter), `SetTextPr`/`SetParaPr`, and `SetBasedOn` (false for a
   non-style or a different family, no native write). Native: five `writer.*` ops reuse the existing character and
   paragraph converters (`applyTextPropertySet`, `getTextPrJsonFromSet`, `getParaPropsJson`); creation goes through
   the **document's** `XMultiServiceFactory` because the global ServiceManager returns an empty reference for
   `com.sun.star.style.ParagraphStyle` (measured). Conversions/limits in **MLR-49**. `python3 tests/check_coverage.py`
   → `PASS; DONE=19 MAPPED-LIMITED=85 TODO=2017`; `node tests/test_api_shim.js`/`test_runtime.js` and
   `bash scripts/run_stage_tests.sh` → PASS. Usage-weighted coverage (fresh, `plugin_count`) rose
   **478/1142 = 41.9 % → 488/1142 = 42.7 %** (86 covered names, 448 uncovered of 534). Candidate `/tmp/ph-candidate-slice36.oxt` sha256 `f7b6be82…`; `dist/`
   restored and re-verified at `73e56d7c…` (**not** promoted), nothing committed. Live PASS on 25.8.7.3
   (`/tmp/ph-engine/runs/25.8.7.3.to5Y`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.yS2n`): `CharWeight=150`,
   `CharHeight=20`, `CharColor=#0A141E`, `ParaAdjust=CENTER(3)`, `ParaKeepTogether=true`, `ParentStyle="Heading 1"`,
   `CV Run` only in `CharacterStyles`, one Undo removing both styles and the marker. Negative control
   `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.wAN4`) fails with `TypeError: not a function`; `test_paragraph_props.py`
   regression PASSes (`/tmp/ph-engine/runs/25.8.7.3.Ak6Y`). **Not claimed:** table/numbering/page/frame/cell style
   families, `SetName`, style-linked updates, default-style accessors, conditional table styles; `GetName`/`GetType`
   are unit-gated only. [Evidence](RESULTS.md#slice-36-apistyle-named-paragraphcharacter-catalogue-2026-12-05).

74. **Done — slice 37: `ApiColor` value object + `ApiTextPr.GetColor`/`SetColor(ApiColor)`.** Added the
   `ApiColor` value object and the colour factories the real plugins use: `Api.HexColor(hex)` (strips an optional
   `#`, unparsable → black), `Api.RGB(r,g,b)` (`& 0xFF` packing), `Api.AutoColor()`, and `ApiColor.GetRGB()`
   returning an **object `{r,g,b}`** (not a packed int — upstream `word/apiBuilder.js:25348`), `GetHex()` →
   `"#RRGGBB"`, `GetClassType()`, `IsAutoColor()`/`IsThemeColor()` (always false — theme colours not modelled).
   `ApiTextPr.GetColor()` returns `null` when unset/auto or mixed; `ApiTextPr.SetColor` accepts **both** upstream
   forms (9.1+ `SetColor(ApiColor|null)` and legacy `SetColor(r,g,b[,isAuto])`), collapsing to one `[r,g,b]` or
   `null`; native writes `CharColor`, and `null` writes `COL_TRANSPARENT` (`-1`). Native change is one branch in
   `applyTextPropertySet` to accept `null` colour; no new operation, no colour registry. Rule **MLR-50**.
   `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=91 TODO=2011` (6 colour rows narrowed:
   `HexColor` M0049, `RGB` M0004, `AutoColor` M0471, `GetRGB` M0490, `GetHex` M0153, `GetColor` M0261);
   `node tests/test_api_shim.js`/`test_runtime.js` and `bash scripts/run_stage_tests.sh` → PASS. Usage-weighted
   coverage **488/1142 = 42.7 % → 491/1142 = 43.0 %**. Candidate `/tmp/ph-candidate-slice37.oxt` sha256
   `ef0c9a42…`; `dist/` restored and re-verified at `73e56d7c…` (**not** promoted), nothing committed. Live PASS
   on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.2Tbc`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.WJbL`):
   `CD_CharColor=#0A141E`, neighbour `AB_CharColor=-1` (untouched), one Undo restoring `ABCD`. Negative control
   `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.ByWw`) fails with `TypeError: not a function`; `test_text_pr_read.py`
   regression PASSes (`/tmp/ph-engine/runs/25.8.7.3.mckh`). **Not claimed:** theme colours, `RGBA`/`GetRGBA`,
   `CreateRGBColor`, Calc character colour, slides/pdf. [Evidence](RESULTS.md#slice-37-apicolor-value-object-2026-12-05).

75. **Done — slice 38: `ApiParagraph` paragraph-wide character setters.** Added all eleven upstream setters
    (`SetBold`, `SetItalic`, `SetFontSize`, `SetFontFamily`, `SetColor`, `SetUnderline`, `SetStrikeout`,
    `SetDoubleStrikeout`, `SetCaps`, `SetSmallCaps`, `SetSpacing`), reusing `ApiTextPr.prototype[method]` as the
    single validator. **Live** call → one native `writer.setParagraphTextPr({kind:"paragraph",index}, props)`
    writing `Char*` on the paragraph's `XPropertySet` (every run AND the mark). **Detached** call → recorded in a
    `detachedCharPrs` WeakMap and carried through the optional third `charProps` argument of
    `writer.appendParagraph` (applied after the runs so paragraph keys override per-run keys, matching upstream
    apply-to-all). No new native op; every write joins the command's one `Plugin command #N` Undo. Rule
    **MLR-51**. `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=93 TODO=2009` (also narrowed
    the two cheap colour rows `IsAutoColor` M1705 / `IsThemeColor` M0588 to MLR-50/`ApiColor`).
    Also implemented the bulk form **`ApiParagraph.SetTextPr(ApiTextPr)`** (`word/apiBuilder.js:12750`), reusing the
    same native op — one `writer.setParagraphTextPr` for a live paragraph, `detachedCharPrs`/`Push charProps` for a
    detached one. It returns **boolean** like upstream (`false` on a wrong argument, `true` no-op on an empty Pr),
    not the setters' `TypeError`. `node tests/test_api_shim.js`/`test_runtime.js` and
    `bash scripts/run_stage_tests.sh` → PASS. Candidate `/tmp/ph-candidate-slice38.oxt` sha256 `00215e47…`; `dist/`
    restored and re-verified at `73e56d7c…` (**not** promoted), nothing committed. Live PASS on 25.8.7.3
    (`/tmp/ph-engine/runs/25.8.7.3.WhDc`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.2m3l`): `BRAVOPASSED`
    coalesces to one `150/20/0x0A141E` portion, `ALPHA` becomes `150/12/-1`/`ITALIC` via `SetTextPr` (the UNO
    proof), pushed `CHARLIE` `150/20`, one `Plugin command #1` Undo restoring mixed `BR 150/20` + `AVO 100/12`
    and un-bolding/un-italicising `ALPHA`. Negative control `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.XE3R`)
    fails with `TypeError: not a function`; `test_paragraph_push.py` (`/tmp/ph-engine/runs/25.8.7.3.RGDL`) and
    `test_text_pr_range.py` (`/tmp/ph-engine/runs/25.8.7.3.A3fD`) regressions PASS.
    **Not claimed:** paragraph-level `SetHighlight`/`SetLanguage`/`SetStyle`, and the `cell`/`pdf`/`slide`
    character models.
    [Evidence](RESULTS.md#slice-38-apiparagraph-paragraph-wide-character-setters-2026-12-05).

76. **Done — slice 39: `ApiParagraph`/`ApiParaPr` `SetStyle(style)`.** Added the paragraph-style base method
    (`ApiParaPr.SetStyle`, inherited as `ApiParagraph.SetStyle`; `word/apiBuilder.js:18360-18400`), writing
    Writer's existing `ParaStyleName` `XPropertySet` property through the single `applyParagraphProperties`
    owner. **Live** call → one `writer.setParaProps({target,props:{style}})`; **detached** call → recorded in
    the same `style` key of the `paraProps` bag `ApiDocument.Push` forwards to `writer.appendParagraph`
    (applied while the paragraph is empty, so per-run formatting still wins for per-run keys), with no second
    WeakMap/registry and no new native op. Every write joins the command's one `Plugin command #N` Undo.
    `getParaPropsJson` reads `ParaStyleName` back as `"style"` (omitted when empty), so `GetParaPr()` round-trips
    the name. Argument contract: an `ApiStyle` of family `paragraph`, a non-empty string, or `null`/`undefined`
    (→ `""`, clears). **Deliberate divergence (MLR-52):** a wrong type / non-paragraph `ApiStyle` throws
    `TypeError` (ZERO native calls) where upstream returns `this`; a nonexistent name still throws (matches
    upstream). `ApiParaPr.GetStyle` is **not** implemented (needs a resolved effective style — out of scope).
    Rule **MLR-52**. `python3 tests/check_coverage.py` → `PASS; DONE=19 MAPPED-LIMITED=94 TODO=2008` (narrowed
    row `M0028` `SetStyle` to `word`/`MAPPED-LIMITED`/MLR-52/`ApiParagraph`; the brief's `M0733` is
    `SetLegendFill` and was not touched). `node tests/test_api_shim.js`/`test_runtime.js` and
    `bash scripts/run_stage_tests.sh` → PASS. Candidate `/tmp/ph-candidate-slice39.oxt` sha256 `ee53b45e…`;
    `dist/` restored and re-verified at `73e56d7c…` (**not** promoted), nothing committed. Live PASS on 25.8.7.3
    (`/tmp/ph-engine/runs/25.8.7.3.Y8af`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.Wkss`):
    `after=["ALPHA","BRAVOPASSED","STYLED","VIA_PR"]`, `ParaStyleName` = `["Heading 1","Standard",
    "Slice 39 Style","Slice 39 Style"]`, one `Plugin command #1` Undo restoring `["ALPHA","BRAVO"]` with
    `["Standard","Standard"]`. Negative control `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.1XuW`) fails with
    `command|error|para-style|TypeError: not a function`; `test_paragraph_push.py`
    (`/tmp/ph-engine/runs/25.8.7.3.XYUd`) and `test_para_chars.py` (`/tmp/ph-engine/runs/25.8.7.3.6ScL`)
    regressions PASS. **Not claimed:** `ApiParaPr.GetStyle`, `SetStyleName`, and the `cell`/`pdf`/`slide`
    editors. [Evidence](RESULTS.md#slice-39-apiparagraphapiparapr-setstyle-2026-12-05).

77. **Done — slice 40: `ApiParagraph.AddTabStop()` / `AddLineBreak()`.** Extended the single native segment
    owner `insertSegmentsAt` (`src/api_bridge.cxx:645-715`) so a segment may be `{tab:true}` (a literal TAB;
    the prebuilt `ControlCharacter` header has **no** `TAB` constant) or `{lineBreak:true}`
    (`ControlCharacter::LINE_BREAK`, a soft break, **not** a new paragraph). Both measured as **one** text
    position on both releases (`getString()` → `"A\tB\nC"`), so pass 2 advances over them but never applies
    character properties to a control segment; a segment with none of text/tab/lineBreak (or more than one)
    still throws. All three existing callers (`appendParagraph`/Push, `insertRunsAtCaret`/InsertContent,
    `insertRunAtChild`/live AddElement) gained control segments through this one function; no new native op.
    Shim: detached `ApiParagraph.AddTabStop`/`AddLineBreak` append `{tab:true}`/`{lineBreak:true}` parts; live
    forms issue one `writer.insertRunAt([index,null,[control]])`; both return `this` (upstream returns an
    `ApiRun` — MLR-53 divergence). `ApiRun.AddTabStop`/`AddLineBreak` return `true` and append **one trailing**
    control character after the run's text, covering mendeley's `CreateRun().AddText(n).AddTabStop()` +
    `AddElement`; a control in the middle of a run's text is not represented. Plain-text paragraphs keep the
    fast `writer.insertText` path. Rule **MLR-53**. `python3 tests/check_coverage.py` → `PASS; DONE=19
    MAPPED-LIMITED=96 TODO=2006` (only `M0027` `AddLineBreak` and `M0178` `AddTabStop` narrowed to
    `word`/`MAPPED-LIMITED`/MLR-53/`ApiParagraph`). `node tests/test_api_shim.js`/`test_runtime.js` and
    `bash scripts/run_stage_tests.sh` → PASS. Candidate `/tmp/ph-candidate-slice40.oxt` sha256
    `3dbadbef…`; `dist/` restored and re-verified at `73e56d7c…` (**not** promoted), nothing committed. Live
    PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.Ce1c`) and 25.2.3.2
    (`/tmp/ph-engine/runs/25.2.3.2.6sbi`): after `["ALPHA","BRAVOPASSED","entry1\t\ntail"]`, pushed code
    points include TAB 9 and LF 10, one `Plugin command #1` Undo restoring `["ALPHA","BRAVO"]`. Negative
    control `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.a1ew`) exits 1 with
    `command|error|para-tab-break|TypeError: not a function`; `test_para_style.py`
    (`/tmp/ph-engine/runs/25.8.7.3.UXlo`) and `test_paragraph_push.py`
    (`/tmp/ph-engine/runs/25.8.7.3.axpb`) regressions PASS. **Not claimed:** `SetTabs` (the tab-stop array),
    the `cell`/`pdf`/`slide` editors, and a control character inside a run's text.
    [Evidence](RESULTS.md#slice-40-apiparagraphaddtabstop--addlinebreak-2026-12-05).

78. **Done — slice 41: `ApiParaPr.SetTabs` / `ApiParagraph.SetTabs`, with `GetTabs`.** Added the paragraph
    tab-stop setter on the existing `applyParagraphProperties` owner (`src/api_bridge.cxx:973-1024`) and its
    read-back on `getParaPropsJson` (`:1083-1108`). The API accepts twips and four alignment names; Writer's
    `ParaTabStops` stores **1/100 mm**, measured as `4320 -> 7620`, `7200 -> 12700`
    (`round(twips*2540/1440)`), with `DecimalChar`/`FillChar` left at `0`. JSON `null` clears; malformed
    shapes, positions, or names are refused. The shim (`extension/js/api_shim.js:608-662`) preserves upstream's
    unequal-array `false` with zero native calls, throws `TypeError` for invalid elements before writing,
    carries detached stops in `paraProps`, emits one `writer.setParaProps` live, and implements `GetTabs` as
    `[{Pos:<twips>,Val}]` (`[]` when unset). Bare `ApiParaPr.SetTabs` returns `true`;
    `ApiParagraph.SetTabs` returns the paragraph (MLR-54). Rule **MLR-54**; rows `M0370` and `M1621` narrowed
    to `word`/`MAPPED-LIMITED`. Live PASS on 25.8.7.3 (`/tmp/ph-engine/runs/25.8.7.3.0NaZ`) and 25.2.3.2
    (`/tmp/ph-engine/runs/25.2.3.2.q4N6`): text
    `["ALPHA","BRAVOPASSED","\tBibliography\nentry"]`, `ParaTabStops` positions `[7620,12700]`, alignments
    `["CENTER","RIGHT"]`, one `Plugin command #1` Undo restoring `["ALPHA","BRAVO"]`. Negative control
    `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.544A`) exits 1 with
    `command|error|para-tabs|TypeError: not a function`; `para_tab_break`
    (`/tmp/ph-engine/runs/25.8.7.3.U0CB`) and `para_style` (`/tmp/ph-engine/runs/25.8.7.3.9zW2`) regressions
    PASS. `check_coverage` → `DONE=19 MAPPED-LIMITED=98 TODO=2004`; shim/runtime/consolidated stage gates
    PASS. Candidate `/tmp/ph-candidate-slice41.oxt` sha256 `5cf10c13…`; `dist/` re-verified at `73e56d7c…`
    (**not** promoted), nothing committed. **Deviation:** the fixture uses `Push` rather than the brief's
    `InsertContent`, because this host's `InsertContent` is inline-only and carries no paragraph properties.
    **Not claimed:** `num`/`clear`/`bar`, tab leader or `DecimalChar`/`FillChar`, and the
    `cell`/`pdf`/`slide` editors.
    [Evidence](RESULTS.md#slice-41-apiparaprsettabs--apiparagraphsettabs-2026-12-05).

79. **Done — slice 42: `ApiDocument.InsertContent` carries a detached paragraph's properties.** Closed the gap
    that item 78 flagged: `InsertContent` now forwards the detached paragraph's `paraProps` and paragraph-wide
    `charProps` to the single `writer.insertRuns` owner (`src/api_bridge.cxx`), which inserts the runs and then
    applies them via the existing `applyParagraphProperties` / `applyTextPropertySet` owners — no new op or
    object model. So easybib's real `doc.InsertContent([oParagraph])` (`easybib.js:242`) keeps its
    `SetTabs` stops. The shim (`extension/js/api_shim.js`) keeps the single-string fast path when a paragraph
    has neither property set, so every pre-existing `InsertContent` call shape is unchanged. Rule **MLR-55**;
    row `M0361` narrowed to `word`/`MAPPED-LIMITED`/MLR-55. Live PASS on 25.8.7.3
    (`/tmp/ph-engine/runs/25.8.7.3.WPvn`) and 25.2.3.2 (`/tmp/ph-engine/runs/25.2.3.2.qAZo`) with a collapsed
    caret inside `ALPHA`: the caret paragraph reads `"ALPHA\tBibliography\nentry"` with `ParaTabStops`
    `[7620,12700]` `["CENTER","RIGHT"]`, still two paragraphs, one `Plugin command #1` Undo restoring
    `["ALPHA","BRAVO"]`. Negative control `73e56d7c…` (`/tmp/ph-engine/runs/25.8.7.3.K2LW`) exits 1 with
    `command|error|insert-content-props|TypeError: not a function`. Regressions PASS (`para_tabs`
    `/tmp/ph-engine/runs/25.8.7.3.G43C`, `text_runs` `.kG8n`, `inline_insert` `.nein`, `selected_content`
    `.5jyB`, `para_tab_break` `.3wjj`). `check_coverage` → `DONE=19 MAPPED-LIMITED=98 TODO=2004`;
    shim/runtime/consolidated stage gates PASS. Candidate `/tmp/ph-candidate-slice42.oxt` sha256
    `815e9d41…`; `dist/` re-verified at `73e56d7c…` (**not** promoted), nothing committed. **Deviation
    (MLR-55):** insertion still lands in the *current* paragraph at the caret (selection replaced, as before)
    rather than splitting a brand-new block, so a caret inside a paragraph keeps its text and appends the
    inserted runs. **Not claimed:** a true block insert; tables/SDT content; the `cell`/`pdf`/`slide` editors.
    easybib's **Writer tab-stop/line-break path** is now exercised end to end in `tests/test_exec_command.py`
    (slice 43), but the full easybib plugin still calls the out-of-scope drawing cluster, and the rest of the
    marketplace matrix is unmeasured.

80. **Done — slice 43: `Asc.plugin.executeCommand("command", script)` runs a raw Document Builder script.** Closed
    the last silent drop between easybib's call and the document: `executeCommand("command", ...)` now sends a
    `{type:"command", script, scope}` message (`extension/content/runtime.js`) that `src/protocol_adapter.cxx`
    gates on **`document.edit`** and runs through the existing `CommandEngine` in **statement mode**
    (`run(..., statement=true)` wraps the raw statement list in an implicit function body) — no new op or object
    model — as one Undo with rollback. Rule **MLR-56** (page-runtime channel, so **no coverage-CSV row**). Two
    native fixes the easybib shape exposed are locked by new gates: `insertSegmentsAt` replaces a live selection
    before pass 1 (no interleaving) and `insertRunsAtCaret` selects the whole paragraph span. Live PASS on
    25.8.7.3 (`tests/test_exec_command.py`: `"ALPHA\tBibliography\nentry"`, `ParaTabStops` `[7620,12700]`
    `["CENTER","RIGHT"]`, `BRAVOPASSED`, one `Plugin command #2` Undo restoring `["ALPHA","BRAVO"]`); negative
    control `73e56d7c…` exits 1 with `executeCommand script did not land`. New `tests/test_selection_insert.py`
    (selection-replacement) and `tests/test_word_ops.py` (`GetCurrentWord`/`ReplaceCurrentWord` by document
    effect; rows `M0645`/`M1102` narrowed to `word`/`MAPPED-LIMITED`/MLR-57/`n/a`).
    `tests/check_linux_runtime_hardening.py` now asserts the session-key invariant over all handlers instead of a magic count (it caught the
    new 4th handler). Regressions PASS (`para_tabs`, `insert_content_props`, `text_runs`, `inline_insert`,
    `selected_content`, `para_tab_break`); `check_coverage` → `DONE=19 MAPPED-LIMITED=100 TODO=2002`;
    shim/runtime/stage gates PASS. Candidate `/tmp/ph-candidate-slice43.oxt` sha256 `ddb3adbf…`; `dist/`
    re-verified at `73e56d7c…` (**not** promoted), nothing committed. **Not claimed:** drawing/slide cluster
    (easybib/pixabay still blocked at `CreateImage`/`AddDrawing`), 25.2.3.2 (not re-fetched this session), a
    marketplace-wide matrix.
    [Evidence](RESULTS.md#slice-43-ascpluginexecutecommandcommand-script-runs-a-raw-document-builder-script-2026-12-05).

81. **Done — slice 44: `ApiWorksheet.GetRangeByNumber` + `executeCommand("close", script)` runs the edit.** Closed
    both host-owned drops that blocked `num2word`/`fixer`/`symboltable`: `GetRangeByNumber(nRow, nCol)` now composes
    the A1 address from the existing `columnLetters` (zero-based indexes, MLR-58; `GetRow`/`GetCol` stay 1-based),
    and the `close` branch forwards its script on the `command` channel through `CommandEngine` statement mode and
    closes only after it settles. Live PASS on 25.8.7.3: active A1 → `B2="RBCELL"`, `B3="RBNEXT"`, `C2="RBCOL"`,
    `C3` untouched, one `Plugin command #2` Undo, one `undo()` restoring `b2-seed`/`b3-seed`/`c2-seed`/`c3-untouched`;
    negative control `73e56d7c…` exits 1 with `TypeError: not a function`. `check_coverage` →
    `DONE=19 MAPPED-LIMITED=101 TODO=2001`. Candidate `/tmp/ph-candidate-slice44.oxt` sha256 `2ddfcfc2…`; `dist/`
    re-verified at `73e56d7c…` (**not** promoted), nothing committed. **Corrected overclaim:** at slice-44 time `SetNumberFormat("@")`
    was refused (MLR-32), so `fixer` was not end-to-end; `symboltable` still needed `SetFontName` (slice 45) and
    `"@"` was added by slice 46 (MLR-60).
    [Evidence](RESULTS.md#slice-44-apiworksheetgetrangebynumber-and-a-close-script-2026-12-05).

82. **Done — slice 45: `ApiRange.SetFontName` for Calc cells.** Implements `SetFontName(font)` as a
    single-cell `CharFontName` write. **Corrected overclaim (2026-12-05):** this does **not** unblock Symbol
    Table's Insert button. At the pinned revision `symboltable.js` has two `createScript` call sites (double-click
    `:664` and Insert `:1195`) and **both are commented out**; the live double-click/Insert path calls
    `executeMethod("PasteHtml", …)` with a font span, initialization calls `executeMethod("GetFontList")`, and
    close sends `''`. The host refuses Calc `PasteHtml` (`src/document_bridge.cxx:473`, "PasteHtml is
    Writer-only"), so Symbol Table's real Calc path is blocked at `PasteHtml`, not at `SetFontName`. The
    `SetFontName` op is still correct and gated; only the "last missing member" attribution was wrong. `calc.setFontName` is a single-cell `CharFontName` write reusing the
    `SetNumberFormat` guards (MLR-59); no new op family. Live PASS on 25.8.7.3: active A1 → `B2="FONTCELL"` with
    `CharFontName="Liberation Mono"`, `C2` unchanged, one `Plugin command #2` Undo, one `undo()` restoring text **and**
    font; negative control `73e56d7c…` exits 1. `check_coverage` → `DONE=19 MAPPED-LIMITED=102 TODO=2000`. Candidate
    `/tmp/ph-candidate-slice45.oxt` sha256 `f1f3e176…`; `dist/` re-verified at `73e56d7c…` (**not** promoted), nothing
    committed. **Not claimed:** `fixer` still blocked on `SetNumberFormat("@")` (MLR-32); symboltable's full panel flow
    (icons/preview) is not exercised.
    [Evidence](RESULTS.md#slice-45-apirangesetfontname-for-calc-cells-2026-12-05).
83. **Done — slice 46: `ApiRange.SetNumberFormat("@")` text format, the last member `fixer` needs.** `fixer`'s
    currency script (`fixer.js:84-91`) applies `SetNumberFormat("@")` before each rate in one close script; the
    native op accepted only the seven date codes (MLR-32), so it threw and the whole command aborted.
    `calcNumberFormatCode` now also accepts `"@"` (stored verbatim) and still refuses every other code, now with
    `unsupported number format code` (MLR-60); no new op family. Live PASS on 25.8.7.3: active A1 with C2/C3 in
    General -> `B2/B3="EUR"/"USD"`, `C2/C3="1.2345"/"0.9876"` with `FormatString="@"`, `B2/B3` stay General, `D2`
    untouched, one `Plugin command #2` Undo, one `undo()` restoring all values+formats; negative control
    `73e56d7c...` exits 1. `check_coverage` -> `DONE=19 MAPPED-LIMITED=102 TODO=2000`; `calc-range-read` /
    `calc-range-by-number` "@ refusal" assertions were corrected to `"0.00"` and re-run live; 7 live regressions
    PASS. Candidate `/tmp/ph-candidate-slice46.oxt` sha256 `0dc35ac4...`; `dist/` re-verified at `73e56d7c...`
    (**not** promoted), nothing committed. **Not claimed:** fixer's network fetch and symboltable's full panel are
    not exercised end to end.
    [Evidence](RESULTS.md#slice-46-apirangesetnumberformat-text-format-for-calc-2026-12-05).
84. **Done — slice 47: `ApiRange.AddComment` / `ActiveCell.AddComment` for Calc (MLR-61).** `ActiveCell` now
    returns a real `ApiRange` (`GetClassType()`/`GetValue()`/`GetRow()`/`GetCol()`) and captures the command title;
    `ApiRange.prototype.AddComment(sText, sAuthor)` is text-first with the optional author, anchors a multi-cell
    range on its top-left cell, refuses an explicit non-empty author with `TypeError` before any edit (LibreOffice
    exposes note authors read-only), and returns `null` (upstream's empty-text contract; no `ApiComment` object
    yet). The native `calc.addComment` re-anchors to the top-left cell and now allows an empty command title; the
    protocol adapter sends the denial reply for a raw `command` so a rejected script's promise settles. Live PASS
    on 25.8.7.3: D4 and B2 notes with the exact texts, E4 neighbour and D4 formula intact, one `Plugin command #1`
    Undo, one `undo()` restoring the note map; duplicate/empty/explicit-author refusals asserted. Negative control
    `73e56d7c…` exits 1 (`TypeError: not a function`). `check_coverage` → `DONE=19 MAPPED-LIMITED=103 TODO=1999`.
    Candidate `/tmp/ph-candidate-slice47.oxt` sha256 `7958ee61…`; `dist/` re-verified at `73e56d7c…` (**not**
    promoted), nothing committed. **Not claimed:** `word`/`slide` editors keep `M0066` TODO; explicit note author;
    a plugin that reads the returned `ApiComment`; no marketplace plugin end to end.
    [Evidence](RESULTS.md#slice-47-apirangeaddcomment--activecelladdcomment-for-calc-2026-12-05).

85. **Done — slice 48: a denied close-script still hides the plugin panel (MLR-62).** `num2word`/`fixer` build
    their edit into `executeCommand("close", script)`. Under a narrowed grant the raw `command` used to be
    refused with **no** reply, so the page promise never settled, the deferred `{type:"close"}` never ran, and the
    window stayed open with a leaked request. Slice 47's `src/protocol_adapter.cxx` reply fixes it; this slice
    proves it standalone. Live PASS on 25.8.7.3 (empty `hostPermissions`, hooks off):
    `protocol|denied|calc-denied-close|command|needs document.edit` then `protocol|close|…` in the same
    millisecond, A1 empty, no Undo action; exit 0. Negative control `73e56d7c…` exits 1 (never logs the
    `denied|…|command` line). Gate `tests/test_calc_denied_close.py` + `tests/plugins/calc-denied-close/`.
    **Not claimed:** granting the permission; `panel|disposed` is not the hide oracle (`setVisible(false)` keeps
    the panel, only `protocol|close` is observable — same as `tests/test_close_window.py`); no marketplace plugin
    end to end.
    [Evidence](RESULTS.md#slice-48-a-denied-close-script-still-hides-the-plugin-panel-2026-12-05).

86. **Done — slice 49: honour `initDataType` on the handshake so `num2word` spells the selected cell (MLR-63).**
    Upstream (`/tmp/sdkjs-src/common/plugins.js:1298-1311`) sets the `init` payload from the variation's
    `initDataType`: `"text"` -> the selected text, `"html"` -> selected HTML, `"none"`/empty -> `""`. The host
    hardcoded `init.data = ""` (`src/protocol_adapter.cxx:225`), so the pinned `num2word` plugin
    (`config.json:18` `initDataType:"text"`, `EditorsSupport:["cell"]`) always received `""`, hit its `num==0`
    branch (`num2word.js:45`) and wrote `"zero"` to `B3` (A1 active: `GetRangeByNumber(row+1,col)` = B3,
    confirmed against `tests/test_calc_range_by_number.py`). **Fix:** carry `initDataType` on `PluginConfig`
    (read from the first variation in `loadPluginConfig`), and in `handleReady` send the selection text through
    the already-live `callDocumentMethod(sessionKey,"GetSelectedText","[]")` reader **only** when
    `initDataType=="text"` and `hasPermission(pluginId,"document.read")` (no new read surface, no polling; a
    plugin without read must not receive document text). Every other value keeps the current `""`. Any exception
    falls back to `""` and the handshake proceeds. **Not claimed:** `"html"` init (needs a selected-HTML reader;
    `symboltable` also needs Calc `PasteHtml`, still refused — unchanged `""`); `initOnSelectionChanged` re-fire.
    **Evidence (25.8.7.3, hooks off).** Candidate `/tmp/ph-candidate-slice49-50.oxt` sha256 `d7dfb124…`: gate
    `tests/test_init_data_text.py` `PASS` (A1="12" selected -> B3 `twelve`, A1/B1 intact, exactly one
    `Plugin command #1` Undo, undo restores seed; port 2701 + regression port 2718 both pass). Single-variable
    differential control `tests/test_init_data_none.py` on the same candidate: `initDataType:"none"` -> B3 `zero`,
    one Undo, `PASS` (port 2720) — the text result is selection-driven, not an unconditional write. Promoted guard
    `73e56d7c…` fails the text gate (B3 stays `seed`; its older runtime never routes a raw `command`, so it writes
    nothing at all — see [RESULTS](RESULTS.md#slice-49-initdatatype-on-the-handshake-2026-12-05) for the corrected
    control). `node tests/test_api_shim.js`, `node tests/test_runtime.js`, `python3 tests/check_coverage.py`,
    `bash scripts/run_stage_tests.sh` all PASS.

87. **Done — slice 50: Writer `ApiTextRange.SetColor(r,g,b[,isAuto])` reusing the existing text-property owner (MLR-64).**
    `example_search_and_change_text_background_color` (Format > Color) calls
    `Api.GetDocument().GetRangeBySelect().SetColor(r,g,b,isAuto)` / `SetColor(null,null,null,true)`
    (`scripts/code.js:44-47,74-76`). `ApiTextRange` (`extension/js/api_shim.js:1468-1492`) had no `SetColor`, so the
    click threw and nothing was coloured. **Fix:** `ApiTextRange.prototype.SetColor` validates through the single owner
    `ApiTextPr.prototype.SetColor` (already the 0..255 / auto / ApiColor validator, `api_shim.js:1237-1270`) and then
    `call("writer.setTextPr",[{color:...}])` — the same native writer that `SetTextPr` already uses
    (`api_bridge.cxx:2129`, `applyTextPropertySet` maps `[r,g,b]`/null to `CharColor`). Pure-JS shim method: **no native
    change, no new op**. **Not claimed:** `Search()`-based "Color all" (`M0208` still TODO, separate slice); the shim's
    `ApiTextRange` remains selection-only. **Evidence (25.8.7.3, hooks off).** Same candidate sha256 `d7dfb124…`:
    `tests/test_writer_range_color.py` `PASS` (body `AAA BBB`, `AAA` selected -> `CharColor` exactly `0xEE3322`
    (15545122), ` BBB` not red, body text unchanged, exactly one Undo removes the colour; port 2703). Promoted guard
    `73e56d7c…` fails the same gate: `command|error|writer-range-color|TypeError: not a function`, `EXIT=1` (port 2704).
    Unit assertions for `SetColor` (forward triple, reset `null`, RangeError on 256/-1/1.5/"1", no native call on
    refusal) pass in `node tests/test_api_shim.js`.

88. **Done — slice 51: Writer inline image insertion (`Api.CreateImage` + `ApiParagraph.AddDrawing` +
    `InsertContent`).** Pinned caller `archive/adobephotoeditor/scripts/photoeditor.js:113-127` (word branch):
    `Api.CreateImage(sUrl, nEmuWidth, nEmuHeight)` → `oParagraph.AddDrawing(oImage)` → `InsertContent([oParagraph])`.
    Inserted one inline `TextContentAnchorType.AS_CHARACTER` `TextGraphicObject` at the caret, sized `EMU/360`
    (1/100 mm). `CreateImage` returns an `ApiImage`; `AddDrawing` appends `{image:{src,widthEmu,heightEmu}}` to the
    existing paragraph-segment list, so this extends the `InsertContent`/`insertSegmentsAt` owner — **no new native
    op, no `ApiDrawing`/shape/chart model.** `data:` URLs are decoded in-process (base64) and fed through
    `SequenceInputStream` + `GraphicProvider`; `data:` URLs are **not** accepted by `GraphicProvider.queryGraphic`
    directly (measured: returns falsy / leaves a placeholder), so the host must decode. Two factories measured:
    `GraphicProvider` + `SequenceInputStream` come from the **component context** service manager, `TextGraphicObject`
    from the **document's** `XMultiServiceFactory` (the context factory answers an empty reference). Sizing `Width`/
    `Height` **before** insert gives exactly **one** Undo (`Insert Drawing object`); setting them after insert adds a
    second (`Change style: Image1`). An inline image occupies 0 string characters but 1 cursor step.
    **Live gate (25.8.7.3, hooks off).** Body `HEADTAIL`, caret after `HEAD`; `tests/plugins/writer-image-insert`
    calls `CreateImage(src, 914400, 914400)` (96 px → `Width=Height=2540`). UNO observed
    `graphic=["AS_CHARACTER",2540,2540]`, portions `Text("HEAD")/Frame("")/Text("TAIL")`, body unchanged,
    `undoTitles=1`; one Undo → count 0 and text intact. `writer_image_insert: PASS`, `EXIT=0` (port 2724), candidate
    `/tmp/ph-candidate-slice51.oxt` sha256 `d242b12a…`. **Negative control:** promoted guard `73e56d7c…` exits 1
    (`command|error|writer-image-insert|TypeError: not a function`, port 2725). **Regression battery:** 8/8 PASS
    (`get-selected-text`, `text-pr-range`, `calc-range-by-number`, `calc-add-comment`, `calc-denied-close`,
    `undo-redo`, `close-window`, `init-data-text`; ports 2731-2738, `FAILURES=0`). `check_coverage` →
    `DONE=19 MAPPED-LIMITED=105 TODO=1997`. `dist/` re-verified at `73e56d7c…` (**not** promoted); nothing committed.
    **Not claimed:** Calc `cell`/`slide` image paths, `CreateShape`, `ReplaceCurrentImage`, `AddObject` (OLE),
    rotation/crop/wrap anchoring, per-run image anchoring, and http(s) fetch policy (data: URL is the proven path).

89. **Done — slice 52: `ApiDocument.Search(sText, isMatchCase)` returns hit ranges; per-hit `SetColor`
    colours them in place (MLR-66) — REPAIRED after a critical review.** Pinned caller
    `example_search_and_change_text_background_color` Format>Color all (`scripts/code.js:57-70`):
    `var arrRanges = oDocument.Search(text, false); for (...) arrRanges[i].SetColor(r,g,b,false);`. MLR-64
    had left this exact gap open as `M0208 Search` "Color all, separate slice". `Search` returns ONE range
    handle per literal hit in document order; each handle exposes `GetText`/`SetTextPr`/`SetColor` through the
    **same** character-property owner as `ApiTextRange.SetColor` (`applyTextProperties`) — **no new
    text-property path and no `ApiRange` (Calc) model**. **The first implementation was wrong and was
    replaced** (review findings): it addressed hits by a bare index into the *most recent* search, so
    `Search("Alpha")[0]` saved and then `Search("beta")` coloured `beta`; it searched the whole document, so
    LO's `FindAny`→`InOther` fallback could colour a **header** under a body-only claim; and the 10 000-hit
    cap silently returned a partial result. **Now:** each search enumerates the document ONCE, keeps only
    hits whose owning `XText` is the **body**, appends them to one command-owned vector, and returns
    `{first,count,generation}` — so ids **never recycle** (a range saved before a later `Search` still names
    its own word), a handle from an earlier command is refused loudly, and the cap is a hard error. Colouring
    K hits costs one search plus K range writes, not K+1 enumerations. The setter requires an unlocked
    command Undo context before writing.
    **Measured UNO (25.8.7.3):** `XTextDocument` also implements `util.XSearchable`; a
    `SearchRegularExpression=false` + `SearchCaseSensitive` search returns three body `XTextRange`s in
    document order; `findFirst`/`findNext` return `XInterface` (need an explicit `UNO_QUERY`). A header
    probe (`/tmp/ph-hdrprobe2/root/probe.py`) seeded `Alpha in header` and found **four** hits — three in the
    body and one owned by the header — which is why the body filter is required.
    **Live gate (hooks off, candidate `/tmp/ph-candidate-slice52b.oxt` sha256 `766f41fa…`):**
    `tests/test_writer_search_color.py` + `tests/plugins/writer-search-color` seed the body AND a header with
    the token; the plugin asserts the search contract (3/2 hits, literal `"A.pha"` → 0, no-match → 0, order,
    saved-range identity) before colouring every hit. UNO compares the **full per-character colour vector**
    to the baseline: only the three body hits are `0xEE3322`, the gaps and the **header** stay at baseline,
    and one Undo restores the exact baseline vector — `writer_search_color: PASS`, `EXIT=0` (port 2770).
    **Negative control:** promoted guard `73e56d7c…` exits 1
    (`command|error|writer-search-color|TypeError: not a function`, port 2771). **Regression battery:** 10/10
    PASS, `FAILURES=0` (ports 2781-2790, including the two Writer gates). `check_coverage` →
    `DONE=19 MAPPED-LIMITED=106 TODO=1996`. `dist/` re-verified at `73e56d7c…` (**not** promoted); nothing
    committed. **Not claimed:** RegExp `sText`, single-paragraph/table receivers, overlapping hits, Unicode
    case folding beyond LO's descriptor, a search that outlives its `callCommand`, and any non-Writer editor.

90. **Done — slice 53: Writer text forms — `ApiDocument.InsertTextForm` + `ApiTextForm` + `ApiParagraph.GetRange`
    (MLR-67).** Pinned caller `converterToOform` `CreateFields` (`scripts/ToFormsConverter.js:404-414`): selects
    `ApiParagraph.GetRange(nStart,nEnd).Select()`, calls
    `InsertTextForm({placeholderFromSelection:false, keepSelectedTextInForm:false})`, then
    `oForm.SetPlaceholderText(str)` / `oForm.SetFormKey(str)`. The host had none of these, so the conversion
    click threw. **Fix:** a text form is an inline `com.sun.star.text.ContentControl` inserted over the live
    selection (`text.insertTextContent`). **Measured UNO (25.8.7.3):** a `PlaceholderDocPart` set over UNO on an
    *inserted* control persists on a detached control but reads back `""` once inserted (probes 6/7), so the
    placeholder is mapped to the **control's own visible text** + `ShowingPlaceHolder=true`; the form key is the
    control's `Tag`. `writer.insertTextForm` clears the covered text (`selection->setString("")`) when
    `keep==false`, refuses `placeholderFromSelection:true`, sets `PlainText=true`, and is tracked in a
    command-owned `g_textForms` vector addressed by `(id, generation)` (cleared in `beginUndoContext`/
    `endUndoContext`) exactly like slice 52's hit vector. New ops `writer.rangeSelect`/`writer.paragraphRangeText`
    address a range by paragraph index + UTF-16 offsets (no live range object). Shim gains `ApiParagraph.GetRange`
    → `ApiParagraphRange` (`GetText`/`Select`), `ApiTextForm` (`SetPlaceholderText`/`GetPlaceholderText`/
    `SetFormKey`/`GetFormKey`), `ApiDocument.InsertTextForm`. **One Undo** per command.
    **Live gate (hooks off, candidate `/tmp/ph-candidate-slice53c.oxt` sha256 `89cf3d39…`):**
    `tests/test_writer_text_form.py` + `tests/plugins/writer-text-form` seed `Hello {world} token here`; the
    plugin asserts the contract (GetRange text, refused `placeholderFromSelection:true`, class type `textForm`,
    placeholder/key set + readback, non-string key → `false`), then UNO observes exactly one content control
    with text `{world}`, `Tag=="WORLDKEY"`, `ShowingPlaceHolder=true`, `PlainText=true`, body unchanged, one Undo,
    and one Undo restores the seed and removes the control — `writer_text_form: PASS`, `EXIT=0` (port 2801).
    **Negative control:** promoted guard `73e56d7c…` exits 1
    (`command|error|writer-text-form|TypeError: not a function`, port 2802). **Regression battery:** 10/10 PASS,
    `FAILURES=0` (ports 2781-2790). `check_coverage` → `DONE=19 MAPPED-LIMITED=112 TODO=1991`. `dist/`
    re-verified at `73e56d7c…` (**not** promoted); nothing committed. **Not claimed:** the upstream form
    key-sharing/sync model (each control is independent), `GetFormKeysByRole` (M1497, still TODO),
    checkboxes/comboboxes/dropdowns/date forms, the `placeholderFromSelection:true` and
    `keepSelectedTextInForm:true` paths, and any non-Writer editor.

91. **Done — slice 54: hardening — `rangeSelect` resolves text, not cursor steps (MLR-68) + two slice-53
    correctness fixes + packing hygiene.** A retrospective challenge (sub-agents Ramanujan + Hilbert, 2026-12-05)
    measured three defects in slice 53's `writer.rangeSelect`: `goRight` takes a `sal_Int16`, so a 32-bit offset
    narrows silently (`goRight(70000)` moved 4464 and returned `true`); a surrogate pair is two UTF-16 units but
    one step; an inline `AS_CHARACTER` object is zero characters but one step. `GetText()` used plain
    `OUString::copy`, so `GetText()` and `Select()` disagreed. **Fix:** `writer.rangeSelect` now resolves both
    endpoints through the paragraph's text portions (Unicode **scalars**, `≤32767` step chunks, hard-fail on a
    `false` step), refuses a **split surrogate pair** in *both* `rangeSelect` and `paragraphRangeText` (so the two
    agree), refuses a range whose interior strictly contains an inline object, and verifies
    `cursor.getString() == text.copy(start,end)` **before** the view selection moves. **Second fix
    (slice-53 hole):** `insertTextForm` now refuses an out-of-body selection *before* deleting it — previously a
    header/table-cell selection was cleared then insertion failed, and a plugin that caught the error committed
    the deletion. **Third fix (slice-53 hole):** `textFormSetPlaceholder` uses `insertString(..., true)` — the
    second `SetPlaceholderText` now **replaces** the placeholder instead of concatenating (UNO
    `XSimpleText.insertString` contract; the old gate only proved an empty form). **Process fix:** `pack.sh`
    honours `PH_DIST_DIR`, so candidate builds go to a private directory and `dist/` is never transiently
    recreated during development. **Verification:** static gates PASS (`test_api_shim` with the new
    `GetRange`/`ApiTextForm` assertions the slice-53 report claimed but lacked, `check_coverage`
    `DONE=19 MAPPED-LIMITED=112 TODO=1991`, `git diff --check`, `run_stage_tests.sh`); hooks-off rebuild +
    private-dir pack; **live gate** on candidate `eaac4d29…` (`writer_text_form: PASS`, `EXIT=0`, port 2937;
    in-command astral/tab/40000-unit/`GetRange(1,3).Select()` assertions and the UNO view cursor reading back
    exactly the emoji); **negative control** on promoted guard `73e56d7c…` exits 1 (`TypeError: not a function`,
    port 2940); **regression battery** 11 tests (adds the previously omitted `writer-search-color` owner) —
    10/11 first run with one harness-side `traceback` crash, `get-selected-text` **PASS on isolated re-run**
    (port 2952), so effective 11/11. `dist/` re-verified at `73e56d7c…` (**not** promoted); nothing committed.

92. **Done — slice 55: content-control read + navigation (`GetAllContentControls`, `GetCurrentContentControl`,
    `SelectContentControl`, `MoveCursorToContentControl`) with a host-owned token identity (MLR-69).** The pinned
    `example_work_with_content_controls_*` plugins use the **legacy** dispatch (`onMethodReturn` +
    `Asc.plugin.info.methodName`) and an opaque `InternalId`, which LO 25.8 does not provide (`Id` repeats;
    indexes shift on edit). **Mapping:** a document-scoped, weak-reference token registry emits `cc<N>`;
    enumeration goes through `XContentControlsSupplier` so **table-cell** controls are included; select/move address
    the control's **inner `XText`** story with two **distinct** cursors (the anchor endpoints are boundary points
    outside the inner story, so a select-through-anchor left a collapsed caret and the paste wrote *before* the
    control). `extension/content/runtime.js` gained the legacy `onMethodReturn` dispatch (explicit callback still
    wins). **Verification:** static gates PASS (`test_runtime`, `test_api_shim`, `check_coverage` now
    `DONE=25 MAPPED-LIMITED=112 TODO=1986`, `git diff --check`); hooks-off rebuild + private-dir pack; **live gate**
    on candidate `b8ee429…` (`writer_content_controls: PASS`, `EXIT=0`, port 2905 — body controls
    `["REPLACED","SECONDSECOND-CONTROL"]`, cell control untouched, exactly 2 Undo); **negative control** on
    promoted guard `73e56d7c…` fails (`method not supported: GetAllContentControls`, port 2903); regression battery
    on `slice55b` 3/3 PASS (ports 2991-2993: `writer-search-color`, `writer-text-form`, `get-selected-text`);
    `dist/` re-verified at `73e56d7c…` (**not** promoted); nothing committed. **Deliberately not covered:** nested
    controls, cross-control selections, stale-select-then-unawaited-paste guard, and supplier enumeration cost on
    large control counts (analytic `O(C^2 log C)`, unmeasured).

93. **Done — slice 55 correction: content-control navigation is edit-gated, not read-gated (permission review).** The
    first cut allowed `SelectContentControl` / `MoveCursorToContentControl` under `document.read`. Two independent
    reviews found that unsafe against ADR-002: both move the live Writer caret, and leaving a table cell with pending
    number recognition can apply the cell format, append Undo and set modified with no user input (LO 25.8.7.3
    `crsrsh`→`trvltbl`→`ndtbl`); the fixture's zero Undo only reflects a state it never exercises. **Fix:** removed
    both from `isReadOnlyMethod` (they now need `document.edit`); pure readers stay read-gated; ADR-002 + MLR-69
    corrected (zero-Undo is fixture-scoped; only `Select` uses two inner cursors). The `protocol|denied` line now
    appends the method name for `executeMethod` (raw `callCommand`/`command` unchanged) so denials are auditable per
    method. **Verification:** static PASS (`test_runtime`, `test_api_shim`, `check_coverage` DONE=25 ML=112 TODO=1986,
    `git diff --check`); hooks-off rebuild + `PH_DIST_DIR=/tmp/ph-dist-56b` pack → candidate `8ee50e7b…` on LO 25.8.7.3.
    Live gates PASS: `writer_cc_readonly` (port 2912: three gated denials with args `["cc1",true]`/`["cc1"]`/
    `["current=cc1"]`, text unchanged, Undo empty), `writer_content_controls` (port 2913:
    `undoTitles:["Insert $1","Insert $1"]`), negative control on guard `73e56d7c…` (port 2914: `EXIT=1`, old
    denial shape). Hooks build `7d4532f6…` passes `test_stage12` hello-deny + hello-readonly (ported 2915). `dist/`
    re-verified `73e56d7c…` (**not** promoted); nothing committed. **Deliberate deviation from ONLYOFFICE:** a read
    grant cannot move the live selection here.

94. **Done — slice 56: refuse commands without rollback; guard stale paragraph writes; fix live image targeting.**
    `CommandEngine::run` rejects before evaluating the plugin script when `beginUndoContext()` fails (the document
    undo manager is locked or absent); Calc `PasteText` refuses before writing. A successful live
    `ApiParagraph.Delete()` advances a shim `writerEpoch`; an older handle's `Delete()` returns `false` and guarded
    writes such as `AddText` throw. Live `AddDrawing` uses `writer.insertRunAt(index, null, [{image}])` on the
    receiver, not the caret. **Verification:** `tests/test_command_rollback.py` +
    `tests/plugins/command-rollback-refused` PASS on `bdfffef7…` (port 2920): locked → `command|rejected`; unlocked
    negative control → `command|error` after rollback; both left the Writer body unchanged with no Undo titles.
    Regression controls on the same candidate: `paragraph_delete` (2921), `paragraph_index_insert` (2922),
    `writer_image_insert` (2923), `undo_redo` (2924), `search_replace_live` (2925), `paste_text` (2926) all PASS.
    `test_api_shim`, `test_runtime`, `check_coverage` and `git diff --check` passed. Paragraph-handle and drawing
    dispatch have shim-unit proof, not a new live document gate. No new API row; `dist/` not promoted.

95. **Done — slice 57: audit-driven paragraph-identity hardening + truthful coverage count.** Two audits read the
    whole shim and the records. Fixes in `extension/js/api_shim.js`: (a) `AddDrawing` no longer marks the image used
    before a refusal — `_added` is set only after a detached append or a successful native insert, so a native
    `false` leaves the image retryable; (b) `GetElement` requires a non-negative integer (fractional index was
    truncated and edited a neighbour); (c) `ApiParagraph.Select()` is generation-guarded and `GetRange` carries the
    epoch into `ApiParagraphRange.Select`; (d) `AddText` coerces before the freshness check. **Coverage truth:**
    `M0789`/`M0958` claimed non-existent SDK receivers (the plugin transport is `M2091`/`M2093`) and are restored to
    `method … TODO`; the gate now reports **`DONE=23 MAPPED-LIMITED=112 TODO=1988`**. ADR-003 MLR-45 states the
    generation guard and its boundary (a structural edit outside a same-realm shim `Delete` — CR text, a joining
    `InsertContent`/`InsertTextForm`, host Undo, another plugin — does not advance the counter); MLR-65 separates the
    live-proven detached image path from the unit-proven live-receiver path. **Verification:** `test_api_shim` PASS
    (refused-drawing retry, stale `Select`, stale range `Select`, fractional/negative/non-numeric `GetElement`),
    `test_runtime` PASS, `check_coverage` PASS, `git diff --check` exit 0. **Not claimed:** no live Writer gate for
    the live-receiver `AddDrawing` anchor, stale selection/range, or external structural edits; those are shim-unit /
    source-level. Open follow-ups (candidates): retire outstanding handles at `command` entry using the existing
    generation pattern (cross-command / rollback safety); live Writer gate for receiver `AddDrawing`; Writer Text
    Highlighter (`GetCore`/`SetLanguage`/`GetLanguage`/`SetHighlight`). **Live re-validation:** hooks-off rebuild
    (native `.so` unchanged; all slice-57 edits are in the shim) + `PH_DIST_DIR=/tmp/ph-dist-58` pack → candidate
    `ac9838c6…`; `command_rollback` (2930), `paragraph_delete` (2931), `paragraph_index_insert` (2932),
    `writer_image_insert` (2933), `undo_redo` (2934), `search_replace_live` (2935), `paste_text` (2936) all PASS,
    `EXIT=0`. `dist/` remains `73e56d7c…`, not promoted; nothing committed.

96. **Done — slice 58: Writer paragraph handles are generation-guarded across `callCommand` boundaries.**
    Slice-56/57 advanced `writerEpoch` only on a successful in-command `Delete()`, but the QuickJS realm is cached per
    session (`src/command_engine.cxx:128`), so a handle saved in command A stayed valid in command B and could edit
    whatever paragraph now owned the old ordinal after a host Undo/Redo, another plugin's edit, or a joining insert.
    `extension/js/api_shim.js` now returns a **private rotator** (`advanceWriterEpoch`); `CommandEngine::run` retains it
    in `Engine::rotateWriterEpoch` and calls it once at every command entry, fail-closed (missing/non-callable/throwing
    → `CommandRejected`). Intra-command bumps stay post-success only (refused calls do not bump). `AddText` (paragraph
    and run) strips `\r` like upstream `CRun.AddText`. **Verification:** new `tests/plugins/writer-command-handles` +
    `tests/test_writer_command_handles.py`; hooks-off pack → `91d134f3…`; guarded build PASS (port 21024) with body
    `ALPHA / BRAVOPASSED / CHARLIE`, stale `Delete()===false`, stale `AddText`/`Select` throwing `/stale/`, one Undo
    restores the seed and the host Undo is consumed; red control `ac9838c6…` (port 20933) FAILs with
    `a handle from an earlier command must answer false, not delete the paragraph now at its ordinal` (stale `Delete`
    returned `true`). Regression battery on `91d134f3…`: `paragraph_delete`, `writer_image_insert`, `undo_redo`,
    `search_replace_live`, `paste_text`, `writer_text_form` PASS; `command_rollback` PASS twice on clean reruns but
    failed once in the batched loop with an undo-history-busy rejection and no test assertion (recorded as an
    unexplained intermittent, not a stable pass). `test_api_shim`, `test_runtime`, `check_coverage`
    (`DONE=23 MAPPED-LIMITED=112 TODO=1988`), `git diff --check` PASS. **Not claimed:** no native structural stamp —
    structural changes inside a *same* command that the conservative bumps miss are still untracked, and raw
    `__ph_call` callers bypass the shim. Text Highlighter deferred to slice 59. `dist/` remains `73e56d7c…`, not
    promoted; nothing committed.

97. **Done — slice 59: pinned ONLYOFFICE Text Highlighter — `CharHighlight`, document-language Core, one command-owned Undo (MLR-70).**
    The pinned Apply could not start: `GetCore`, `SetLanguage`, `GetLanguage`, `SetHighlight` were all absent, and LO
    25.8 records **zero** Undo titles for a metadata-only language write (measured probe), so a plugin's one
    `executeMethod("Undo")` would leave the language changed. Three proposals were consolidated into one slice.
    Shim: `ApiTextPr.SetHighlight` (16-name palette → `0xRRGGBB`, `"none"`/`-1` clears, case-insensitive, unknown
    name keeps the prior value like upstream, non-string throws) and `ApiCore`/`ApiDocument.GetCore` with
    `SetLanguage`/`GetLanguage`. Native: a `highlight` branch writing **`CharHighlight`** (not `CharColor`/
    `CharBackColor`); `writer.getCoreLanguage`/`setCoreLanguage` over
    `XDocumentPropertiesSupplier→XDocumentProperties.Language`, Writer-only, equal-locale no-op, `requireCommandUndo`
    before the write with restore-on-failure; `LanguageUndoAction` (weak model ref, whole-`Locale`, `UndoFailedException`
    on a disposed target) registered in the open command; `parseLanguageTag` accepts `lang[-REGION]` only and refuses
    script/variant rather than truncating. **Verification:** new `tests/plugins/writer-text-highlighter` +
    `tests/test_writer_text_highlighter.py`. **An Astra-xhigh challenger then found four real defects, all fixed and
    re-measured:** `SetHighlight` threw on a non-string/missing argument where upstream returns `this` (rule 9); the
    JS tag regex accepted tags the native parser refuses (`zh-Hant`, `es-419`, …) — now exactly
    `^[A-Za-z]{2,3}(-[A-Za-z]{2})?$`; `GetLanguage` reported `"qlt"` instead of the stored BCP-47 tag in
    `Locale.Variant`; and the Writer scope check was a Calc-only exclusion rather than a positive `XTextDocument`
    test. The gate also seeds a pre-existing highlight on the untouched gap and re-reads the header *after* Apply.
    Corrected candidate `4e21299d…` (`.so` 2,347,760 bytes) PASS (port 21100) with `yellowCount=15`, `lang=fr-FR`,
    `undoTitles=1`, full per-character `CharHighlight` vector = baseline except the 3 body hits,
    shading/foreground/post-Apply header untouched, one Undo restoring `en-US` + baseline vector, Redo replaying
    both; red control `73e56d7c…` (promoted `dist/`, port 21101) FAILs with `TypeError: not a function`, metadata
    `en-US`. *(An earlier draft named `91d134f3…` as this red control; that was slice 58's, corrected here.)*
    Regressions PASS: `writer_search_color`, `get_document_lang`, `paragraph_delete`,
    `text_pr_range`, `command_rollback`. A second gate `tests/test_writer_core_language.py` (+
    `tests/plugins/writer-core-language`) isolates the metadata claims the combined gate cannot: two chained
    commands prove an equal-language `SetLanguage("en-US")` and a refused `SetLanguage("zh-Hant")` each leave **no**
    Undo entry, while a real `SetLanguage("de-DE")` writes metadata and creates exactly one entry
    (`Plugin command #2`); one Undo restores `en-US` (PASS ports 21401/21402; the promoted `73e56d7c…` FAILs the
    same gate with `TypeError: not a function`, port 21403). Static: `test_api_shim`, `test_runtime`, `check_coverage`
    (`DONE=23 MAPPED-LIMITED=116 TODO=1984`), `git diff --check` PASS. **Not claimed:** no shipped-panel AT-SPI
    click-through (the fixture mirrors the plugin's receiver sequence); `GetHighlight` (`M0651`) stays TODO;
    save/reopen `dc:language` persistence unmeasured; Calc/PDF/Impress not covered. `dist/` remains `73e56d7c…`, not
    promoted; nothing committed.

98. **Done — slice 60: Calc `ApiRange.GetFormula` — the pinned Serbian Text Converter keeps a formula a formula (MLR-71).**
    The pinned **Serbian Text Converter** (marketplace commit `82f3349…`, fetched unmodified to `/tmp/pinned-plugins/`)
    is the first real plugin whose **cell** path reads `ApiRange.GetFormula` (`code.js:339`, inside `ForEach`). Upstream
    reads `GetFormula()`/`GetValue()` per cell, skips a cell whose formula starts with `=`, then `SetValue`s the rest;
    with no `GetFormula` the plugin caught the `TypeError`, substituted `""`, and **flattened** a formula cell to its
    text — a silent data-loss path. Shim: `ApiRange.GetFormula()` (no args, one `calc.getFormula` call; the native
    read already carries upstream's `GetValue2` fallback). Native: `calc.getFormula` after `calc.getRange` —
    `rangeOf` + `checkedRangeSize`, a **multi-cell** rectangle refused loudly (`getFormula requires a single cell`),
    type-aware: FORMULA → `XCell.getFormula()` (matrix `{…}` normalised so it starts with `=`), non-formula → the raw
    `getDataArray` value via `jsonFromAny` (no format, no apostrophe escape, JS type preserved). **Correction:** the
    first cut used `XCell.getFormula()` for all cells and wrongly called it upstream's `GetValue2` fallback; measured,
    that escaped `"007"`→`"'007"`/`"'007"`→`"''007"`, gave `1E+020` for `1e20`, and returned matrix `"{=A3*2}"`.
    Reached through `callCommand`, so it needs `document.edit` too (`src/protocol_adapter.cxx:128–132`), not
    `document.read` alone. All strings cross JSON via `utf8FromOUString()` (owner fix in `src/utf8.hxx`; the old
    `toUtf8().getStr()` truncated at an embedded NUL in 15 sites). Calc only. Corrected build `c11a81b3…`
    (`/tmp/ph-dist-60d/`, `.so` 2,348,224 bytes). Red control reproduced first: fixture
    `tests/plugins/calc-formula-read` on `4e21299d…` (port 21502) flattens C2 to TEXT `Žena`. Green: `957d370e…`
    (`.so` 2,348,000 bytes, port 21510) keeps C2 a FORMULA `="Жена"`, B2 converts, D2/E2 untouched, one Undo.
    Regression battery on `957d370e…` (21601–21607): `writer_search_color`, `get_document_lang`, `paragraph_delete`,
    `text_pr_range`, `command_rollback`, `calc_range_read`, `calc_active_cell` — all PASS (re-run on corrected
    `c11a81b3…`, ports 21661–21667). **Physical gate (decisive):**
    new `tests/test_upstream_serbian_converter.py` drives the **unmodified** pinned plugin's enabled *Convert to Latin*
    button by an AT-SPI/`xdotool` pointer click (`/usr/bin/python3.11` has `pyatspi`; the office interpreter does not),
    asserts the document (B2→`Žena`, C2 a FORMULA `="Жена"`, D2/E2 untouched, one Undo, Undo restores B2, Redo
    reconverts, with the AT-SPI path asserted as `frame:'Plugin Host' > document web:'Serbian text converter' >
    push button:'Convert to Latin'` and full before/after/undo/redo snapshot equality) — PASS `EXIT=0` on corrected
    `c11a81b3…` (port 21651) and **FAIL** on `4e21299d…` (port 21623) flattening C2.
    Static: `test_api_shim`, `test_runtime`, `check_coverage` (`DONE=23 MAPPED-LIMITED=117 TODO=1983`), `git diff
    --check` PASS. Coverage: `M0650 GetFormula → MAPPED-LIMITED, MLR-71`, rule text in ADR-003,
    `SCOPED_MLRS["MLR-71"]={"cell"}`. **Not claimed:** multi-cell `GetFormula` (refused); formula-dialect
    equivalence (host returns LO's stored spelling); Writer/Impress/PDF `GetFormula`; the plugin's Writer path; wider
    marketplace compatibility. `dist/` remains `73e56d7c…`, not promoted; nothing committed.

99. **Done — slice 61: Writer floating image — `ApiImage.SetWrappingStyle("inFront")` for the pinned OnlyDraw stamp (MLR-72).**
    The pinned **OnlyDraw** (`onlyoffice.github.io` @ `82f3349…`, `content/onlydraw/scripts/code.js:862,914,968`) inserts a
    40x40 mm stamp with `Api.CreateImage(...)` → `SetWrappingStyle("inFront")` → `AddDrawing` → `InsertContent`.
    `CreateImage`/`AddDrawing`/`InsertContent` were already MAPPED-LIMITED (MLR-65); **`SetWrappingStyle` was the only
    missing member**, and without it the pinned plugin threw `TypeError: not a function` and inserted nothing.
    Shim: `ApiImage.prototype.SetWrappingStyle(sType)` returns a **boolean** (upstream contract), accepts only `"inline"`
    and `"inFront"`, returns `false` with **no mutation** for every other upstream string (`square`/`tight`/`through`/
    `topAndBottom`/`behind`, which have no measured mapping) and throws on a non-string; the value rides an **optional**
    `wrapping` key on the existing image segment, so an image that never calls it is byte-identical to before. Native:
    `insertImageAt(..., wrapping)` and a validation point in `insertSegmentsAt` that refuses an unknown value before any
    edit. **Correction (measured, not inferred):** the first cut mapped `inFront` to `AT_PARAGRAPH` + `WrapTextMode_NONE`
    by reasoning from ONLYOFFICE's `WRAPPING_TYPE_NONE`. A synthetic DOCX oracle (`<wp:wrapNone/> behindDoc="0"`, LO's
    own "In Front of Text") read back through UNO on 25.8.7.3 shows Writer's importer produces **`AT_CHARACTER` +
    `Surround=THROUGH` + `Opaque=true` + `SurroundContour=false`** (`wp:inline` by contrast is `AS_CHARACTER` +
    `DYNAMIC`). The host now copies that triple. **Second measured correction:** an anchored image costs **0** cursor
    steps, an inline one **1** — `insertSegmentsAt` had hard-coded 1 for every image, which shifted pass-2 formatting by
    one character in any mixed text/image block **that puts text after an anchored image** (a floating-image-only
    defect; the pre-slice inline path was NOT broken and keeps its 1-step count); the step count is now
    `wrapping == "inFront" ? 0 : 1`. Gates: new `tests/plugins/writer-image-wrap` +
    `tests/test_writer_image_wrap.py` assert through UNO, on a fresh document, that (a) a **direct-UNO inline control**
    of the same 40 mm size first pushes the following paragraph by **+3606** (1/100 mm) and Undo restores it — so "the
    text did not move" cannot pass vacuously — (b) the fixture's floating image is `AT_CHARACTER`/`THROUGH`/`Opaque`,
    4000x4000 (1/100 mm, +-1), and leaves that paragraph's caret Y at exactly **delta 0**, (c) exactly one Undo title
    removes it, restoring the body text exactly, and Redo restores it. Green `4abf0539…` (`/tmp/ph-dist-61/`, `.so`
    2,352,608 bytes, port 21673): `controlInlineDelta=3606`, `floatDelta=0`, PASS. Red control reproduced first on
    `dist` `73e56d7c…` (port 21674): `TypeError: not a function`, 0 graphics, 0 Undo titles. The pre-existing inline gate
    `tests/test_writer_image_insert.py` still PASSES on the candidate (port 21680) — the no-`wrapping` path is unchanged.
    Regression battery on `4abf0539…` (ports 21691–21697): `calc_active_cell`, `calc_range_read`, `command_rollback`,
    `get_document_lang`, `paragraph_delete`, `text_pr_range`, `writer_search_color` — all PASS. Static: `test_api_shim`
    (+ the new `SetWrappingStyle` dispatch/invalid-style/no-mutation block), `test_runtime`, `check_coverage`
    (`DONE=23 MAPPED-LIMITED=118 TODO=1982`), `py_compile`, `git diff --check` PASS. Coverage: `M0166 SetWrappingStyle →
    MAPPED-LIMITED, MLR-72`, rule text in ADR-003, `SCOPED_MLRS["MLR-72"]={"word"}`. **Deferred, not claimed:** the other
    five upstream wrap strings; `SetWrappingStyle` on shapes/charts/tables or in slide/cell editors; OnlyDraw's own UI
    gesture (its stamp path is reached through a multi-step canvas flow — `dblclick` an image, draw on the canvas, then
    the generated *insert* button — not a single button, so no physical AT-SPI gate is claimed; the pinned API call
    sequence itself is what is proven). `dist/` remains `73e56d7c…`, not promoted; nothing committed.

100. **Done — slice 62: `insertSegmentsAt` pass-2 cursor steps count Unicode scalars; segment validation before any write.**
    Two owner defects in `src/api_bridge.cxx` `insertSegmentsAt`, found by the adversarial review after slice 61.
    **(a) Scalar step count.** Pass 2 walked back over `inserted.getLength()` (UTF-16 code units) to reach the block
    start, but an `XTextCursor` counts Unicode SCALARS: a supplementary character (a surrogate pair, e.g. 😀) is two
    units and ONE position. The walk overshot by one position per pair. A direct-UNO probe on 25.8.7.3 confirmed the
    contract (`"A😀B"` is 3 cursor positions; `goLeft(3)` from the end selects all of it). The overshoot is only
    **observable at the document start**: with no preceding paragraph the extra step has nowhere to land, `goLeft`
    returns `false`, the cursor stays put, and the per-run selections slide one position — the bold run's selection
    swallows the following tab and the italic run loses its italic. (Later in the body the overshoot lands on the
    previous paragraph's mark and the block's own weights stay correct, so the defect is invisible there — which is
    exactly why the first draft of the gate, which replaced a seed paragraph's selection, passed on the red control.)
    Fixed with `scalarLength()` (mirrors the existing MLR-68 endpoint walk). **(b) Validate before mutate.**
    `cursor->setString("")` and earlier `body->insertString(...)` ran before a later segment's `wrapping`/image
    validation, so a caught WriteError could leave earlier edits committed; every segment is now validated (and the
    pass-2 `steps` vector built) in one preflight loop before the first document write. Also hardened the two cursor
    walkers: `goLeftChecked`/`goRightChecked` chunk at `INT16_MAX` (the `goLeft`/`goRight` sal_Int16 narrowing is
    silent — the recorded `goRight(70000)` moved only 4464 and returned `true`) and treat a `false` answer as a hard
    failure. Gate: new `tests/plugins/insert-segment-steps` + `tests/test_insert_segment_steps.py` insert the block
    `[A😀B bold][tab][C italic]` at the **start of an empty document** via `InsertContent` and read every character's
    `CharWeight`/`CharPosture` through UNO. **Red control on the slice-61 artifact `4abf0539…` was reproduced FIRST**
    (port 21724): tab `CharWeight 150.0 != 100.0`, `C` `CharPosture NONE != ITALIC` — the exact desync. Green on
    candidate `5548be2e…` (`/tmp/ph-dist-62/`, `.so` 2,353,256 bytes, port 21726): all five weights/postures exact, one
    `Plugin command #1` Undo restoring the empty seed. Coverage/corpus hygiene in the same slice: the usage corpus
    exposed 12 `executeMethod` names absent from the inventory (a strict `executeMethod\(` regex missed the real
    `executeMethod (` spelling); `scripts/inventory.py` now matches `\bexecuteMethod\s*\(` and `--examples` is
    optional, and the 12 names are appended as `TODO` rows `M2124–M2135`. Regression battery on `5548be2e…` (ports
    21731–21737) all PASS; `writer_image_wrap` re-passes (port 21740, `controlInlineDelta=3606`, `floatDelta=0`).
    Static: `test_api_shim`, `test_runtime`, `check_coverage` (`DONE=23 MAPPED-LIMITED=118 TODO=1994`, 2135 rows),
    `py_compile`, `git diff --check` PASS. **Corrections folded in from the same review:** MLR-72 now states its
    **pre-insertion** timing limit (`SetWrappingStyle` after a live `AddDrawing` cannot reach the inserted graphic);
    the slice-61 claim that the image-step change "also fixed the inline path" is **withdrawn** (absent wrapping =
    inline = still 1 step; the defect was floating-image-only); the `WRAPPING_IN_FRONT` comment now says `THROUGH`,
    not `NONE`. `dist/` remains `73e56d7c…`, not promoted; nothing committed.

101. **Verified on a private Linux 25.8.7.3 candidate — Writer smart replacement (MLR-73).**
    Two physical **Convert to Latin** clicks in the unmodified Serbian Text Converter changed
    `Жена` to `Žena` without adding a paragraph at either selection boundary. One Undo and Redo
    restored each state. On the same OXT, separate gates verified clipped bold/color runs,
    refusal without flattening a selected field, command rollback, and the Calc formula control.
    No promotion or 25.2 claim. [Artifact, controls and reproduction](RESULTS.md#writer-smart-replacement-on-linux).

102. **Open before promotion — diagnose the two Office crashes observed during item 101.**
    - **Document open (Linux GTK3):** remote UNO reproduced crashes on both the candidate and
      baseline (2/6 and 1/6 full runs). Use same-profile IPC for ordinary Calc/Writer acceptance;
      retain remote UNO as the reproducer. Three direct WebKit-source stacks are distinct from
      the host's `finishAttach → createView` stack. Do not treat fixing one as fixing the other.
    - Ordinary Serbian Converter acceptance now opens Writer via the existing IPC helper,
      as Calc already did. Both physical Writer selection cases passed on 25.2 and 25.8
      ([results](RESULTS.md#linux-oxt-loader-paths)). This does not resolve the remote-open crash.
      On 25.8, AT-SPI button discovery without a click produced the same 2,132 critical lines
      as physical acceptance; waiting without discovery produced none. Keep the physical gate;
      do not use warning counts as a crash or performance metric.
    - **Verified on private candidates:** posting the Linux timeout through VCL removed the
      observed unlocked entry on ordinary IPC runs (`60d8af1b…`). Owning the panel before
      posting frameless attachment prevented browser creation after disposal (`b6983de0…`).
      Neither establishes worker affinity: the standalone Task test runs its payload on the
      worker in both delivery orders.
    - **Experimental evidence:** forced dispatch of the actual frameless panel source rejected
      the worker in two private-context runs; later UI delivery produced one locked browser
      creation for the survivor, none after disposal. Separately, showing the existing child
      supplied the lock on the frameless path and the real Calc deck. Calc emitted two synchronous
      `windowShown` events from one show; attachment must consume the request before entering WebKit.
    - **Decision:** reject the child-show route: already-visible Writer emitted no callback.
      Keep normal opens on one VCL callback, checking the Linux UI thread at delivery. Only
      wrong-thread delivery should allocate a cancellable GLib source and a transient UNO peer
      to reacquire the UI lock; do not allocate a peer on every open or retry the same VCL queue.
      Implemented in private OXT `fadd37dd…`. Frameless disposal, a forced worker receiver
      and locked UI creation passed on that binary. Its seven-document IPC run stalled before
      the third Calc handshake. The matched parent timed out opening the fourth Calc document.
    - **Ordinary Linux acceptance passed on rebuilt private OXT `1b4f4e00…` (25.8.7.3).**
      Isolated Calc and Writer checks and the full seven-document IPC sequence passed. A physical
      Serbian Text Converter click changed B2, preserved C2's formula and passed Undo/Redo.
      Frameless disposal also passed. All five profiles exited cleanly without a new dump.
      The earlier stalls remain unexplained. Promotion stays on hold for the crash investigation.
    - Writer: the main thread faulted in `SwFEShell::GetObjCntTypeOfSelection` (SIGSEGV) at shutdown.
      Three matched pairs with a noncolliding prior edit and empty X11 selections exited cleanly.
      Original clipboard state unknown. The same-title functional gate now records pre-close
      selection and clipboard owners; it passed on 25.8.7.3. On recurrence, correlate that
      snapshot with the shutdown stack before changing Writer teardown.
    Recheck 2026-12-08 on 25.8.7.3 with the current OXT: sixteen remote-UNO opens gave 13 PASS,
    2 hangs inside the open (no dump) and one handshake race; one Writer shutdown case passed with
    no dump. The handshake race itself is fixed: the test's log mark now precedes document creation
    (8 runs, 0 races). A later live stack placed the UNO worker in the nested GTK clipboard loop
    under `loadComponentFromURL`, with no host frame on that stack. Three separate remote-open
    dumps share leading libc/JSC/WebKit module offsets in a stack-word scan. No same-process
    pre-abort capture establishes that the observed hang led to an abort.
    The Writer shutdown crash still has no recurrence; the item stays open for it.
    [Stacks and failed runs](RESULTS.md#writer-smart-replacement-on-linux),
    [recheck](RESULTS.md#linux-runtime-bring-up-on-libreoffice-2427-2026-12-08).

103. **Review and release plan — Linux only.** The packaged library carried absolute SDK
     and WebView2 search paths from the builder. The packer now checks the ELF before replacing
     an archive and preserves the previous OXT if zip fails. The private candidate passed the
     seven-document IPC check and the physical Serbian Converter action with Undo/Redo on
     both 25.8.7.3 and 25.2.3.2 ([Linux test matrix](TEST_MATRIX_LINUX_MACOS.md)). See [packaging evidence](RESULTS.md#linux-oxt-loader-paths).
     The forced-worker check also passed on both versions using this candidate: disposal cancelled
     pending delivery; the surviving panel reached the UI thread and handshook. No change
     to the ordinary one-callback path. Item 103's checks are complete; promotion remains
     on hold for the two separate crashes under item 102.

104. **Open — locate the first incomplete Date Picker ISO step on 25.2.3.2.** On the same
     candidate, the 25.8.7.3 physical click, Undo and saved ODS reopen passed. On 25.2.3.2
     the command returned OK but the run timed out. Flushed before/after markers are now in
     `tests/test_upstream_datepicker.py` around the post-command assertions, save, Undo, close
     and reopen. On the newly installed 24.2.7 runtime the whole ISO flow reached every marker
     and passed (ODS reopen verified, exit 0); see [bring-up](RESULTS.md#linux-runtime-bring-up-on-libreoffice-2427-2026-12-08).
     Four consecutive 25.2.3.2 runs reached every marker and passed (exit 0 each), so the earlier
     timeout has not recurred; the item stays open only because the original failure was never
     re-observed. Keep the markers, and do not widen the timeout or change the host on this evidence.
     [Receipts](RESULTS.md#linux-oxt-loader-paths).

## Consolidation after slice 43 (2026-12-05): challenge pass, four candidates, slice 44 = the Calc `num2word`/`fixer`/`symboltable` gap

> *Status:* slice 44 **shipped as item 81** (live PASS on 25.8.7.3, MLR-58, candidate `2ddfcfc2…`, `dist/`
> re-verified at `73e56d7c…`, nothing committed). One part of this section was **wrong and is kept corrected
> below**: the fixer-shaped `SetNumberFormat("@")` is *refused* by the native op (MLR-32 allows only the seven
> pinned date codes), so the fixture asserts that refusal instead of claiming it applies.

### What was done well (slice 43 and the Calc surface before it)
- `executeCommand("command", script)` is now a **page-runtime lifecycle channel** (`MLR-56`), not an `Api*`
  member: it reuses `CommandEngine` statement mode and adds **no** new op or object model, and it is gated on
  `document.edit` in `src/protocol_adapter.cxx:122,154` like `callCommand`.
- The Calc read/write owner (`calc.setRange` / `calc.rangeBounds` / `calc.getNumberFormat`) already proves a real
  document effect with one Undo per command (`tests/test_calc_range_read.py`), so Calc acceptance never rests on an
  API reply.
- Slice 43's negative control (promoted `73e56d7c…` → `executeCommand script did not land`) plus a named
  regression run is the standing pattern; a pass cannot come from a stale build.

### What was done worst, and forgotten
- **The `close` branch drops its script.** `Asc.plugin.executeCommand("close", data)` is documented upstream
  (`common/plugins/plugin_base_api.js:402-421`) to send `info.type = "close"` **and** `info.data = data`, and the
  editor runs `data` as a Document Builder script before closing. `extension/content/runtime.js:561-565` sends only
  `{type:"close"}` and throws `data` away. Measured effect: `num2word` (`scripts/num2word.js:127`), `fixer`
  (`scripts/fixer.js:86-88`) and `symboltable` (`scripts/symboltable.js:516-517`) build their whole edit into a
  `close` script, so today they **close with no document change**. This is a silent, host-owned drop — the same
  class of defect slice 43 closed for the `command` branch, one branch over.
- **`ApiWorksheet.GetRangeByNumber` is missing**, and it is the *only* uncovered member in three real Calc
  plugins (`num2word`, `fixer`, `symboltable`). Measured against the pinned corpus: each has exactly one TODO
  member, and it is this one.
- **Index base is not a guess.** Traced upstream: `GetRangeByNumber` → `getCell3` → `getRange3` →
  `Range` (`Workbook.js:19247`) stores the numbers **verbatim** into `bbox` (`utils.js:420-437`), while
  `ApiRange.GetRow`/`GetCol` add one (`apiBuilder.js:10991,11006`). So `GetRangeByNumber` is **0-based** and
  `GetRow`/`GetCol` are **1-based** — inconsistent bases describing the same cell. A host that "helpfully" adds
  one would shift every write by a row and a column.
- The untracked-gate debt is unchanged (`tests/check_coverage.py`, `tests/plugins/*`, `tests/test_*.py`,
  `scripts/run_stage_tests.sh`, `tests/check_linux_runtime_hardening.py`). Flag it at the next commit.

### Over-engineering to avoid
- Do **not** add a second command op for the `close` script: reuse `handleCommandScript` and the existing
  `CommandEngine` statement mode. The close is a **send**, not a new engine path.
- Do **not** add a new native op for `GetRangeByNumber`: `ApiRange` is already `(sheet, address)`, and
  `columnLetters()` (`extension/js/api_shim.js:218`) already turns a column index into letters. Compose the
  address in the shim; keep the native surface unchanged.
- Do **not** "fix" `GetRow`/`GetCol` to match `GetRangeByNumber`, or vice versa. The bases differ upstream and
  `MLR-40` already pins the 1-based getters; changing either would break a measured contract.
- Do **not** re-open `AddFootnote`, `GetCurrentRun`, `GetInternalId`, `GetContent`, the `ApiStyle` catalogue, or
  the drawing/slide cluster (weights 4–9 but each needs a new model, and drawing/slide is out of scope).

### Four candidate slices (weight = `docs/API_USAGE.csv` plugin_count), measured
| # | Slice | Weight | Real blocker | New-model cost | Verdict |
|---|---|---:|---|---|---|
| 1 | **`GetRangeByNumber` + `executeCommand("close", script)`** | 1 + page channel | none: `ApiRange` and `CommandEngine` exist | **none** | **Cherry-pick → slice 44** |
| 2 | `ApiRange.SetFontName` (symboltable's second gap) | 1 | needs a cell-font native op | small op | Deferred — slice 44 lands `GetRangeByNumber` first; symboltable stays one member short and is re-measured after |
| 3 | `ApiRange.Search` / `ApiDocument.Search` | 4 | needs a document search model | medium | Deferred — Writer/Calc search is a model, not a member |
| 4 | `ApiDocument.GetDefaultTextPr` | 3 | needs default-style addressing | medium | Deferred — the style catalogue already covers the measured demand |

`GetRangeByNumber` is the cherry-pick: it is the **only** missing member in three real plugins, it reuses the
existing `ApiRange` owner, and it needs **no** native change. The `close`-script drop is folded in because it is
the same class of silent loss and it is what makes those three plugins produce a document change at all.

### Slice 44 — consolidated plan
**Goal:** `ApiWorksheet.GetRangeByNumber(nRow, nCol)` returns a live `ApiRange` for that cell, and
`Asc.plugin.executeCommand("close", script)` runs `script` as one Undo before closing — so `num2word`, `fixer`
and `symboltable` reach the document.

**Shim (`extension/js/api_shim.js`):** `ApiWorksheet.prototype.GetRangeByNumber(nRow, nCol)` — validate two
finite non-negative integers (else `TypeError`), build the A1 address with the existing `columnLetters(nCol)` plus
`(nRow + 1)`, and return `new ApiRange(this._name, address)`. **Zero-based** `nRow`/`nCol`, matching upstream and
`MLR-40`'s 1-based `GetRow`/`GetCol`. No native change.

**Page runtime (`extension/content/runtime.js`):** the `close` branch forwards the script on the **same**
`{type:"command", script, scope}` message and then sends `{type:"close"}` once the command settles (`p.then`),
so the edit is committed before the panel closes; a legacy `onCallCommandCallback` still receives the result, and
an empty/absent script keeps today's immediate close (no command message). Reuses `handleCommandScript`.

**Live gate:** `tests/plugins/calc-range-by-number/` (new) runs the `num2word` shape — `GetActiveSheet()` →
`GetActiveCell()` → `GetRow()`/`GetCol()` → `GetRangeByNumber(row, col).SetValue(...)` — plus
`GetRangeByNumber(row + 1, col)` (one row down) and `GetRangeByNumber(row, col + 1)` (one column right), so a
one-row/one-column base error lands on different cells. Measured with A1 active:
`B2="RBCELL"`, `B3="RBNEXT"`, `C2="RBCOL"`, `C3` untouched, exactly **one** `Plugin command #2` Undo, and one
`undo()` restoring the seed. The fixture asserts that `GetRangeByNumber(-1, 0)` throws; its former
`SetNumberFormat("@")`-refusal assertion is now the `"0.00"` case, because slice 46 (MLR-60) accepts `"@"`. A
separate runtime assertion covers `executeCommand("close", script)` sending the script on the command channel and
closing only after it settles.

**Honest limits (MAPPED-LIMITED):** Calc only; `nRow`/`nCol` are **0-based** (upstream inconsistency with
`GetRow`/`GetCol` recorded in MLR-58, not smoothed over); `SetNumberFormat` accepts `"@"` and the seven date codes
and refuses every other code (MLR-60); `SetFontName` landed in slice 45 (MLR-59); `pdf`/`slide` out of scope; a
`close` script's failure still closes the panel (upstream behaviour) but rolls the edit back.
*Correction (2026-12-05): this block previously said `"@"` was refused and `SetFontName` was unimplemented. Both
were true at slice-44 time and are stale after slices 45/46.*

**Write set:** `extension/js/api_shim.js`, `extension/content/runtime.js`, `tests/test_api_shim.js`,
`tests/test_runtime.js`, `tests/plugins/calc-range-by-number/` (new), `tests/test_calc_range_by_number.py` (new),
`docs/adr/ADR-003-mapped-limited-rules.md` (MLR-58), `docs/API_COVERAGE.csv` (`M0264` `GetRangeByNumber`),
`tests/check_coverage.py` (`SCOPED_MLRS["MLR-58"]={"cell"}`), `docs/RESULTS.md`, `docs/PLAN_NEXT.md` (item 81).
`dist/` stays `73e56d7c…`; nothing committed or promoted.


## Consolidation after slice 39 (2026-12-05): challenge pass, four candidate slices, slice 40 chosen

> *Status:* slice 40 shipped as **item 77** (live PASS both releases, MLR-53, candidate `3dbadbef…`, `dist/`
> unchanged). This section is the pre-implementation challenge, kept as written.

### What was done well (slices 35–39)
- Every slice narrowed one coverage cluster inside an **existing native owner** (`applyParagraphProperties`,
  `applyTextPropertySet`, `appendParagraph`'s third `charProps` arg) — no new object model per slice, and one
  `Plugin command #N` Undo per `callCommand` is asserted every time.
- The negative control (promoted guard `73e56d7c…` → `TypeError: not a function`) plus a named regression run is
  now a standing pattern, so a pass cannot come from a stale build.
- Slice 39 caught its own bad assumption (`"Default Paragraph Style"` vs the measured `"Standard"`) and asserted
  the measured value — the exact honesty the plan wants.

### What was done worst, and forgotten
- `tests/check_coverage.py` is a **new untracked gate** (created in-session, wired into
  `scripts/run_stage_tests.sh`); it is not in `git`, so a fresh checkout would not run it. Track it when the
  branch is next committed. *(Re-verified 2026-12-05, slice 43: still untracked, alongside the new fixtures
  under `tests/plugins/` and the new `tests/test_*.py` gates, plus modified-but-uncommitted
  `scripts/run_stage_tests.sh` and `tests/check_linux_runtime_hardening.py`. `git status --porcelain` on the
  branch is the source of truth.)*
- The earlier handoff's "next queue" over-stated the `Asc.plugin.*` lifecycle members. Measured this turn:
  `onTranslate()` has 9 call sites in 4 non-vendor plugins and **all 4 define `onTranslate`**; every call is
  guarded by `if (window.Asc.plugin.tr)`. `onThemeChanged(` has 2 call sites; `scroll-manager` defines it,
  `translator` calls it on its own injected iframe (a plugin-internal cross-frame path, not the host page). They
  are **assignments the page already supports**, not missing members. Do **not** add no-op stubs.
- easybib's tab/line-break script also calls `SetTabs([4320,7200],["center","right"])` at
  `easybib/scripts/easybib.js:208`, one line **before** `AddTabStop` (`:209`), so easybib stays blocked on
  `SetTabs` even after tab/line-break land.

### Over-engineering to avoid
- A **fourth** copy of the 11-method character-setter list already exists twice (`api_shim.js:691`,
  `:1379`); do not add another for run-level members.
- 9 hand-rolled `paragraph index out of range` guards while `paragraphIndexArg()` (`api_bridge.cxx:1170`)
  exists — reuse it, do not add a tenth.
- Do not add a per-feature native op when a segment kind or an existing property setter covers it.

### Four candidate slices (weight = `docs/API_USAGE.csv` plugin_count), measured
| # | Slice | Weight | Cost | Verdict |
|---|---|---:|---|---|
| 1 | `ApiParagraph.AddTabStop` + `AddLineBreak` on detached paragraphs (control segments in `insertSegmentsAt`) | 2 + 3 | **Small** — one segment model, `ControlCharacter` already included (`api_bridge.cxx:64`) | **Cherry-pick → slice 40** |
| 2 | `ApiDocument.AddFootnote` (+ `ApiParagraph.GetElementsCount` reuse) | 4 | Large — new footnote model, `XText::createInstance("com.sun.star.text.Footnote")`, footnote-body addressing, `SetStyle` interaction | Deferred — new object model |
| 3 | `ApiDocument.GetCurrentRun` (bounded char-offset op) | 4 | Medium — reuses `currentParagraphIndex` + `writerParagraphChildren`, needs a caret-offset read | Deferred — thin, and mostly a read (no document edit) |
| 4 | `Asc.plugin.onThemeChanged/onTranslate/theme/sendToPlugin/resizeWindow` on the main page | — | Small | **Rejected** — measured zero real gaps (see above) |

`CreateImage`/`AddDrawing`/drawing geometry (weight 9) and slide APIs are out of scope (no drawing/slide host);
`GetInternalId`/`GetContent` need registries/content models and stay deferred.

### Slice 40 — cherry-picked consolidated plan
**Goal:** `ApiParagraph.AddTabStop()` and `ApiParagraph.AddLineBreak()` insert a real tab / line break, on a
detached paragraph (the only measured demand) and on a live paragraph, with one Undo.

**Single native change:** extend `insertSegmentsAt` (`api_bridge.cxx:645`) to accept a segment that is a control
character instead of text — `{tab:true}` → `ControlCharacter::TAB`, `{lineBreak:true}` →
`ControlCharacter::LINE_BREAK` — inserted with `insertControlCharacter` and **zero** text length (so the
per-segment formatting pass skips them). All three callers (`appendParagraph`, `insertRunsAtCaret` for
`InsertContent`, `insertRunAtChild` for live `AddElement`) then handle tabs/breaks for free — no new op.

**Shim:** `ApiParagraph.prototype.AddTabStop`/`AddLineBreak` — detached: append a `{tab:true}`/`{lineBreak:true}`
part to the detached parts list; live: `call("writer.insertRunAt",[index,null,[{tab:true}]])`. Return `this`
(upstream returns an `ApiRun`; recorded as a mapped limitation). Also accept the run-level
`ApiRun.prototype.AddTabStop`/`AddLineBreak` used by mendeley (`margin.AddTabStop()` on an `ApiRun`).

**Live gate:** a detached paragraph built in the mendeley order — `SetSpacingLine`/`SetSpacingAfter`
(already done) → `CreateRun().AddText(n).AddTabStop()` → `AddElement` → `SetIndLeft`/`SetIndFirstLine` →
`Push` — plus a sibling `AddLineBreak()`, then one observable edit. UNO asserts the tab (`\t`) and line break
are present in the paragraph text, `ALPHA` untouched, one `Plugin command #1` Undo, and one `undo()` restores
the seed.

**Honest limits (MAPPED-LIMITED):** Writer only; `SetTabs` (tab-stop array) is **not** implemented, so easybib's
full script still cannot run even though its `AddTabStop`/`AddLineBreak` now resolve; `AddTabStop` returns `this`
not an `ApiRun`; `cell`/`pdf`/`slide` out of scope.

**Write set:** `src/api_bridge.cxx`, `extension/js/api_shim.js`, `tests/test_api_shim.js`,
`tests/plugins/para-tab-break/` (new), `tests/test_para_tab_break.py` (new),
`docs/adr/ADR-003-mapped-limited-rules.md` (MLR-53), `docs/API_COVERAGE.csv` (`AddTabStop`/`AddLineBreak`
rows only), `tests/check_coverage.py` (`SCOPED_MLRS["MLR-53"]={"word"}`), `docs/RESULTS.md`,
`docs/PLAN_NEXT.md` (item 77). `dist/` stays `73e56d7c…`; nothing committed or promoted.

## Consolidation after slice 40 (2026-12-05): slice 41 = `ApiParaPr.SetTabs` (does **not** finish easybib)

> *Status:* slice 41 is dispatched from this reasoning; the numbered item (78) is appended when it is measured.

> *Correction (2026-12-05, after measurement):* the heading originally said slice 41 "finishes easybib". It
> does not. `SetTabs` now resolves and writes real tab stops (item 78, live PASS), but easybib's bibliography
> flow ends with `oDocument.InsertContent([oParagraph])` (`easybib/scripts/easybib.js:242`), and this host's
> `ApiDocument.prototype.InsertContent` (`extension/js/api_shim.js:925`) forwards only text **segments** to
> `writer.insertRuns` — it never carries the detached paragraph's `paraProps` (nor `detachedCharPrs`). So the
> `SetTabs` stops set on that paragraph are dropped on insert, and unlike the `writer.insertText` path the
> `insertRuns` path also does not replace the live selection. easybib therefore remains **blocked** until
> `InsertContent` carries paragraph/character properties (planned as the next slice). Item 78 and the
> slice-41 RESULTS entry are accurate as written; only this pre-implementation heading overclaimed.

### Why this and not the bigger weights
Measured corpus ranking of *uncovered* names (usage weight = `docs/API_USAGE.csv` plugin_count) puts
`CreateImage`/`AddDrawing`/`GetPresentation`/`AddObject` at 7–9 — all drawing/slide, **out of scope** for a
prebuilt Writer/Calc host. The remaining Writer-plausible candidates each cost a new model:

| Candidate | Weight | Real blocker |
|---|---:|---|
| `GetCurrentRun` | 4 | only useful combined with `ApiRun.GetRange(start,end)` + `GetEndPos()` + range formatting — a full cursor/range model (zotero cursor save/restore, csl formatting). Not a thin read. Deferred. |
| `AddFootnote` | 4 | needs a footnote object model: `XText::createInstance("com.sun.star.text.Footnote")` + addressable footnote body + interplay with `SetStyle("footnote text")`. New model. Deferred. |
| `CreateHyperlink` | 1 | termef-only, and it needs `ApiParagraph.Push` (absent) plus `AddFootnote` in the same script. Too narrow + coupled. Deferred. |
| **`SetTabs`** | 1 | **strict extension of the existing `applyParagraphProperties` owner** (a `TabStop` sequence write, same shape as slice 35's `LineSpacing`) — **no new model**, and it is the exact blocker recorded in MLR-53 for easybib, so it moves easybib's real bibliography script from "blocked" to runnable at the `Api` layer. |

`SetTabs` is the cherry-pick: smallest code, no new object model, and it *completes* an actual plugin flow
(`SetTabs -> AddTabStop -> AddText -> AddLineBreak -> ... -> InsertContent`) rather than adding an isolated member.

### Slice 41 — consolidated plan (`ApiParaPr.SetTabs` / `ApiParagraph.SetTabs`)
**Goal:** `paragraph.SetTabs(aPos, aVal)` writes the paragraph's custom tab stops; `GetTabs()` reads them back;
easybib's detached-paragraph bibliography flow (with the already-shipped `AddTabStop`/`AddLineBreak`) runs.

**Upstream contract** (`/tmp/sdkjs2/word/apiBuilder.js:19203-19217`): `SetTabs(aPos, aVal)` returns **false**
(no throw) unless both are arrays of equal length; positions are **twips** (converted internally via
`private_GetTabStop`, `MM = round(twips*2540/1440)`-family); values are `"left"|"center"|"right"|"decimal"`
(plus `num`/`clear`/`bar` upstream — this host maps the four common ones and **refuses** the rest loudly).
Returns **true** on success. `GetTabs()` returns `[{Pos:twips, Val:"left"|...}]`.

**Measured UNO mapping:** Writer paragraph property **`ParaTabStops`** = `sequence<com.sun.star.style.TabStop>`,
`TabStop{ sal_Int32 Position; TabAlign Alignment; sal_Unicode DecimalChar; sal_Unicode FillChar; }`
(`/tmp/ph-hooks-build/gen/com/sun/star/style/TabStop.hdl`). `TabAlign`: `LEFT=0, CENTER=1, RIGHT=2, DECIMAL=3`
(`TabAlign.hdl`). `Position` is **1/100 mm** (Writer's standard tab-stop unit; twips → `round(twips*2540/1440)`),
the inverse of the shim's twips round-trip. Verify the unit on 25.8.7.3 with an ODF/`ParaTabStops` read-back
before asserting it; if the measured unit differs, record the real one.

**Native (`src/api_bridge.cxx`):** a `"tabStops"` branch in `applyParagraphProperties` accepts a JSON array of
`{pos:<twips number>, val:"left|center|right|decimal"}` objects and writes one `ParaTabStops`
`sequence<TabStop>` (DecimalChar/FillChar = 0). Reject a non-array, a non-numeric `pos`, or an unknown `val`
with a `std::runtime_error`. `getParaPropsJson` reads `ParaTabStops` back as `"tabStops":[{"pos":..,"val":".."}]`
(omit when empty so a fresh paragraph has no key). No new op.

**Shim (`extension/js/api_shim.js`):** `ApiParaPr.prototype.SetTabs(aPos,aVal)` — the upstream validator
(equal-length arrays, else return `false` with **zero** native calls; non-array `val` entries / unknown names
throw `TypeError`). It builds `[{pos, val}]` in twips and routes through the ordinary `ApiParaPr` property bag
(detached → carried in `paraProps` on `Push`/`InsertContent`; live → one `writer.setParaProps`). Returns `true`.
Inherited as `ApiParagraph.SetTabs`. `ApiParaPr.prototype.GetTabs()` reads the bag / the live snapshot and
returns `[{Pos, Val}]` in twips. `ApiParagraph.GetParaPr().SetTabs` works through the same bag.

**Live gate:** the easybib bibliography shape but easier to assert — a detached paragraph
`p.SetTabs([4320,7200],["center","right"]); p.AddTabStop(); p.AddText("Bibliography"); p.AddLineBreak();
p.AddText("entry"); doc.InsertContent([p])`, then append `PASSED` to `BRAVO`. UNO asserts (ACTUAL, measured)
the pushed paragraph's `ParaTabStops` has two stops at the twip→1/100mm positions with CENTER/RIGHT alignment,
the tab and line break are real (from slice 40), `ALPHA` unchanged, one `Plugin command #1` Undo, one `undo()`
restores the seed.

**Honest limits (MAPPED-LIMITED):** Writer only; only `left|center|right|decimal` alignment names accepted
(`num`/`clear`/`bar` refused, not silently dropped); `FillChar`/`DecimalChar`/tab leader and
`DecimalChar` are not modelled (`SetTabs` takes only pos+val arrays upstream too, so the leader is always
none); `cell`/`pdf`/`slide` out of scope.

**Write set:** `src/api_bridge.cxx`, `extension/js/api_shim.js`, `tests/test_api_shim.js`,
`tests/plugins/para-tabs/` (new), `tests/test_para_tabs.py` (new),
`docs/adr/ADR-003-mapped-limited-rules.md` (MLR-54), `docs/API_COVERAGE.csv` (`M0370` `SetTabs`; and
`M1621` `GetTabs` only if implemented and proven), `tests/check_coverage.py` (`SCOPED_MLRS["MLR-54"]={"word"}`),
`docs/RESULTS.md`, `docs/PLAN_NEXT.md` (item 78). `dist/` stays `73e56d7c…`; nothing committed or promoted.


## Consolidation after slice 34 (2026-12-05): character-property cluster chosen (slice 34 plan, kept as written)

> *Mistitled in an earlier edit:* this section's body is the slice-34 character-property challenge that
> produced **MLR-47** (its write set below says so), not the slice-35 paragraph-flow plan; that plan is the next
> `## Consolidation after slice 34` section. The heading is corrected here; the body is unchanged.
>
> *Status:* slice 35 has since shipped as **item 72** (live PASS on 25.8.7.3 and 25.2.3.2, MLR-48, candidate
> `87bd9bc9…`, `dist/` unchanged). This section is the pre-implementation reasoning, kept as written.
   **Candidates measured against the pinned corpus** (`/tmp/onlyoffice-marketplace-research/sdkjs-plugins/content`,
   non-vendor, non-bundle files) and `docs/API_USAGE.csv` (534 members / 1142 weighted calls):
   (A) **character-property cluster** — `SetStrikeout`/`SetDoubleStrikeout`/`SetCaps`/`SetSmallCaps`/`SetSpacing`
   plus their five getters (`SET`/`GET` pairs `M0210/M0578/M0115/M0232/M0226` and `M0495/M0578/M0577/M0583/M0584`,
   plus `SetHighlight`/`GetHighlight`): 7 distinct name pairs over 10 CSV rows, **15 weighted calls (1.3 %)** across 7
   plugins, and it is pure extension of the existing `applyTextProperties` (`src/api_bridge.cxx:349`) + `readTextProperty`
   (`:426`) two-pass idiom — **no new model**. (B) `AddLineBreak`/`AddTabStop` (1 member each, 5 calls total):
   needs a `CRunBreak`/`CRunTab` content-control insert; **medium**, and it is only reachable *through* the
   paragraph-child model. (C) `SetSpacingLine` on `ApiParaPr` (1 member, 3 calls): one more paragraph property
   in the existing six-property table; **small** but low weight. (D) `GetCurrentRun` (1 member, 4 calls):
   needs an absolute character-offset model over the paragraph child; **medium**. (E) `GetStyle`/`SetStyle`/
   `CreateStyle` (3 members, 13 calls): needs an `ApiStyle` object model; **deferred**. (F) `GetInternalId`
   (1 member, 5 calls): needs stable paragraph identity across edits; **deferred**. (G) `GetContent`/
   `ApiDocumentContent` (1 member, 4 calls): the A2/B follow-up already recorded under item 70; **deferred**.
   **Cherry-pick: A.** It has the highest weighted count of any coherent group, it is the only candidate that
   is a strict extension of a function that already exists, and it converts five real plugin call sites from
   `TypeError` to a correct document edit with one Undo. C is folded in as a free seventh member only if the
   property is a plain `ParaLineSpacing` write; otherwise it is recorded as a follow-up.
   **Plan (write set):** `src/api_bridge.cxx` (`CharStrikeout`/`CharCaseMap`/`CharKerning` reads+writes in
   `applyTextProperties`/`readTextProperty`, `writer.setTextPr`/`getTextPr` unchanged in shape); the shim's five
   `Set*`/`Get*` pairs on `ApiTextPr` (so `ApiRun` inherits them); `tests/test_api_shim.js`; a new
   `tests/plugins/text-pr-extra/` + `tests/test_text_pr_extra.py` live gate (bold+strikeout+caps+small caps on
   distinct runs, exactly one Undo, undo restores); `docs/adr/ADR-003-mapped-limited-rules.md` **MLR-47**
   (character formatting is per-run, Writer only, `SetSpacing` is twips -> 1/100 mm); rows
   `M0210`/`M0578`/`M0115`/`M0232`/`M0495`/`M0577`/`M0583` narrowed to `word`/`MAPPED-LIMITED`/MLR-47;
   `SCOPED_MLRS["MLR-47"]={"word"}`; `docs/RESULTS.md` slice-34 entry; this item. `dist/` stays
   `73e56d7c…`; nothing committed or promoted.

## Consolidation after slice 34 (2026-12-05): challenge pass, cherry-pick, and slice 35 = paragraph flow

### What was done well

- **Probe-before-write held for every slice.** Slice 32 (`Delete`) and 33 (`Push`) both changed their
  implementation order after a native measurement, and slice 34's character-property set was mapped from the
  generated `FontStrikeout`/`CaseMap` headers, not guessed. The negative control against the promoted guard
  (`73e56d7c…`) in each slice proves a live gate measures the **new** code, not a stale package.
- **One Undo, one observable edit** stayed the acceptance bar for all of slices 30-34 — no slice claimed a
  plugin pass from a successful API reply alone.
- **Owner reuse, no new model.** Slice 34 extended the two existing tables (`applyTextProperties`,
  `readTextProperty`) so `ApiRun`, the live child run, `ApiParagraph.GetTextPr()` and
  `ApiTextRange.GetTextPr()/SetTextPr()` all inherited five setters for free.

### What was done worst, and forgotten

- **The plan text lagged the code (repeated defect, slices 28-34).** Several items shipped green but read
  "in progress" until a later turn reconciled them; evidence blocks were only made true by that reconciliation.
  Item 72 below is written *after* its implementation and evidence exist, not before.
- **Over-wide rule claims in earlier slices** (MLR-42's "six properties and nothing else" was true only until
  this slice). Each new rule must state its own scope and say which prior rule it extends.
- **Forgotten: the paragraph-flow cluster is still zero.** `ApiParaPr` owns only alignment + five indents;
  four real-plugin members (`SetSpacingLine`, `SetKeepNext`, `SetKeepLines`, `SetOutlineLvl`, ~8 weighted calls
  across mendeley / styletemplates / zotero / cvbuilder) still throw `TypeError: not a function`.
- **Forgotten: the guessed UNO names were wrong in the handoff.** The queue's inherited mapping
  (`ParaOutlineLevel`, "Height is twips", `ParaKeepTogether`=KeepLines) is **three** silent-wrong-answer bugs,
  measured and corrected below.

### Fresh queue measurement (this turn)

`docs/API_USAGE.csv`: 534 names / 1142 weighted calls; covered 92 names / 470 weighted (41.2 %); uncovered 442
names / 666 weighted after jquery/Array noise filtering. Largest coherent uncovered clusters:

| # | Cluster | Weight | Complexity | Verdict |
|---|---|---:|---|---|
| A | **`ApiParaPr` paragraph flow** (`SetSpacingLine`/`SetKeepNext`/`SetKeepLines`/`SetOutlineLvl` + 3 getters) | 8 | **Small** — pure extension of the six-property `ApiParaPr` table, no new model | **Cherry-pick (slice 35)** |
| B | `GetStyle`/`SetStyle`/`CreateStyle` | 13 | Medium-large — needs a new `ApiStyle` object model | **Deferred** (over-engineering risk) |
| C | `CreateImage`/`AddDrawing`/`ApiDrawing` | 18 | Large — drawing/image insert model | **Rejected** this round |
| D | Slide APIs | 8+ | Out of scope — no slide host | **Rejected** |
| E | `GetInternalId` | 5 | Medium — stable identity across edits + a registry | **Deferred** |
| F | `GetContent` | 4 | Medium — needs a cell/document-content model | **Deferred** |
| G | `AddLineBreak`/`AddTabStop` | 5 | Medium — paragraph-child content insert | **Deferred** (needs the child model first) |

**Why A and not the bigger number (B, C).** A is the highest-weight candidate that is a *strict extension of a
function that already exists* (`ApiParaPr` + `writer.getParaProps`/`setParaProps`), needs **no** new object
model, and converts real call sites from `TypeError` to a correct, Undo-able document edit. B and C each require
a new model class (`ApiStyle`, `ApiDrawing`) whose breadth is exactly the over-engineering the corpus does not
pay for yet.

### Measured UNO mapping — four corrections to the inherited plan (25.8.7.3, ODF as the unit oracle)

The handoff guessed the UNO owners. Three of the guesses are silently wrong; a fourth needed a base fix:

| ONLYOFFICE member | Correct UNO owner | Type / default | Conversion (both directions) |
|---|---|---|---|
| `SetSpacingLine(n,"auto")` | `ParaLineSpacing` | `LineSpacing{Mode,Height}`, default `{0,100}` | `Mode=PROP(0)`; `Height` is **percent** (`100`=1 line): `H=round(n*100/240)`, `n=round(H*2.4)` |
| `SetSpacingLine(n,"atLeast")` | `ParaLineSpacing` | same | `Mode=MINIMUM(1)`; `Height` is **1/100 mm** (not twips): `H=round(tw*2540/1440)`, `tw=round(H*1440/2540)` |
| `SetSpacingLine(n,"exact")` | `ParaLineSpacing` | same | `Mode=FIX(3)`; same 1/100 mm conversion |
| `SetKeepNext(b)` | `ParaKeepTogether` | `boolean`, default `false` | direct (`ODF fo:keep-with-next`) |
| `SetKeepLines(b)` | **`ParaSplit` (inverted)** | `boolean`, default `true` | `SetKeepLines(true)` ⇒ `ParaSplit=false` (`ODF fo:keep-together`) |
| `SetOutlineLvl(n)` | **`OutlineLevel` (not `ParaOutlineLevel`)** | `short`, default `0` | **identity**: upstream stores 0-based, Writer's `OutlineLevel` is 1-based *in the same numbering*; `SetOutlineLvl(1)⇒OutlineLevel=1`, `null`/`0`⇒`0` (measured: Heading 1 has `default-outline-level="1"` and UNO `OutlineLevel=1`) |

Corrections vs the handoff: (1) `ParaOutlineLevel` does **not** exist (`UnknownPropertyException`); (2)
`LineSpacing.Height` is **1/100 mm**, so a "twips" write would be ~5.6× too large; (3) `ParaKeepTogether` is
**KeepNext**, and **KeepLines is `ParaSplit` inverted** — swapping them is a silent visual regression; (4) the
outline base is **identity**, not `+1` (the probe's `+1` was a wrong ODF extraction; raw `styles.xml` proves
identity). All four setters produce exactly **one** Undo (`Apply attributes`) that restores the prior value.
`LineSpacing.Height<=0` and `OutlineLevel` outside `1..9` are **not** rejected by UNO, so the shim must clamp.

### Slice 35 — cherry-picked, consolidated plan

**Write set:** `src/api_bridge.cxx` (`kParaFlow` line-spacing/bool/outline conversions in
`applyParagraphProperties` + `getParaPropsJson`); `extension/js/api_shim.js` (`SetSpacingLine`/`SetKeepNext`/
`SetKeepLines`/`SetOutlineLvl` + matching getters on `ApiParaPr` **and** the direct `ApiParagraph` pass-through,
all routed through `detachedParaPr`); `tests/test_api_shim.js`; a new `tests/plugins/para-flow/` +
`tests/test_para_flow.py` live gate; `docs/adr/ADR-003-mapped-limited-rules.md` **MLR-48**; six
`docs/API_COVERAGE.csv` rows + three getter rows (`M0159`, `M0281`, `M0731`, `M0732`, `M0301`, `M0440`, `M0441`,
`M1524`, `M1525`) narrowed to `word`/`MAPPED-LIMITED`/MLR-48/`ApiParaPr`; `SCOPED_MLRS["MLR-48"]={"word"}`;
`docs/RESULTS.md` slice-35 entry. `dist/` stays `73e56d7c…`; nothing committed or promoted.

**Honest limits (MAPPED-LIMITED, not "done"):** Writer only; `SetSpacingLine` clamps `Height<=0` and refuses a
non-`auto|atLeast|exact` rule; `SetOutlineLvl` refuses a non-integer or out-of-range `1..9` (and clears on
`null`); the `ParaSplit` inversion is recorded as the mapped limitation for `SetKeepLines`; `cell`/`pdf`/`slide`
editors and `AddLineBreak`/`AddTabStop` are **not** claimed.

## Consolidation after slice 27 (2026-12-05): what is next, and what is deliberately not

Re-measured before choosing (both scripts re-run this turn): `docs/API_USAGE.csv` has **534** usage members over
**56** plugins; **62** are DONE/MAPPED-LIMITED and **472** are uncovered; the uncovered rows carry **739 of 1142**
weighted calls (~65 %). The plan queue above is empty, so this section is the queue. Four candidates were measured
against the real marketplace corpus
(`/tmp/onlyoffice-marketplace-research/sdkjs-plugins/content`) and against upstream `sdkjs`
(`/tmp/sdkjs2/word/apiBuilder.js`):

| # | Slice | Weight/callers | Effort | Verdict |
|---|-------|----------------|--------|---------|
| A | **Writer paragraph properties** (`ApiParaPr` + `ApiParagraph` pass-throughs) | 18 members / ~42 weighted, 6 plugins (zotero, cvbuilder, styletemplates, textcleaner, ai, mendeley) | Small — reuses the existing `writer.setTextPr` / `GetTextPr` shape and one UNO property set | **Done — slice 28 (item 66)** |
| B | `executeMethod("ResizeWindow")` | 4 callers | Small but likely a guarded **no-op**: `Asc.plugin.windowID` is unset in this host except for `PluginWindow` dialogs, so the visible effect is unproven | Deferred until a caller is shown to resize a real window |
| C | Calc `ApiDrawing` / `ApiWorksheet.AddImage` | 36 members / 16, largest real cluster | Large — needs `ApiImage`/`ApiDrawing` objects plus a `graphic` UNO insert, and the whole picture goes through Calc, not Writer | **Rejected this round** (out of the current "one action, one Undo" budget) |
| D | **Calc `GetAddress` + `Api.GetSelection`** (→ slice 30) | 3 + 7 members | Small — pure JS over `calc.selection`/`calc.rangeBounds` | **Done — slice 30 (item 67)** |
| E | Writer `ApiParagraph.Select` (→ slice 31) | 5 of the 8 `Select` callers (ai, mendeley, zotero) | Small — one native `writer.selectParagraph` over `XSelectionSupplier` | **Done — slice 31 (item 68)** |
| F | `ApiRange.Search` + `ApiRange.Select` | `Search` 4 plugins, serves `originality`'s `Search()[0].Select()` | Medium — needs a native `writer.search` op **and** a range-handle registry (the shim has no object identity for ranges) | **Deferred** (see slice 32) |
| G | **Writer `ApiParagraph.Delete`** (→ slice 32) | 7 plugins / 0.106 weight; real zotero callers (`paragraph.Delete()`, `margin.Delete()`) | **Small** — one `XText::removeTextContent(paragraph)`; no new object model | **Done — slice 32 (item 69)** |

**Why A is the cherry-pick, not the biggest number.** `ApiParaPr.SetJc` alone is 6 plugins, and the same six
plugins call `SetSpacingAfter`/`SetSpacingBefore`/`SetIndLeft`/`SetIndFirstLine`/`SetIndRight`. Upstream
`ApiParagraph.GetParaPr()` is `new ApiParaPr(this, this.Paragraph.Pr.Copy())` (`word/apiBuilder.js:11260`) and
each setter writes one field then calls `private_OnChange()`; the only non-trivial conversion is
`private_Twips2MM` = `25.4/72/20 * twips` (`:36647`), i.e. **1/100 mm = round(twips * 2540 / 1440)**, matching
LibreOffice `ParagraphProperties` `ParaTopMargin`/`ParaBottomMargin`/`ParaLeftMargin`/`ParaRightMargin`/
`ParaFirstLineIndent` (100th mm) and `ParaAdjust` (`ParagraphAdjust` LEFT/RIGHT/BLOCK/CENTER). No new document
model is introduced: the existing `writerParagraphs()` / `writerSelection()` / `applyTextProperties` idiom and one
`CommandEngine::run` Undo context carry it.

**Honesty correction found while measuring.** `cvbuilder/scripts/index.js` and `zotero/citation-doc-service.js`
call `SetJc`/`SetSpacingAfter`/`SetIndLeft`/`SetIndFirstLine` **directly on an `ApiParagraph`**, which upstream
does not define (only `ApiParaPr`). Those calls are upstream no-ops; the host should still answer them so the
plugin's later `GetParaPr()` read matches what it asked for, but they are recorded as **MAPPED-LIMITED** on the
`ApiParagraph` card, never as `DONE` of a non-existent sdkjs method. Likewise the `unknown:executeMethod` bucket
(182 names) still contains jQuery/`Array`/`Instance` noise and must not be ranked as API work.

**Deliberately not done (over-engineering / out of scope).** No generic drawing framework, no OAuth
implementation for the three low-weight `OAuth*` names, no `ResizeWindow` lifecycle change, and no promotion of
any candidate OXT — `dist/` stays `73e56d7c…` until the user explicitly promotes.

## Consolidation after slice 31 (2026-12-05): slice 32 is `ApiParagraph.Delete`

Re-measured against the pinned marketplace corpus and upstream `sdkjs`
(`/tmp/sdkjs2/word/apiBuilder.js:11397`) before choosing. `Search` is **not** the queue head: it is 4 plugins /
0.061 weighted and, more importantly, it cannot be served without inventing a text-range handle registry, because
the shim's `ApiRange` currently has no document identity. `Delete` is 7 plugins / 0.106 weighted, is defined by
upstream for exactly the receiver the corpus uses, and is one native call.

| # | Slice | Weight/callers | Effort | Verdict |
|---|-------|----------------|--------|---------|
| A | `CreateImage` / `AddDrawing` | 9 + 9 | Large — `ApiImage`/`ApiDrawing` insert objects | Rejected this round |
| B | `GetPresentation` / slide APIs | 8 | Out of scope — no slide editor | Rejected (Linux Writer/Calc only) |
| C | **`ApiParagraph.Delete`** | 7 / 0.106 | **Small** — one `XText::removeTextContent(paragraphRange)` | **Done — slice 32 (item 69)** |
| D | `Push` | 7 / 0.106 | Medium — receiver is `ApiDocumentContent`/`ApiParagraph`, not `ApiDocument`; needs a content-object model | Follow-up |
| E | `GetStyle`/`SetStyle` | 6 + 4 | Medium — needs an `ApiStyle` object model (`GetTextPr`) | Deferred |
| F | `GetInternalId` | 5 / 0.076 | Small but needs stable paragraph identity across edits | Deferred |
| G | `ApiRange.Search` + `ApiRange.Select` | 4 / 0.061 | Medium — native `writer.search` **plus** a range registry | Deferred |

**Native primitive measured (not inferred).** A probe against the 25.8.7.3 prebuilt proved: removing a paragraph
range through `XText::removeTextContent` deletes the text **and its paragraph mark** (`ALPHA/BRAVO/CHARLIE` →
`ALPHA/CHARLIE`, body `"ALPHA\nCHARLIE"`), records exactly **one** Undo action titled `Delete Paragraphs`, and
one Undo restores the paragraph in place. Two edge cases fix the contract: deleting the **only** paragraph is a
silent no-op (so the op must return `false` rather than claim success), and a **stale** paragraph range silently
deletes a *different* paragraph (so the shim must re-resolve by live index per call and never cache a range).
Because every delete shifts later indexes, multi-paragraph callers must delete from the highest index down —
zotero already does (`header.length - 1` downwards), and the live gate must prove that order.

**Why not `Push` first.** Despite equal weight, `Push`'s receiver in the corpus is an `ApiDocumentContent` /
`ApiParagraph` (e.g. `oDocument.Push(oParagraph)`, `oPara.Push(oHyperlink)`), so it needs a content-object model
with position semantics before it can do anything observable. `Delete` reuses the existing
`writerParagraphs()`/`paragraphIndexArg` idiom and the existing single command Undo context.

**Deliberately not done.** No `ApiRange.Delete` (needs the same range registry as `Search`), no tracked-changes
branch (the host has no track-revisions state; the shim refuses rather than silently producing an untracked
delete), and no `dist/` promotion — `dist/` stays `73e56d7c…` until the user explicitly promotes.

## Historical roadmap (not the active queue)

State on 2026-12-01 (afternoon): all live prototype stages are measured PASS against the relocated
LibreOffice 25.2.3.2 runtime — stage 1 (Writer+Calc panel), stage 3 (deck switches: `created=1
reattached=0 destroyed=0 disposed=0`), stage 4 (`executeMethod` round trip via the compiled-in
`LogTest` hook), stage 5 (`fill_ms=22`, watchdog TimeoutError, one-step Undo clears A1 — via a
`RangeUndoAction` because 25.2 `setDataArray` leaves a no-op undo action), and stage 7 (double kill:
reload, then recovery-exhausted + failure page, UNO alive). The saved-deck restoration crash is fixed
(deferred panel construction) and covered by `tests/repro_restore_deck_crash.py`. The old WebKitGTK
draft was deleted (R12). Sidebar docking remains `FAIL (seam)`; the undocked floating window is the
shipped path. `scripts/run_stage_tests.sh` is green; live stages run manually with `LO_PROGRAM` set.

The CI workflow `build-windows` runs only on manual dispatch (Actions → build-windows → Run workflow).

Current scope is Linux only. Windows, macOS, and cross-plugin compatibility phases are deferred. The Linux phase is required before any expansion.

## Current Linux task list

This historical checklist records earlier decisions. Use the numbered queue at the top for current work.

- [x] **Build inputs:** obtain QuickJS-ng 0.18.0 without committing prohibited third-party artifacts; generate UNO headers with the installed LibreOffice SDK and record the exact `cppumaker` command.
- [x] **CMake/linking:** select the Linux WebKitGTK sources consistently, add the required GTK/X11 pkg-config dependency, and make the Linux shared library land in `build/bin/pluginhost.so`.
- [x] **Native build:** configure and run CMake/Ninja; fix compile/link errors against the target LibreOffice SDK.
- [ ] **Embedding decision (blocked seam):** the repaired probe reaches child-window creation on LibreOffice 25.2.3.2 with `libvclplug_gtk3lo`, but measures `child XID none` under both Xvfb and Weston/XWayland. The compiled host keeps one WebKit view and uses an undocked `GtkWindow` when that handle is absent. Sidebar docking remains a measured native-handle/VCL seam failure, not a browser-backend defect. Qt/KDE and native Wayland remain deferred. Do not add a second browser backend.
- [x] **Packaging/install:** Linux-native pack/install/uninstall helpers and the OXT metadata are verified. Historical evidence records an official LibreOffice 25.2.3.2 Debian bundle under `/tmp/lo25fullroot`, a real isolated `org.example.pluginhost` install, and successful uninstall. **Recheck (2026-12-01):** the relocated runtime is present at `/tmp/lo25fullroot/opt/libreoffice25.2/program`; a fresh profile copy installed the current OXT with `scripts/install-linux.sh` and the panel logged `webhost|created` under LibreOffice 25.2.3.2. The repository installer still preflights LibreOffice >=7.6.
- [x] **URI callback exception boundary:** one guard starts after null URI/path validation and after `g_free(unescapedPath)`, and covers URI parsing, mapping lookup, URI unescaping, filesystem/resource lookup, stream allocation, and the associated free; unexpected exceptions finish exactly once with `plugin resource lookup failed`. Static contract and Linux gates pass. The ordinary failure path is now measured live: stage 10b's missing `pluginhost://` resource finishes once with `plugin resource not found`, then routes `load-failed` → `recovery-exhausted` → `failure-page` → `resource-failed` on both prebuilts (`/tmp/ph-engine/runs/25.2.3.2.NlTq`, `/tmp/ph-engine/runs/25.8.7.3.Nn8z`). The *unexpected-exception* branch (internal error, not a missing file) is still source-only.
- [x] **Deterministic Linux host mappings:** `WebHostLinux::mapFolder()` replaces an existing hostname mapping instead of accumulating duplicates, keeping navigation and URI serving on one root. Static hardening, stage, and native build gates pass. Live behavior is measured indirectly: every stage's page load is served through the mapped `<pluginId>.plugin.invalid` host and completes its handshake (stages 4/5), which requires navigation and URI serving to select the same root.
- [x] **Permission policy enforcement:** `hostPermissions` presence is now distinguished from absence. Missing keys grant only `document.read`, `document.edit`, and `menu`; declared lists narrow access, including an empty list; unknown permissions remain denied. The parser, protocol gate, Linux build, and stage checks pass.
- [x] **Linux WebKit view ownership:** `WebHostLinux::reparent()` now keeps a strong reference while removing/destroying the old container and completing plug or floating fallback, preventing a dangling view on a future successful reattach. Static hardening checks and the Linux build pass.
- [x] **Runtime hardening (protocol boundary):** malformed in-memory session keys are rejected before permission checks or document dispatch; context-menu URL construction uses the same validated split helper. The static contract, native build, consolidated stage gate, and `git diff --check` pass. Two-document session isolation is measured live (stage 8); **both halves** of renderer-vs-resource classification are now measured live — normal load (stage 10) and forced bad resource (stage 10b, item 38). *(Re-verified 2026-12-05, slice 43: `tests/check_linux_runtime_hardening.py` now asserts the invariant that **every** session-scoped handler — `onPageMessage`, `handleReady`, `handleCallCommand`, `handleCommandScript` — validates the key, instead of a hard-coded handler count, so the new `command` channel cannot ship an unvalidated path.)*
- [x] **Context-menu attachment guard:** panel construction registers a document interceptor only after a successful plugin/session attach, preventing an empty-session registration when plugin discovery or session-key validation exits early. `tests/check_context_menu_isolation.py` and the consolidated Linux gate pass.
- [x] **Permission parser regression:** the existing Linux C++ smoke now covers missing, empty, restricted, and mixed-type `hostPermissions` values; `scripts/run_stage_tests.sh` compiles and runs it as a dedicated gate.
- [x] **Saved-URL identity decision:** `pathToken()` now uses a deterministic bounded full-URL key. `legacyPathToken()` supports one-way migration when only the old directory exists; both old and new directories are preserved and logged when both exist. The POSIX smoke covers distinct/stable keys, long URLs, and the filesystem migration contract; live panel migration is measured (stage 9 PASS, `tests/test_stage9.py`).
- [x] **Migration directory guard:** saved-URL migration now considers only existing directories as migration roots and preserves explicit filesystem-error logging before attempting the rename. This avoids treating a regular file or an `error_code` failure as a usable data directory; live migration is measured (stage 9 PASS, `tests/test_stage9.py`).
- [x] **Restore-path deferral:** the panel now registers an `XDocumentEventListener` and builds the browser only on `OnNew`/`OnLoad`/`OnLoadFinished`, with a 1.5 s GTK fallback. Reason: with `LastActiveDeck=PluginHostDeck` the first WebKit page load inside LibreOffice's document-load stack aborted the web process (`Unspecified Application Error`, crash dump, `DisposedException` on close). Measured after the fix: `panel|defer-ready|OnNew` -> `webhost|created` -> `webhost|loaded` -> `protocol|contextMenu`, clean close, no dump; `tests/repro_restore_deck_crash.py` and `tests/test_stage1.py` (now also asserting `webhost|created`) pass. See `docs/REVIEW_2026-12-01.md`.
- [x] **Sole next bounded task — undocked live matrix and queue fix:** done 2026-12-01. Stage 7 covers renderer failure/recovery live; readiness queue flushes pre-ready posts (stage 4/5 handshake + commands). Two-document isolation is now measured live (stage 8 PASS, `stage8c.log`); the hello fixture doc-type mismatch is fixed (`doc_type` writer/calc probe in `tests/plugins/hello/code.js`, stages 4 and 5 re-measured PASS). Saved-URL migration is now measured live (stage 9 PASS, `stage9b.log`; fixed the ENOENT-is-not-a-query-failure defect it exposed), and renderer-vs-resource classification is now measured live on **both** sides: no misclassification on a healthy load (stage 10) and correct `resource-failed` (never `renderer_failed`) on a forced bad resource (stage 10b, item 38). Keep sidebar docking `FAIL (seam)`. Do not add a new browser backend, embedding architecture, or backend redesign.
- [x] **Linux CI gate:** `.github/workflows/build-linux.yml` now runs on `plugin-host-draft` pushes and pull requests, building, packaging, and running the existing source-only Linux gate. Live UNO stages remain explicitly local/manual because the runner uses LibreOffice 7.3.x.
- [ ] **Runtime matrix:** GTK3/X11 and GTK3/XWayland probe rows are measured `FAIL (seam)` for the current 25.2.3.2 runtime because no child X11 handle is exposed. Sidebar-docked browser/panel rows remain blocked, while undocked fallback rendering/reuse is measured. Keep GTK4, Qt/KDE, and native Wayland deferred rather than marking them unsupported without measurements.
- [x] **Evidence:** build commands, versions, artifact checks, packaging checks, and historical official LibreOffice 25.2.3.2 provisioning/install evidence are recorded in `docs/RESULTS.md`; the runtime recheck found the relocated LibreOffice 25.2.3.2 tree present and stage 1 was re-measured; sidebar embedding and the remaining live rows stay open on their own merits.
- [x] **Static gate consolidation:** `scripts/run_stage_tests.sh` now includes the Linux lifecycle, packaging, runtime-hardening, and prebuilt-helper checks; this is a measured gate, not live office validation.
- [x] **Prebuilt integrity:** remote HTTPS staging requires an explicit SHA-256; local `.so` staging may omit it.
- [x] **Harness portability:** `tests/harness.py` now accepts `LO_EXECUTABLE`, selects `soffice.exe` on Windows and `soffice` on Linux, refuses a display-less Linux start, and is covered by the consolidated static gate; full UNO stage execution remains unverified because the native embedding probe has no child handle, while the undocked live fallback is measured separately below.
- [x] **X11 host guard:** the compiled Linux backend refuses WebKit construction unless GTK is running on an X11 or XWayland display. A missing child XID uses the undocked-window path. This is a static/build gate only.
- [x] **Undocked UI evidence (historical):** live Calc on display `:0` logged plug rejection, `webhost|ready|mode=floating`, handshake, and `webhost|loaded`. `xwininfo` mapped `Plugin Host` at `960x720+10+45` after the floating window stopped inheriting the ~200px sidebar width. Same-document deck switches can reuse the window; a new unsaved document gets its own session (see stage 2 in [RESULTS](RESULTS.md)). Stage 1 (Writer + Calc panel creation) was re-measured on 2026-12-01 against the relocated runtime; rows not re-measured stay `NOT VERIFIED`; sidebar docking remains `FAIL (seam)`. The saved-deck restore abort was addressed by the document-load guard ([R8 evidence](REVIEW_2026-12-01.md)). That does not resolve the later 25.8 close/reopen failure in item 14.
- [x] **Installer test seam:** the Linux installer uses `PLUGINHOST_TEST_UNOPKG` for explicit stub-only checks; normal `UNOPKG` overrides no longer bypass the LibreOffice >=7.6 preflight.

---

## Phase 1: Linux browser implementation and first validation

**Goal:** implement and validate the Linux browser seam before platform-specific Windows work.

### Prerequisites
- Ubuntu LTS with LibreOffice and its SDK, CMake ≥ 3.20, Ninja, and a working X11 session.
- QuickJS-ng 0.18.0 and the selected WebKitGTK backend. The current implementation is WebKitGTK 4.1;
  CEF is not implemented and is not a current fallback.
- `SAL_USE_VCLPLUGIN=gtk3` and the isolated profiles described in `TEST_MATRIX_LINUX_MACOS.md`.

### Steps
1. Obtain or build a correctly relocated LibreOffice >=7.6 runtime and repeat the GTK3/X11 and XWayland
   probe. If no child handle is exposed, stop sidebar-docking expansion and record the native-handle/VCL seam as
   the blocking prerequisite. Do not reintroduce the removed WebKitGTK draft or add a second browser backend.
2. Implement Linux path resolution and the non-Windows panel handle path in `paths.cxx` and `plugin_panel.cxx`.
3. Build the shared library and generate UNO headers with the installed SDK.
4. Install the extension into an isolated profile and copy `tests/plugins/hello` into the plugin directory.
5. Run the supported Linux matrix rows for X11 and XWayland with gtk3. Record browser startup, panel rendering, GTK errors, and the VCL embedding mode used.
6. Run the Linux stage tests that apply to the backend and record each result in `RESULTS.md`.

**Done when:** the Linux implementation builds, the hello plugin renders in an isolated LibreOffice profile,
and matrix rows 1–4 have measured PASS/FAIL results.

**Record:** distro, desktop/session, LibreOffice and SDK versions, browser backend, compiler, each error fixed,
and the build and startup times in `RESULTS.md`.

---
## Phase 2: Windows build and packaging

After Linux rows 1–4 have measured results, prepare the Windows build machine.

1. Install Visual Studio 2022, LibreOffice with its SDK, CMake, Ninja, QuickJS-ng and WebView2.
2. Run `scripts\\gen_uno_headers.ps1` and verify the generated UNO headers.
3. For source builds, run `scripts\\build.ps1`, fix compile errors, then run `scripts\\pack.ps1`. If a compatible library is already available, use `scripts\\install-prebuilt.ps1` instead to skip CMake/SDK/QuickJS compilation.
4. Install the OXT into an isolated Windows profile and verify `unopkg list` plus the initial `panel|created` log line.

**Done when:** the Windows DLL and OXT build successfully and the extension installs without errors.

---

## Phase 3: Stage tests 1–7 (Windows)

Run each stage on Writer and on Calc. Log lines come from `log.cxx`, format `area|event|detail`.

| Stage | What to do | Pass when | Log evidence |
|---|---|---|---|
| 1 Panel | Open the "Plugin Host" deck | Panel area appears, no crash | `panel|created` |
| 2 Render | Same | `hello` page visible inside the panel; resizing the sidebar resizes the page | `webhost|created`, `webhost|ready` |
| 3 Keep-alive | Switch to another deck and back 20× | No reload (page counter keeps increasing); memory stable ±10 MB | `panel|disposed`, `webhost|reattached`, no second `webhost|created` |
| 4 Handshake | Open the deck with `PLUGINHOST_TEST_MODE=1` | `init` reaches the plugin; `GetSelectedText` returns (fixture reports via `LogTest`) | `protocol|handshake` |
| 5 Command | Test mode in Calc: the fixture fills A1:CV100 (10 000 cells) | `cmd_fill` < 1 s; one Ctrl+Z undoes everything; `cmd_timeout` shows the watchdog stopped the infinite loop and the document is unchanged | `command|ok`, `command|timeout` |
| 6 Two versions | Install the same `.oxt` on the previous LO stable | Stages 1–5 pass unchanged | — |
| 7 Crash recovery | Kill `msedgewebview2.exe` (renderer, then browser) in Task Manager | Page reloads, or the browser is recreated, within 3 s; LibreOffice stays up | `webhost|process_failed`, `webhost|renderer_failed` |

Manual checks for this phase:
- Context menu: right-click in Writer/Calc shows the plugin entry within 300 ms (criterion 7); clicking it shows the
  `onContextMenuClick` result in the plugin (`ctxmenu|click`).
- Sidebar docked left and right; floating sidebar; 150 % and 200 % scaling.
- IME input (e.g. Japanese) inside the plugin page.
- NVDA reads the plugin page (WebView2 exposes UIA itself; the panel's `createAccessible` returns empty).
- Two documents open at once: each has its own panel; closing one doesn't break the other.

**Done when:** `RESULTS.md` has a measured value or PASS/FAIL for each criterion on Windows.

---

## Phase 4: Fixes found in phases 1–3

Not knowable in advance. Rules:
- Every fix gets a test, or a log line that proves it.
- If stage 3 or 7 fails because of the parking window, the fallback is to destroy and recreate the browser on
  `release`, keeping the plugin's JS state in the host (slower deck switch, simpler lifetime).
- If the context menu misses the 300 ms target, move the item list to a cached `ActionTriggerContainer`
  that is built once after `init`.

---

## Phase 5: Compatibility with real ONLYOFFICE plugins

1. Pick 3 unmodified plugins from `ONLYOFFICE/sdkjs-plugins`: one simple (e.g. "hello world"), one that uses
   `callCommand` heavily (e.g. "translator" or "typograf"), one with a context menu.
2. Install each into the plugins folder and record what breaks (missing `executeMethod` names, missing `Api`
   methods, unsupported config keys).
3. **Permission policy decision.** The parser and protocol gate now apply the ADR-002 defaults when `hostPermissions` is absent; declared lists narrow access, including an explicit empty list.
   Options:
   - A: missing `hostPermissions` means the ADR-002 default set (`document.read`, `document.edit`, `menu`).
   - B: ask the user once per plugin on first use, and remember the answer in the plugin's data dir.
   - C: derive permissions from the ONLYOFFICE config (`isSystem`, `isViewer`, `EditorsSupport`).
   Decision: ADR-002 option A is implemented; declared lists narrow the default set and unknown permissions are denied.
4. Grow the `Api` shim and the `executeMethod` table by measured need. Only add what the 3 plugins call.
5. Dynamic context menu items (changing per selection): implement only if one of the 3 plugins needs it.

Status 2026-12-01: DONE for the measured surface — 3 real plugins load clean (Writer+Calc), and the
inventoried interaction-method surface (6 methods) is implemented and measured (`docs/RESULTS.md` slices 1-3,
probe plugin `tests/plugins/probe-real`, gate `tests/test_stage14.py`). The only un-automated path is a manual
context-menu click-through.
**Done when:** 3 real plugins run, or each failure is listed with its cause.

---

## Phase 6: Known gaps (do after Linux and Windows validation is green)

| Gap | Fix | Size |
|---|---|---|
| Panel is blank when the plugin stopped or failed to load | Show a native "Plugin stopped — Reload" label in the panel window | S |
| Missing WebView2 Runtime is only logged | Same label with a download link to the Evergreen runtime | S |
| One browser process tree per plugin (~100 MB+ each) | Share one `ICoreWebView2Environment` across plugins (one browser process, one renderer per plugin). Only after stage 7 passes, so crash recovery is measured first | M |
| Hand-written JSON parser `json_mini` | Replace with `JS_ParseJSON` / `JS_JSONStringify` from QuickJS | S |
| Plugins are installed by copying folders | `unopkg`-style install of plugin zip into the plugins root; delete the plugin's data dir on removal | M |

---

## Phase 7: macOS (criteria 1 and 8)

See `TEST_MATRIX_LINUX_MACOS.md`.
1. `WKWebView` as a child of the `NSView` returned by `nativeWindowHandle`.
2. Reuse `WebHost`, `ProtocolAdapter`, `CommandEngine` and `runtime.js`; only `webhost_macos.mm` is new.

---

## Phase 8: Decision

Write `ADR-001` (go / no-go for the plugin market on this architecture) using the `RESULTS.md` numbers. It must
cover memory per plugin, deck-switch time, command throughput, crash isolation and the compatibility rate from
phase 5.

---

## Housekeeping

- `C:\Oracle\lo`: `PLAN_BUILD_WINDOWS.md`, `PLAN_PROTOTYPE_P1_HAIKU.md` and the edited `AGENTS.md` are still
  uncommitted. Commit them locally only; the `lo-plugins` branch holds LibreOffice core and must never be pushed.
  Copy any document that needs publishing to the docs-only `lo-plugins-docs` branch.
- Never commit `third_party/` or `.claude/settings.local.json`.
- To run the CI build: Actions → build-windows → Run workflow on `plugin-host-draft`.
