# Plugin host for LibreOffice

This is a LibreOffice extension that shows ONLYOFFICE-style web plugins in a sidebar panel next to the document.
A JavaScript `Api` shim (run by a QuickJS-ng command engine) maps the plugin calls onto UNO calls through a generic
bridge. The work is at the source and document stage: a Windows (WebView2) prototype exists, and the code is being
prepared for a Linux host.

## Status

The measured Linux work includes static/runtime-hardening checks, native syntax and CMake/Ninja build gates, packaging, and isolated LibreOffice provisioning/install/uninstall checks. The compiled owner is `src/webhost_linux.cxx`; the separate WebKitGTK draft is not compiled. Live LibreOffice sidebar docking, renderer/resource classification, and two-document isolation remain unverified, while historical undocked fallback rendering and window reuse are recorded in `docs/RESULTS.md`. The JavaScript parts (the runtime, the `Api` shim and the bridge boot code) are tested with Node.js.

## Key documents

- `docs/DECISION_LOG.md`: decisions taken by the user, and where each one is applied
- `docs/FULL_API_STATUS.md`: status of the full API work that needs no binary
- `docs/TEST_RUNNER.md`: the headless test runner
- `docs/PLAN_FULL_API.md`: the full API plan
- `docs/PLAN_NEXT.md`: next steps
- `docs/adr/`: architecture decision records (ADR-002 permission policy, ADR-003 mapped-limited rules)
- `docs/LINUX_BUILD.md`: Linux build steps
- `docs/LINUX_AGENT_PROMPT.md`: the prompt for the coding agent on the Linux host (first build and pilot run)
- `docs/REVIEW_2026-11-28.md`: review history; section 10 is the current plan

## Licence

AGPL-3.0. See `LICENSE` and `docs/LICENSING.md`.

## Running the Node tests

The tests need Node.js only, except `tests/test_allowlist.js`, which also needs the LibreOffice source tree (`LO_SRC`,
default `C:\Oracle\lo`) to check the allowlist against the IDL files:

```
node tests/test_bridge.js
node tests/test_allowlist.js
node tests/test_bridge_boot.js
node tests/test_runtime.js
node tests/test_api_shim.js
```

Passing these tests does not show that the C++ code works.
