# Plugin host prototype P-1: detailed plan for the remaining work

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

This is the authoritative open-task list for the current Linux-only scope. Items are ordered by dependency;
do not make runtime claims until the build and packaging gates are green.

- [x] **Build inputs:** obtain QuickJS-ng 0.18.0 without committing prohibited third-party artifacts; generate UNO headers with the installed LibreOffice SDK and record the exact `cppumaker` command.
- [x] **CMake/linking:** select the Linux WebKitGTK sources consistently, add the required GTK/X11 pkg-config dependency, and make the Linux shared library land in `build/bin/pluginhost.so`.
- [x] **Native build:** configure and run CMake/Ninja; fix compile/link errors against the target LibreOffice SDK.
- [ ] **Embedding decision (blocked seam):** the repaired probe reaches child-window creation on LibreOffice 25.2.3.2 with `libvclplug_gtk3lo`, but measures `child XID none` under both Xvfb and Weston/XWayland. The compiled host keeps one WebKit view and uses an undocked `GtkWindow` when that handle is absent. Sidebar docking remains a measured native-handle/VCL seam failure, not a browser-backend defect. Qt/KDE and native Wayland remain deferred. Do not add a second browser backend.
- [x] **Packaging/install:** Linux-native pack/install/uninstall helpers and the OXT metadata are verified. Historical evidence records an official LibreOffice 25.2.3.2 Debian bundle under `/tmp/lo25fullroot`, a real isolated `org.example.pluginhost` install, and successful uninstall. **Recheck (2026-12-01):** the relocated runtime is present at `/tmp/lo25fullroot/opt/libreoffice25.2/program`; a fresh profile copy installed the current OXT with `scripts/install-linux.sh` and the panel logged `webhost|created` under LibreOffice 25.2.3.2. The repository installer still preflights LibreOffice >=7.6.
- [x] **URI callback exception boundary:** one guard starts after null URI/path validation and after `g_free(unescapedPath)`, and covers URI parsing, mapping lookup, URI unescaping, filesystem/resource lookup, stream allocation, and the associated free; unexpected exceptions finish exactly once with `plugin resource lookup failed`. Static contract and Linux gates pass. Live callback behavior remains unverified.
- [x] **Deterministic Linux host mappings:** `WebHostLinux::mapFolder()` replaces an existing hostname mapping instead of accumulating duplicates, keeping navigation and URI serving on one root. Static hardening, stage, and native build gates pass; live panel behavior remains unverified.
- [x] **Permission policy enforcement:** `hostPermissions` presence is now distinguished from absence. Missing keys grant only `document.read`, `document.edit`, and `menu`; declared lists narrow access, including an empty list; unknown permissions remain denied. The parser, protocol gate, Linux build, and stage checks pass.
- [x] **Linux WebKit view ownership:** `WebHostLinux::reparent()` now keeps a strong reference while removing/destroying the old container and completing plug or floating fallback, preventing a dangling view on a future successful reattach. Static hardening checks and the Linux build pass.
- [x] **Runtime hardening (protocol boundary):** malformed in-memory session keys are rejected before permission checks or document dispatch; context-menu URL construction uses the same validated split helper. The static contract, native build, consolidated stage gate, and `git diff --check` pass. Live renderer-vs-resource classification and two-document isolation remain unverified.
- [x] **Context-menu attachment guard:** panel construction registers a document interceptor only after a successful plugin/session attach, preventing an empty-session registration when plugin discovery or session-key validation exits early. `tests/check_context_menu_isolation.py` and the consolidated Linux gate pass.
- [x] **Permission parser regression:** the existing Linux C++ smoke now covers missing, empty, restricted, and mixed-type `hostPermissions` values; `scripts/run_stage_tests.sh` compiles and runs it as a dedicated gate.
- [x] **Saved-URL identity decision:** `pathToken()` now uses a deterministic bounded full-URL key. `legacyPathToken()` supports one-way migration when only the old directory exists; both old and new directories are preserved and logged when both exist. The POSIX smoke covers distinct/stable keys, long URLs, and the filesystem migration contract; live panel migration remains unverified.
- [x] **Migration directory guard:** saved-URL migration now considers only existing directories as migration roots and preserves explicit filesystem-error logging before attempting the rename. This avoids treating a regular file or an `error_code` failure as a usable data directory; live migration remains unverified.
- [x] **Restore-path deferral:** the panel now registers an `XDocumentEventListener` and builds the browser only on `OnNew`/`OnLoad`/`OnLoadFinished`, with a 1.5 s GTK fallback. Reason: with `LastActiveDeck=PluginHostDeck` the first WebKit page load inside LibreOffice's document-load stack aborted the web process (`Unspecified Application Error`, crash dump, `DisposedException` on close). Measured after the fix: `panel|defer-ready|OnNew` -> `webhost|created` -> `webhost|loaded` -> `protocol|contextMenu`, clean close, no dump; `tests/repro_restore_deck_crash.py` and `tests/test_stage1.py` (now also asserting `webhost|created`) pass. See `docs/REVIEW_2026-12-01.md`.
- [x] **Sole next bounded task — undocked live matrix and queue fix:** done 2026-12-01. Stage 7 covers renderer failure/recovery live; readiness queue flushes pre-ready posts (stage 4/5 handshake + commands). Two-document isolation is now measured live (stage 8 PASS, `stage8c.log`); the hello fixture doc-type mismatch is fixed (`doc_type` writer/calc probe in `tests/plugins/hello/code.js`, stages 4 and 5 re-measured PASS). Saved-URL migration is now measured live (stage 9 PASS, `stage9b.log`; fixed the ENOENT-is-not-a-query-failure defect it exposed), and renderer-vs-resource classification has its live no-misclassification row (stage 10 PASS, `stage10a.log`). Keep sidebar docking `FAIL (seam)`. Do not add a new browser backend, embedding architecture, or backend redesign.
- [x] **Linux CI gate:** `.github/workflows/build-linux.yml` now runs on `plugin-host-draft` pushes and pull requests, building, packaging, and running the existing source-only Linux gate. Live UNO stages remain explicitly local/manual because the runner uses LibreOffice 7.3.x.
- [ ] **Runtime matrix:** GTK3/X11 and GTK3/XWayland probe rows are measured `FAIL (seam)` for the current 25.2.3.2 runtime because no child X11 handle is exposed. Sidebar-docked browser/panel rows remain blocked, while undocked fallback rendering/reuse is measured. Keep GTK4, Qt/KDE, and native Wayland deferred rather than marking them unsupported without measurements.
- [x] **Evidence:** build commands, versions, artifact checks, packaging checks, and historical official LibreOffice 25.2.3.2 provisioning/install evidence are recorded in `docs/RESULTS.md`; the runtime recheck found the relocated LibreOffice 25.2.3.2 tree present and stage 1 was re-measured; sidebar embedding and the remaining live rows stay open on their own merits.
- [x] **Static gate consolidation:** `scripts/run_stage_tests.sh` now includes the Linux lifecycle, packaging, runtime-hardening, and prebuilt-helper checks; this is a measured gate, not live office validation.
- [x] **Prebuilt integrity:** remote HTTPS staging requires an explicit SHA-256; local `.so` staging may omit it.
- [x] **Harness portability:** `tests/harness.py` now accepts `LO_EXECUTABLE`, selects `soffice.exe` on Windows and `soffice` on Linux, refuses a display-less Linux start, and is covered by the consolidated static gate; full UNO stage execution remains unverified because the native embedding probe has no child handle, while the undocked live fallback is measured separately below.
- [x] **X11 host guard:** the compiled Linux backend refuses WebKit construction unless GTK is running on an X11 or XWayland display. A missing child XID uses the undocked-window path. This is a static/build gate only.
- [x] **Undocked UI evidence (historical):** live Calc on display `:0` logged plug rejection, `webhost|ready|mode=floating`, handshake, and `webhost|loaded`. `xwininfo` mapped `Plugin Host` at `960x720+10+45` after the floating window stopped inheriting the ~200px sidebar width. A later live run reused that same window across deck switch, document close, and new document. Stage 1 (Writer + Calc panel creation) was re-measured on 2026-12-01 against the relocated runtime; rows not re-measured stay `NOT VERIFIED`; sidebar docking remains `FAIL (seam)`. Opening a document with `PluginHostDeck` saved as the last active deck aborts the WebKit web process (open defect, `docs/REVIEW_2026-12-01.md`).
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
