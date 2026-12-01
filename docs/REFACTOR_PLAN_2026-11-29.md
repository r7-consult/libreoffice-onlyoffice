# Linux Plugin Host Refactoring Plan

Status on 2026-12-01: partially implemented; source behavior and focused tests now include the saved-URL identity fix. Live renderer/resource classification, two-document isolation, and sidebar docking remain open evidence gates.

## Problem statement

The Linux-only LibreOffice plugin-host work has a green native/static gate, but the
evidence is uneven. The compiled owner is `src/webhost_linux.cxx`; a separate
WebKitGTK draft is not compiled. Static checks and packaging checks are useful, but
they do not prove live panel rendering, sidebar docking, renderer recovery, callback
delivery, or two-document isolation.

The URI callback exception boundary is already present in the current source: its
`try` begins after the null URI/path early return and covers parsing, mapping lookup,
URI unescaping, filesystem/resource lookup, and stream allocation after `g_free(unescapedPath)`. The catch finishes unexpected
exceptions exactly once; the earlier validation returns and the free remain outside the catch so they cannot be double-finished.

The review confirmed one identity defect and kept two runtime questions open:

* `pathToken()` maps distinct saved URLs to the same document data-directory key.
* QuickJS is shared per plugin; cross-document global leakage still needs a live probe.
* The tested LibreOffice GTK3 runtime exposes no child X11 handle, so sidebar docking
  is blocked at the native-handle/VCL seam.

## What was done well

* Linux scope and the compiled backend are explicit.
* Build, packaging, prebuilt staging, path smoke, and static hardening gates exist.
* Runtime claims are marked unverified instead of being inferred from static checks.
* The context-menu cache is scoped by full session key and callbacks capture that key.
* Renderer termination handling distinguishes API stops, reloads once, and only then
  reports failure through the main-thread path.
* Installer test stubs no longer bypass the normal LibreOffice version preflight.

## Worst problems to fix first

1. **False runtime confidence.** The task list currently mixes static success with
   live behavior that is blocked by the missing native child-handle seam.
2. **Unbounded architecture pressure.** The uncompiled 629-line WebKitGTK draft,
   alternate browser backends, helper processes, and broad stage-test ports would
   increase code without resolving the measured seam.

## Forgotten validation

The following must remain explicit in the task list and results:

* Live panel/browser behavior is not verified merely because the library builds.
* GTK3/X11 and GTK3/XWayland are currently `FAIL (seam)` for the tested runtime;
  this is not a universal Linux compatibility verdict.
* Renderer recovery, resource-failure classification, callback delivery, and
  two-document isolation need live evidence or must remain `NOT VERIFIED`.
* Any saved-URL identity change requires a reproducible collision and a decision
  about existing data-directory compatibility.

## Selected approach

Use the smallest existing owners and preserve public behavior:

1. Preserve and verify the existing narrow URI exception boundary. Add or retain a
   static contract proving the `try` starts after the path allocation is freed,
   contains the filesystem lookup, and has one exception completion path. Do not
   broaden the catch or call `m_onFailure`.
2. Keep the compiled Linux backend as the only supported backend. Treat the native
   handle/VCL seam as the next live-evidence gate, not as permission to redesign the
   browser layer.
3. Add live probes only where the current harness can observe external behavior:
   one panel, two distinct document session keys, context-menu routing, and command
   routing. If the native seam prevents the probe, record `FAIL (seam)` and stop.
4. Reproduce URL-token collisions before changing identity. Reproduce cross-document
   QuickJS global leakage before changing engine scope.

## Alternatives considered

### URI exception handling

* **Chosen:** guard only the not-yet-finished filesystem/resource region. This avoids
  double completion and keeps ownership of `unescapedPath` and resource contents
  unambiguous.
* **Rejected:** wrap the whole callback. Earlier error branches already finish the
  request, so a later catch could finish it twice.
* **Rejected after the bounded fix:** replace filesystem calls with only `error_code` overloads. The selected guard covers filesystem/resource lookup, stream allocation, and other exceptions without broadening the callback boundary.

### Saved document identity

* **Chosen:** deterministic bounded key of the full URL, with conservative migration from the legacy token.
* **Verified:** the focused POSIX smoke reproduces the former collision and proves stable distinct keys.
* **Open:** live migration behavior remains unverified; old/new directories are never merged or deleted.
* **Rejected:** process-local model pointers for saved documents; they would lose persistence across reopen.

### QuickJS scope

* **Chosen now:** retain one engine per plugin.
* **Possible later:** one engine per full session key if live global pollution is
  demonstrated.
* **Rejected for now:** ad-hoc global resets; they are incomplete and harder to prove.

## Tiny commits

Each commit must build and pass the existing static/stage gate.

1. **Record the evidence boundary.** Update the review/plan/results wording so
   static gates, live passes, `NOT VERIFIED`, and `FAIL (seam)` are not conflated.
2. **Verify the URI resource boundary.** **Completed:** the existing narrow guard starts after `g_free(unescapedPath)` and covers filesystem/resource lookup; no broad callback catch was added.
3. **Add/retain the URI regression contract.** **Completed:** `tests/check_linux_runtime_hardening.py` asserts guard placement, one catch, filesystem coverage, and the single error completion path.
4. **Run the focused Linux gate.** Build the existing target, run
   `bash scripts/run_stage_tests.sh`, and run `git diff --check`.
5. **Add live seam-first probes.** Only add probes supported by the existing runtime
   and record blocked outcomes rather than inventing substitute success criteria.
6. **Reproduce saved-URL collisions.** **Completed:** the POSIX smoke proves the former distinct-URL collision.
7. **Make an identity decision.** **Completed:** `pathToken()` uses a deterministic bounded full-URL key; `legacyPathToken()` supports conservative one-way migration, and ambiguous old/new directories are preserved and logged. Focused smoke coverage proves distinct/stable keys.
8. **Validate migration behavior.** **Completed (source/smoke):** the filesystem-only regression covers old-only rename and old/new collision preservation, and the static Linux contract checks the panel's one-way migration branches. **Open (live):** exercise the actual panel path with an installed legacy directory; do not add a new runtime abstraction.
9. **Make a QuickJS decision.** Change engine scope only if a live two-document test
   demonstrates cross-document global pollution.
10. **Close the Linux gate.** Update `docs/RESULTS.md` and `docs/PLAN_NEXT.md` with
   measured outcomes, remaining seam blockers, and exact commands.

## Testing decisions

Tests should assert externally meaningful contracts or exact safety boundaries, not
incidental formatting. The immediate regression contract is static because the
current harness cannot inject a filesystem exception into a live WebKit request.
The live probe is authoritative for panel visibility, session routing, and renderer
behavior when a compatible native-handle seam exists.

## Collision reproduction outcome

The focused POSIX smoke previously reproduced a real identity collision. The selected
fix now hashes the full URL into a bounded deterministic key, while retaining the old
sanitizer only for conservative migration. Existing old directories are renamed only
when the new location is absent; if both locations exist, neither is merged or deleted.

Required commands after the source/test commits:

```text
cmake --build build -j2
bash scripts/run_stage_tests.sh
git diff --check
```

The results must state whether live LibreOffice stages ran or were skipped, and must
not convert a skipped stage into a pass.

## Explicit non-goals

* Windows, macOS, Qt/KDE, and native Wayland support.
* Compiling or replacing `src/webhost_linux_webkitgtk.cxx` without a measured need.
* CEF, another browser backend, helper processes, or VCL-linking redesign.
* Sidebar docking before a documented native child-handle/VCL seam exists.
* Per-document QuickJS engines without a live pollution reproduction.
* Further saved-URL identity redesign; the collision reproduction, bounded key, and conservative migration plan are already implemented. Live migration validation remains an evidence gate.
* Broad Linux ports of Windows stage tests.
* ABI/ELF validators without a measured packaging failure.
* Unrelated API renames, session-store rewrites, or speculative abstraction layers.

## Open evidence gates

* Native child-handle/VCL seam for the tested LibreOffice GTK3 runtime.
* Live undocked fallback rendering and reattach are measured; sidebar docking remains blocked by the native seam.
* Live renderer-versus-resource failure classification.
* Live two-document context-menu and command isolation.
* Live validation of the saved-URL identity migration behavior.
* Reproducible cross-document QuickJS global leakage.

## Challenge outcome and consolidated next plan (2026-11-30)

### Done well

* The compiled Linux owner is explicit and the focused build/stage gate is green.
* Static, packaging, and undocked live evidence are separated from unverified sidebar/runtime claims.
* The URI callback now has one outer exception boundary that covers string and filesystem work and never routes lookup failures through renderer-failure recovery.
* Saved-URL identity is bounded and deterministic, with conservative migration and collision preservation.
* Host mappings now replace an existing hostname instead of accumulating duplicate roots; navigation and URI serving therefore use one deterministic mapping.
* Panel construction now skips context-menu registration when plugin/session attachment failed, avoiding an empty-session interceptor.

### Worst or forgotten

* Full LibreOffice panel-path migration is still not live-tested; the filesystem smoke does not execute `PluginPanel::attachPlugin()`.
* Two-document command/context-menu isolation and renderer-versus-resource classification remain live evidence gaps.
* The path smoke previously relied on `assert`; it is now `NDEBUG`-safe and reports failed contracts explicitly.
* Panel migration now verifies that the session document key matches the saved URL token before touching legacy data directories and logs filesystem query errors instead of treating them as absence.
* The tested GTK3 runtime still has no child X11 handle; sidebar docking is a seam failure, not a browser-backend failure.

### Over-engineering to reject

* Do not compile the alternate 629-line WebKitGTK draft, add CEF/helper processes, redesign VCL/native-handle integration, canonicalize URLs speculatively, or create per-document QuickJS engines without a reproducer.
* Do not port the Windows stage suite to Linux until a live panel harness can actually run it.

### Selected next work completed (2026-11-30)

The selected bounded fix was deterministic host mapping. `WebHostLinux::mapFolder()`
now replaces an existing hostname mapping in place and appends only new hosts. The
hardening test asserts this contract, and the native/stage/build gates pass. This
does not claim live panel validation; the LibreOffice child-window seam remains open.

### Selected next work

1. Keep the single URI guard and its static contract; validate the focused gate after every source change.
2. Keep the existing bounded URL key and conservative migration. Do not change hash constants or add URL canonicalization.
3. Treat sidebar docking as blocked by the measured native seam. Record live migration, two-document isolation, and failure classification as explicit `NOT VERIFIED` until an environment supports them.
4. When the runtime path is available, run only the bounded undocked live matrix and readiness-queue check through the actual LibreOffice path, then update `docs/RESULTS.md`; otherwise keep remaining live rows `NOT VERIFIED` and make no architectural changes.
5. Preserve unrelated dirty worktree changes and do not broad-commit or reset.

## Current authority and limitations

OntoIndex was queried first, but this checkout is not registered in the available
index. Source inspection and repository-local build/test results are therefore the
authority for this plan; no indexed-generation claim is made.
