# Test matrix: Linux and macOS (for a person to run)

Status: DRAFT. Linux is the only current implementation and validation target. The Linux WebKitGTK/X11 backend, native shared-library build, packaging, and isolated install/uninstall are measured, while live LibreOffice matrix criteria remain NOT VERIFIED. macOS is deferred.

## Linux first
1. Install LibreOffice and its SDK on Ubuntu LTS, with X11 and gtk3 available.
2. Build `pluginhost.so` with `src/CMakeLists.txt`; QuickJS/UNO preparation, the full native build, WebKitGTK/X11 syntax, and POSIX path/plugin smoke are measured locally.
3. The current browser backend is WebKitGTK 4.1. Validate its main-loop and parent-widget integration before treating GTK3 as supported; the current GtkPlug/XID path is not valid for the default GTK3 VCL widget.
4. Run only the supported X11/XWayland rows after the embedding seam is proven. GTK4 and native Wayland are deferred.
5. Keep macOS preparation deferred until Linux rows 1–4 have measured results.

## Matrix

| # | OS | Session / backend | LibreOffice | Criterion | Result (PASS / FAIL / NOT VERIFIED) | Notes and log file |
|---|---|---|---|---|---|---|
| 1 | Ubuntu LTS | X11, `SAL_USE_VCLPLUGIN=gtk3` | branch A | 1 | | |
| 2 | Ubuntu LTS | XWayland (`GDK_BACKEND=x11`), gtk3 | branch A | 1 | | |
| 3 | Ubuntu LTS | X11, gtk3, supported parent-widget seam | branch A | 8 | | record `GLib-GObject-WARNING` and `Gtk-ERROR` lines |
| 4 | Ubuntu LTS | XWayland (`GDK_BACKEND=x11`), gtk3, supported parent-widget seam | branch B | 8 | | record embedding mode and GTK errors |
| 5 | macOS x64 | WKWebView | branch A | 1 | | |
| 6 | macOS arm64 | WKWebView | branch A | 1 | | |

## Steps for each row
1. Install the extension into an isolated profile with `bash scripts/install-linux.sh --profile <path>/profile-A --oxt dist/pluginhost-linux_x86_64.oxt`; this performs the >=7.6 preflight and does not use `--shared`.
2. Run the Linux-compatible stage helpers with `PLUGINHOST_LOG` set and `PLUGINHOST_TEST_MODE=1`, using the selected runtime's Python/UNO environment. The current `tests/test_stage*.py` files are Windows-oriented and remain skipped until ported.
3. Copy the log to `logs/` and fill the row.

## Manual checks on Windows (not automated)
- Context menu (criterion 7): right-click in Writer; "Hello from plugin" appears; `ctxmenu|requested` -> `ctxmenu|returned` <= 300 ms over 20 runs (median).
- Clicking the context menu item: not implemented in this draft (see `src/context_menu.hxx`).
- Docking: drag the sidebar between left and right; the panel must not restart the plugin.
- High DPI, IME, screen reader: measure and record in `RESULTS.md` under "additional measurements".
