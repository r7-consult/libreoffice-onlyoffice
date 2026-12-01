# Progress: prototype P-1 (option A+)

Plan: Linux implementation and validation tracked in this document and `docs/RESULTS.md`.

Status words:
- **DRAFT (not fully integrated)**: code is written and targeted checks may pass, but full LibreOffice integration is not verified.
- **NODE-TESTED**: pure JavaScript, tested with node here.
- **NOT STARTED**: no code.

Current scope: Linux implementation, packaging, and runtime validation only. Windows, macOS, and cross-plugin compatibility work are deferred.

| Stage | Status | Notes |
|---|---|---|
| 0 Environment | PARTIAL | Linux tools and inputs are available and measured, including CMake 4.5.1, Ninja 1.13.2, QuickJS-ng 0.18.0, the LibreOffice SDK, and an official LibreOffice 25.2.3.2 runtime. Windows MSVC/WebView2 remains unavailable in this environment. See `BLOCKED.md`. |
| 1 Skeleton and empty panel | DRAFT | `src/component.cxx`, `panel_factory.*`, `plugin_panel.*`, `extension/*.xcu`. Sidebar/Factories XML modelled on `officecfg/.../Sidebar.xcu` and `odk/examples/cpp/custompanel`; not tested in a running LibreOffice. |
| 2 WebView2 in panel | DRAFT | `webhost.hxx`, `webhost_win.*` (WebView2 1.0.4370.26, static loader, hand-written COM callbacks). Logs every 5th page message as `webhost|tick`. Not logged: `navigated|title=PROBE` (not implemented). |
| 3 Lifecycle without restart | DRAFT | `host_service.*`: sessions outlive the panel; `acquire` reattaches, `release` hides. `test_stage3.py`. |
| 4 Protocol adapter and runtime | NODE-TESTED (JS) + DRAFT (C++) | `extension/content/runtime.js` passes `tests/test_runtime.js`. C++: `protocol_adapter.*`, `plugin_config.*`, `json_mini.*`, `document_bridge.*` (Writer: GetSelectedText, PasteText, LogTest). `test_stage4.py`. Test fixture `tests/plugins/hello`. |
| 5 CommandEngine, QuickJS, Api | NODE-TESTED (shim) + DRAFT (C++) | `command_engine.*` (QuickJS-ng, watchdog, undo rollback on failure), `api_bridge.cxx` (native operations), `extension/js/api_shim.js` passes `tests/test_api_shim.js` (ten public Api methods). `test_stage5.py` (fill time, Undo, TimeoutError). |
| 6 Context menu | DRAFT | `context_menu.*`: interceptor reads a cache set by the page; attaches to the document active at panel creation only. Click handling NOT implemented. Timing needs a manual right-click (`test_stage6.py` checks attach and items only). |
| 7 Renderer failure isolation | DRAFT | `webhost_win.cxx` ProcessFailed handler -> `HostService::markFailed`; restart happens on the next panel attach. `test_stage7.py` kills WebView2 processes of the plugin data folder. Panel does not show a "stopped" message yet. |
| 8 Two LibreOffice versions | DRAFT (scripts only) | `scripts\install.ps1`, `run_all.ps1` take the profile. LibreOffice not available here, so nothing ran. |
| 10 Linux implementation and validation | PARTIAL | `src/webhost_linux.cxx` is the measured Linux backend; POSIX paths, plugin scanning, native build, packaging, and static runtime-hardening checks are measured. The old WebKitGTK draft file was removed (R12). The official LibreOffice 25.2.3.2 runtime passes startup and isolated OXT install/uninstall. The GTK3 embedding probe reaches child-window creation but reports no X11 handle under both Xvfb and XWayland, so live browser/panel validation remains blocked. |
| 11 RESULTS.md | PARTIAL | `docs/RESULTS.md` records native build, packaging, official runtime provisioning, real install/uninstall, and measured GTK3/X11 plus GTK3/XWayland no-handle results; live runtime criteria remain NOT VERIFIED. |

## Known gaps in the draft
- The measured Linux backend (`src/webhost_linux.cxx`), path/plugin smoke, and full CMake/Ninja build pass locally. The old WebKitGTK draft was removed (R12). QuickJS-ng and generated UNO headers are ignored build inputs; packaging, supported embedding, and LibreOffice runtime remain open.
- The current GtkPlug/XID approach is not verified for the default GTK3 VCL widget; do not claim GTK3 support until the host-widget seam or an explicitly supported VCL/session combination is proven.
- Linux-native build and pack helpers are measured locally. The repository installer still preflights LibreOffice >=7.6, while the separately provisioned official 25.2.3.2 runtime was used for real isolated install/uninstall. The PowerShell scripts are not a Linux execution path.
- `scripts/run_stage_tests.sh` now runs the Linux static source/packaging checks after JavaScript and Python syntax checks, so one local/CI gate covers the measured Linux contracts. It still skips live office stages until a compatible LibreOffice and Linux runtime harness are available.
- `tests/check_host_service_lifecycle.py` provides a source-level regression guard for first acquire/create, release/reattach, failed-session recreation, and per-plugin callback/data-directory isolation. It does not replace live LibreOffice/WebKit validation.
- Runtime-hardening static checks and the native build are measured. Linux classifies ordinary WebKit `load-failed` events separately from `web-process-terminated` events. The failure handler is guarded. A renderer termination reloads the same view once; only a repeated termination posts `markFailed` to the existing main-thread queue. API stops and ordinary load failures do not. The URI exception boundary starts after path unescaping and does not call `m_onFailure`. Session keys are `pluginId|document` from the frame model URL; unsaved documents share `untitled`. Live evidence remains open for renderer-vs-resource failure behavior and two-document isolation. URI decoding, page-ready logging, and callback exception safety are statically implemented, not runtime verified. The Linux installer preflights LibreOffice >=7.6 before invoking `unopkg`; the measured official 25.2.3.2 runtime passes the isolated install/uninstall path.
- `cppumaker` arguments in `scripts/gen_uno_headers.ps1` are assumed (see `BLOCKED.md`).
- `ContextMenuInterceptorAction_EXECUTE_MODIFIED`, `ActionTrigger` property names and `XUndoManager::getAllUndoActionTitles` are assumed from the IDL; confirm in `offapi`.
- `rtl_getGlobalProcessId` and `XSystemDependentWindowPeer::getWindowHandle` usage: confirm the byte layout on Windows.
- Review 3 (see REVIEW_AND_PLAN.md): 8 defects fixed after checking against LibreOffice source, quickjs.h and WebView2.h (window handle Any, LayoutSize, ActionTrigger factory, QuickJS interrupt signature, EventRegistrationToken, Writer tables, deck icon, export macro).
- Review 2 (see REVIEW_AND_PLAN.md): build chain fixed (QuickJS via upstream CMake, mscx ABI, i-prefixed libs, passive registration, cppumaker from office program dir); ONLYOFFICE-compatible runtime (callbacks, Asc.scope, AddContextMenuItem).
- FIXED in draft (still uncompiled): raw `this` in callbacks (alive flag); undo limit (unique undo context title); browser dying with the panel window (parking window); renderer failure handling by kind; panel resize; WebView2 runtime missing is logged as `webhost|runtime_missing`.
- Plugin pages now load from `https://<plugin-folder>.plugin.invalid/` (virtual host mapping, needs WebView2 Runtime >= 1.0.774). Plugin folder names must be valid host labels (letters, digits, `-`); `test_stage*` use `hello`, which qualifies.
- Context menu click: `src/menu_dispatch.cxx` + `extension/ProtocolHandler.xcu` deliver `onContextMenuClick {id}` to the page. DRAFT; the `ProtocolHandler.xcu` schema and `XDispatchProvider` registration are assumed, verify in the SDK.
- Plugin install: `scripts\install.ps1` installs the OXT only; plugin packages are copied to `%LOCALAPPDATA%\PluginHost\plugins` (or `PLUGINHOST_PLUGINS_DIR`) by hand. No installer yet.
- Permissions (draft): `config.json` field `hostPermissions` (`document.read`, `document.edit`, `menu`) gates executeMethod, callCommand and contextMenu; denied calls log `protocol|denied` and return `PermissionDenied`. Real ONLYOFFICE plugins have no such field, so a host-side policy/prompt is needed before running third-party plugins.
- Context menu is attached through the `Frame` argument of the panel, once per controller (multi-document). Not tested.
- Not implemented: panel "stopped" view, UNO service registration of HostService (it is a C++ singleton in the prototype).

- 2026-11-28: Linux moved ahead of Windows in `docs/PLAN_NEXT.md`; native build and static runtime-hardening checks are measured, including callback exception guards. The initial GTK3/X11-under-Xvfb embedding spike returned no child XID.
- 2026-11-29: The embedding probe was repaired to prefer the selected relocated LibreOffice UNO runtime, eliminating the false URP-disposal transport failure. Official LibreOffice 25.2.3.2 now passes startup and isolated install/uninstall; the probe measures `child XID none` under both GTK3/Xvfb and GTK3/XWayland. Live browser/panel runtime tests remain blocked by the missing host-widget handle.

### Prebuilt packaging (available)

A native build is no longer required to create an OXT when a compatible library is already available. Stage a local artifact or download one over HTTPS; the helper verifies an optional SHA-256, copies it to `build/bin`, and invokes the existing packer:

```bash
bash scripts/install-prebuilt-linux.sh --local-path /tmp/pluginhost.so
bash scripts/install-prebuilt-linux.sh --url https://example.org/pluginhost.so --sha256 <64-hex-digest>
# Stage only, without creating an OXT yet
bash scripts/install-prebuilt-linux.sh --local-path /tmp/pluginhost.so --skip-pack
```

This skips CMake, LibreOffice SDK/header generation, QuickJS, and compiler setup. It does not validate ABI compatibility or replace the full source-build path.
