# Linux live test matrix

Target: Linux x86_64, prebuilt LibreOffice, GTK3 VCL on X11 (Xvfb in the gates). Open **Plugin Host** from the sidebar; the plugin runs in a separate WebKitGTK window. Sidebar docking is not a prerequisite for these tests.

## Measured on the same hooks-off candidate

Private OXT SHA-256: `203a2c2fbfe7295377114fc990c548b831c8c0c688e351bfa91000a2403fcd44`. [Results and run receipts](RESULTS.md#linux-oxt-loader-paths) identify the artifact, runtime and profiles.

| Gate | 25.2.3.2 | 25.8.7.3 | Required observation |
|---|---|---|---|
| Pinned upstream Serbian Text Converter, physical Calc **Convert to Latin** click | PASS | PASS | B2 changes from `Жена` to `Žena`; C2 stays the formula `="Жена"`. D2:E2 remain unchanged. One Undo restores the original cells; one Redo replays the conversion. |
| Same plugin, physical Writer **Convert to Latin** clicks | PASS | PASS | Both leading- and trailing-paragraph-mark selections convert `Жена` to `Žena` between `KEEP` and `AFTER`. Each conversion round-trips with one Undo/Redo. Accessibility warnings remain (see results). |
| Pinned upstream Date Picker, physical **Insert date** in ISO format | TIMEOUT after command OK; persistence unverified | PASS | B3:D3 contain numeric ISO dates; one Undo restores originals. Reopened ODS preserves dates, formatting, notes and E3 formula. |
| Bundled `GetSelectedText` fixture, seven documents opened by same-profile Office IPC | PASS | PASS | All four Calc and three Writer content assertions pass in one profile, then Office exits cleanly. One isolated case or seven handshakes is not equivalent. |
| Forced worker delivery and cancellation (separate lifecycle probe) | PASS | PASS | Disposing the first panel cancels its pending delivery; only the survivor creates a browser and handshakes. This does not measure SolarMutex ownership. |

**Promotion remains on hold.** The passing actions do not resolve the remote-UNO reopen crash or the separate Writer shutdown crash ([item 102 evidence](RESULTS.md#writer-smart-replacement-on-linux)). They do not qualify other plugin actions or backends.

## Repeat a GTK3/X11 row

From the repository root, define the [existing `run_action` helper and GTK3/X11 environment](RESULTS.md#earlier-baseline-three-unmodified-writer-actions-linux-2026-12-01) without running its Stage 15 example. Set `LO_PROGRAM` to the chosen prebuilt's program directory and `PH_OXT` to the candidate's absolute path, **not** the default `dist/` package. The helper uses that Office's libraries, Python and unopkg, a fresh profile and a private Xvfb/D-Bus session per run. Use free UNO ports.

```bash
export LO_PROGRAM PH_OXT
sha256sum "${PH_OXT:?set the candidate OXT path}"
unset PLUGINHOST_TEST_MODE PLUGINHOST_API_DIR AT_SPI_BUS_ADDRESS

# Unmodified plugin: ONLYOFFICE/onlyoffice.github.io at 82f3349aaa9d6baa7201a4bf309d0763afd23cb8
export PLUGINHOST_PLUGINS_DIR="${MARKETPLACE_CHECKOUT:?set the pinned checkout path}/sdkjs-plugins/content"
PLUGINHOST_PLUGIN=serbian-text-converter PLUGINHOST_PORT=39491 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_upstream_serbian_converter.py
PLUGINHOST_PLUGIN=serbian-text-converter PLUGINHOST_PORT=39494 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_upstream_serbian_converter.py --writer
PLUGINHOST_PLUGIN=datepicker PLUGINHOST_PORT=39501 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_upstream_datepicker.py --iso-format

export PLUGINHOST_PLUGINS_DIR="$PWD/tests/plugins"
PLUGINHOST_PLUGIN=get-selected-text PLUGINHOST_PORT=39492 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_get_selected_text.py
PLUGINHOST_PLUGIN=hello PLUGINHOST_PORT=39493 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_panel_worker_delivery.py
```

For the IPC row, omit `--case` (single-case diagnostic) and `--open=uno` (remote-open reproducer). Record the OXT hash, Office version, content/Undo observations, exit status, profile dumps and the helper's `live.capture` and `host.log` in [RESULTS](RESULTS.md). Preserve failed attempts separately.

## Outside these passes

- **Sidebar docking: FAIL on the probed seam.** On 25.2.3.2 neither GTK3/X11 nor GTK3/XWayland exposed the required child XID. GTK3/X11 (24.2.7.2), kf5/Qt5 (Xvfb and the real display `localhost:10.0`), gen/X11, GTK3 under native Wayland (headless weston) and GTK4/X11 all returned `a-no-handle` (no KDE session, so Qt/KDE is unqualified). This [embedding probe](SPIKE_EMBEDDING.md) is not an XWayland action pass.
- **Not qualified here:** undocked XWayland plugin actions, GTK4, native Wayland and Qt/KDE. Windows and macOS are outside the [active Linux plan](PLAN_NEXT.md).
