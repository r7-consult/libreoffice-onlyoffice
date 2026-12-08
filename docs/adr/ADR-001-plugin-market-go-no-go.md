# ADR-001: Continue the Linux plugin prototype; defer the marketplace decision

- Status: **Proposed** — decision requested, not accepted
- Date: 2026-12-02
- Scope: Linux x86_64, LibreOffice with GTK3 and the existing undocked WebKitGTK panel

**Recommendation: conditional GO for the prototype only.** Continue testing one unmodified plugin interaction at a time. Do not advertise marketplace compatibility or authorize a marketplace release. If a security boundary or the required document effect cannot be demonstrated, stop that feature rather than counting a successful load as support.

## What the evidence supports

These are Linux prototype measurements on identified test builds, not certification of the current source tree. [RESULTS](../RESULTS.md) records the artifact and observed document text for the latest actions; [PLAN_NEXT](../PLAN_NEXT.md) orders the remaining work.

| Question | Measured | Limit |
|---|---|---|
| Can an unmodified plugin start? | On 25.2.3.2, `helloworld`, `context_menu_example` and `example_search_replace` loaded and handshook in Writer and Calc. | Three loads in each editor establish startup, not three working features. Menu registration and synthetic method replies do not exercise an upstream click or search/replace button. |
| Can a user complete the action in Writer? | On both releases: clicking **Replace text** changed only the selected word; Hello World replaced `sample` inside surrounding text and one Undo restored the original; submitting the search form replaced all three placeholders and reached the final close request. | Separate [per-build results](../RESULTS.md); plain text and literal case-sensitive Writer search, not rich content, general search options or general SDK compatibility. |
| Can an unmodified plugin edit Calc? | On both releases, Date Picker 1.1.0 inserted numeric dates into selected cells through its visible button; one Undo restored the fixture. | One offline plugin, default US date display, bounded selection; not a marketplace-wide result. [Gate](../RESULTS.md#calc-date-picker-physical-insertion-and-rollback). |
| Is the host responsive? | Physical right-click → first AT-SPI observation of **Replace text**: 20/20 each, median 32.25 / 32.59 ms (25.2 / 25.8). Warm deck selection: 3.92 / 3.60 ms medians. First activation → hello handshake: 1.72 / 1.73 s, including the 1.5 s safety fallback. | Not pixel-paint timings. Cold n=1 per release; no reason here to remove saved-deck crash protection or change menu dispatch. |
| What does it cost? | With two Writer documents open, the private office tree grew by 236,772 / 238,736 KiB PSS for the first panel, then 99,309 / 97,975 KiB for the second. | One settled snapshot per state per release, not peak memory or a scaling model. Keep existing session isolation rather than introduce renderer pooling on this evidence. |
| Does failure stay contained? | In stage 7 a renderer kill led to reload; a second kill exhausted recovery and displayed a failure page while UNO answered. Stages 8/13 exercised session separation and same-document reuse. | Specific failure and lifecycle paths, not a general sandbox guarantee. On 25.2 stage 11 also lost the UNO bridge twice before an assertion; a retry passed. Cause unknown. |
| Will it dock and work across releases? | Prior undocked runs on 25.2.3.2 and 25.8.7.3 exercised the Linux host. The GTK3 X11/XWayland docking probe on 25.2 reported no usable child handle. | Docking remains **FAIL (seam)** on those configurations. Historical matrices are not tied to an identical build from the current source on both releases. |

## Compatibility boundary and choice

The selected-image read and the real plugin’s *Replace image* action are different contracts. The latter consumes dimensions and calls `PutImageDataToSelection`; the bridge implements neither the write nor fallback dimensions when no image is selected. An inventory that matches only `executeMethod(` misses calls with a space before the parenthesis, including `AddContentControl` and `PutImageDataToSelection` in `context_menu_example/scripts/context_menu.js`. An unsupported action should remain listed, not be inferred from its name or from a successful probe.

Keep the existing native document bridge and test it once with a known selection and a fresh handshake. Polling can pick up a later selection; a string-prefix check can accept a payload the plugin cannot consume. Do not broaden shims, change browser backends, or start platform ports without a failing, prioritized user interaction that justifies the cost.

**Decision requested:** approve the bounded Linux work in [PLAN_NEXT](../PLAN_NEXT.md), defer it, or stop. Revisit marketplace scope only with an agreed feature list, real user-action evidence, and measured resource and latency costs.
