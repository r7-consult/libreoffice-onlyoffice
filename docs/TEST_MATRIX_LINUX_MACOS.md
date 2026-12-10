# Linux live test matrix

Target: Linux x86_64, prebuilt LibreOffice, GTK3 VCL on X11 (Xvfb in the gates). Open **Plugin Host** from the sidebar; the plugin runs in a separate WebKitGTK window. Sidebar docking is not a prerequisite for these tests.

For the **7.5.3.2 branch**, see the [target package and action results](RESULTS.md#linux-target-7532). The tables below describe other packages and are not evidence for 7.5.3.2.

**AlterOffice 2026.2.1.1 / explicitly selected Qt5:** on OXT `e087739f…`, Writer Hello World passed the two-document File → Close cycle and File → Quit; Impress Slider Diagram showed the missing-entry error without a handshake. Both exited 0 with no new profile dumps. [Artifact and receipts](RESULTS.md#adr-004-hello-world-и-штатный-выход-writer-на-исправленном-oxt). Remote UNO document close is a separate failing path.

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

## Current artifact: rows to carry forward or measure

For `9c078c3b4fd21baedf075d65f6c48a97d23d053f26d027c09e157da8215ddda9`, the physical Date Picker
ISO flow passed through Undo and ODS reopen on 25.8.7.3, 25.2.3.2 (four runs) and separately on 24.2.7.2.
The updated frame-dispatched seven-document IPC
gate **passed on 25.8.7.3 and 25.2.3.2** in reused test profiles. On 25.2 the first attempt failed
before opening a document; the pass used the local XWayland display `:0` after a visible Calc window
preflight ([receipts](RESULTS.md#linux-runtime-bring-up-on-libreoffice-2427-2026-12-08)). The
first 25.8 ISO attempt was blocked before the click by an unavailable AT-SPI bus; the pass used
private Xvfb/D-Bus. On 25.8 the Serbian Calc click retry also failed before conversion. Separate
tree probes found the expected enabled button in one run and disabled `Convert` in another. In a
paired no-click comparison, stable B2 enabled `Convert to Latin`; stable B2:C2 showed `No text
selected` and disabled `Convert`. Neither probe qualifies the action. The Serbian
Converter and forced-worker rows remain open on this hash. See the [current queue](PLAN_NEXT.md#current-queue-2026-12-08).

**Cursor candidate `622897dc76e3a5440842c9b48e52f1ee0164b7e6b62232bc867500ca50af51ca`:**
all five rows in the table above passed on **both 25.2.3.2 and 25.8.7.3**, including the physical
Serbian Calc B2:C2 action with formula preservation and Undo/Redo, and the Date Picker ODS reopen.
The separate active-cell gate proved the cursor can be the rightmost cell of the selection. See
[capture paths, first failures and content assertions](RESULTS.md#calc-cursor-inside-a-selection-and-serbian-converter-candidate-2026-12-08).
Promotion remains on hold (item 102).

**Writer Text Highlighter, same `622897dc…` candidate:** physical **Apply** and **Revert** passed on
25.2.3.2 and 25.8.7.3. The selected span went cyan → yellow → cyan, document language went
en-US → fr-FR → en-US, and the unselected duplicate, proofing language and prior typing edit survived.
[Receipts](RESULTS.md#writer-text-highlighter-physical-apply-and-revert-on-a-selected-span).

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
PLUGINHOST_PLUGIN=texthighlighter PLUGINHOST_PORT=39621 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_upstream_text_highlighter.py
PLUGINHOST_PLUGIN=datepicker PLUGINHOST_PORT=39501 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_upstream_datepicker.py --iso-format

export PLUGINHOST_PLUGINS_DIR="$PWD/tests/plugins"
PLUGINHOST_PLUGIN=get-selected-text PLUGINHOST_PORT=39492 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_get_selected_text.py
PLUGINHOST_PLUGIN=hello PLUGINHOST_PORT=39493 XDG_RUNTIME_DIR=$(mktemp -d) \
  run_action tests/test_panel_worker_delivery.py
```

For the IPC row, omit `--case` (single-case diagnostic) and `--open=uno` (remote-open reproducer).
The current fixture dispatches **Read selection** through the selected document's frame; the upstream
action rows still need accessibility and physical input. Record the OXT hash, Office
version, content/Undo observations, exit status, profile dumps and the helper's `live.capture` and
`host.log` in [RESULTS](RESULTS.md). Preserve failed attempts separately.

## Outside these passes

- **Sidebar docking: FAIL on the probed seam.** On 25.2.3.2 neither GTK3/X11 nor GTK3/XWayland exposed the required child XID. GTK3/X11 (24.2.7.2), kf5/Qt5 (Xvfb and the real display `localhost:10.0`), gen/X11, GTK3 under native Wayland (headless weston) and GTK4/X11 all returned `a-no-handle` (no KDE session, so Qt/KDE is unqualified). This [embedding probe](SPIKE_EMBEDDING.md) is not an XWayland action pass.
- **Not qualified here:** undocked XWayland plugin actions, GTK4, native Wayland and Qt/KDE. Windows and macOS are outside the [active Linux plan](PLAN_NEXT.md).
