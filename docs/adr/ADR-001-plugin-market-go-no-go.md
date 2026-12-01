# ADR-001: Go / no-go for the ONLYOFFICE plugin market on this architecture

- Status: **Proposed** (the go/no-go is a user decision; the evidence below is complete enough to decide)
- Date: 2026-12-01
- Evidence base: `docs/RESULTS.md` (2026-12-01 measurements), live logs under `/tmp/ph-run/`, commits `10613e1`…`2223037`.

## Context

The prototype embeds one WebKitGTK page per document panel inside LibreOffice via an OXT extension
(undocked fallback because the sidebar child-window seam is `FAIL (seam)` on the tested runtimes).
The plugin-market question: can real, unmodified ONLYOFFICE plugins run on this host well enough to
justify continued investment?

## Measured evidence (Linux, LO 25.2.3.2 and 25.8.7.3)

| Area | Result | Source |
|---|---|---|
| Live stage matrix (13 gates: install, panel, lifecycle, protocol, command engine, crash recovery, permissions, isolation, migration, no-misclassification, latency, deny, session reuse) | PASS on both releases; post-shim re-certification 11/11 on 25.2 and 25.8 | `matrix-252b.log`, `matrix-258.log` |
| Real-plugin load path | 3 unmodified sdkjs-plugins (helloworld, context_menu_example, example_search_replace) load, handshake, and tear down cleanly on Writer and Calc; zero protocol errors | `realplug.log` |
| API compatibility | All 6 inventoried real methods implemented and measured: `GetCurrentWord`, `ReplaceCurrentWord`, `GetImageDataFromSelection`, `UpdateContextMenuItem`, `AddContextMenuItem`, plus `GetSelectedText`/`PasteText`; `GetImageDataFromSelection` verified end-to-end with a selected graphic (stage 14) | `stage14.log`, `docs/RESULTS.md` slices 1-3 |
| Attach latency | median 224.5 ms (25.8) / 237 ms (25.2), both ≤ 300 ms criterion | `tests/test_stage11.py` |
| Cold start | median 387.5 ms (n=4), warmed ~240 ms | `RESULTS.md` |
| Memory | one panel ≈ two WebKitWebProcess helpers, ~242 + ~215 MB RSS, steady (per-plugin browser process tree) | `mem4.rss` |
| Crash recovery | renderer reload then failure page after two failed attempts; restore-crash reproducer PASS twice | `repro_restore_deck_crash.py` |
| Permissions | `hostPermissions` narrowing with explicit-empty deny proven by `hello-deny` fixture (stage 12) | `tests/test_stage12.py` |
| Session isolation | per-document sessions; no cross-document leakage (stages 8, 13) | `tests/test_stage8.py`, `test_stage13.py` |

## Known gaps (honest, decision-relevant)

1. Sidebar docking is `FAIL (seam)` on the tested GTK3/X11 and XWayland runtimes; the panel runs undocked.
   This changes UX, not plugin compatibility.
2. Windows and macOS rows are NOT VERIFIED on this machine; WebView2/WKWebView backends are drafts.
3. Memory is per-plugin (~450 MB combined helper RSS for one panel). Multi-plugin documents scale linearly;
   the shared-environment optimization is deferred (PLAN_NEXT Phase 6) and gated on Windows stage 7.
4. The interactive context-menu click path is verified at the menu-registration level, not by an automated
   click-through (needs real UI interaction).

## Recommendation

**Conditional GO** for the plugin market on this architecture, on Linux first:

- The blocking risk (plugin API compatibility) is resolved by measurement, not assumption: real plugins load
  and the full inventoried method surface works.
- The remaining cost drivers are deployment form (undocked panel) and memory per plugin — both are bounded,
  known engineering costs with planned mitigations, not architecture breakers.
- Do not promise Windows/macOS until those backends reach the same measured bar.

## Decision requested

The user decides: accept (GO), reject, or defer with named conditions (e.g., "after sidebar seam or Windows run").
