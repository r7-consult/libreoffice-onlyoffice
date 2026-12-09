# Project scope

Build **one LibreOffice extension (.oxt) that hosts existing ONLYOFFICE web plugins**. Keep upstream plugins unmodified. When a plugin needs an unsupported API, implement the shared behavior in the host and map it to LibreOffice through UNO; do not port each plugin into its own extension.

- Target Linux x86_64 with prebuilt LibreOffice. The current UI is an undocked WebKitGTK window; do not assume sidebar docking works. Windows and macOS are outside the current scope.
- Choose work from the [active Linux plan](docs/PLAN_NEXT.md). Start with a real plugin action, then verify its observable result in LibreOffice (including Undo where applicable). Loading a plugin or receiving a successful API reply is not proof that the action worked.
- Record verified behavior and unsupported actions in [results](docs/RESULTS.md). The [full API roadmap](docs/PLAN_FULL_API.md) is not the active queue; do not claim marketplace-wide compatibility from individual plugin tests.

## Start here: one task, one observable outcome

1. Read the user's latest request. If it names a file, demo, or Git operation, do that task. Use the **Current queue** at the top of `docs/PLAN_NEXT.md` only when choosing development work. Entries marked **Done** and the numbered history are evidence, not assignments.
2. Run `git status --short --branch`. Note pre-existing changes, including untracked files. Leave unrelated work in place; do not reset, clean, regenerate, or stage it as part of your task.
3. Use the OntoIndex workflow below, then read the actual files you will rely on. For a plugin change, find the upstream button handler, the API call it makes, and the host code that handles that call. Reuse an existing test or receipt for the closest action.
4. Define success **before** editing. Example: “With the second of two identical words selected, **Apply** changes only its highlight; **Revert** restores it and the preceding edit still has its own Undo entry.” If the target document or expected effect is unclear, resolve that ambiguity before changing the implementation.

## Choose the right change and check

| Request | What to do | What counts as evidence |
|---|---|---|
| Documentation or attribution | Edit the requested project files. Preserve working commands, relative links, and anchors used by other docs. | Inspect the diff and check changed links or examples. A prose edit does not need an Office build. |
| JavaScript API or protocol | Trace the request and reply across the plugin/host boundary. Keep upstream plugin code intact. | Use the applicable Node check (`node tests/test_runtime.js` or `node tests/test_api_shim.js`). If claiming a document effect, also verify it in Office. |
| Native behavior in Writer or Calc | Check callers and impact before editing a symbol. Implement the shared operation where the host maps it to UNO. | Build and package as described in [the Linux build guide](docs/LINUX_BUILD.md); test the **resulting OXT** in the target application. |
| Visible demonstration | Open Office on the user's actual display with an isolated profile, select the input, open **Plugin Host**, and operate the upstream control. | Confirm the window is visible and inspect the changed document. Leave it open for the user. Xvfb is useful for automated tests, not for showing the user a window. |

## Verify a plugin action in LibreOffice

1. Find the closest reproduction command in the [test matrix](docs/TEST_MATRIX_LINUX_MACOS.md) or `docs/RESULTS.md`. Record the LibreOffice version, OXT SHA-256, plugin revision, and profile for this run. Keep candidate OXTs separate from `dist/`; a pass on one hash does not qualify another.
2. Use a scratch document and an isolated profile. Set `PLUGINHOST_PLUGIN` to the plugin's directory name and `PLUGINHOST_PLUGINS_DIR` to its **parent**. For ordinary document opens, use the same Office profile and normal IPC. Label remote-UNO opens as diagnostics when investigating an open failure.
3. Seed a before-state that exposes a wrong target: two identical words in Writer, or a range next to a known formula in Calc. Record the selection and relevant values, types, or formatting. Use the document and frame that own the plugin session; the frontmost window may belong to another document. Range bounds alone do not identify Calc's active cell.
4. Trigger the real action. Inspect the target **and** an untouched neighbour. For a formula, compare the formula itself, not just its displayed value. For a reversible edit, perform the expected Undo or plugin Revert and compare with the before-state. Check save/reopen only when claiming persistence.
5. If the run fails, keep the **first** failure: command, artifact, last successful step, observed result, and relevant log or dump location. Change one condition per diagnostic retry. If the display or accessibility bus is unavailable, report the blocked step; a direct API call does not prove a button worked. Record a shutdown crash separately from the outcome of the document action.

## Finish the task

- For a measured action, record the setup, expected and actual effects, Undo result, and limits in `docs/RESULTS.md`. Update the matrix or active queue only if its status changed. A clean rerun alone does not resolve an unexplained crash or lift a release hold.
- Run `git diff --check` and inspect `git status --short`. Report what changed, which checks ran, and any unverified outcome. For a requested commit, stage the intended paths explicitly, inspect `git diff --cached`, and run the scope audit below with those paths as `expectedFiles`. Push only when requested.

<!-- ontoindex:start -->
# OntoIndex — Code Intelligence

This project is indexed by OntoIndex as **libreoffice-onlyoffice**. Use the OntoIndex MCP tools to understand code, assess impact, and navigate safely.

> Always query OntoIndex first. Repo queries refresh stale indexes in the background; dirty edits use the automatic overlay. Use stale/refreshing results with freshness labels; verify edited or new code from source. Never fall back to grep-only because the index is stale. Manual `ontoindex analyze` is only for immediate refresh with no active job. Sub-agents never start reindex jobs; refresh-on-query covers them.

## Always Do

Use OntoIndex in this order:

1. **Explore/search** — MCP `search({action: "semantic", repo: "libreoffice-onlyoffice", query: "concept"})` to find execution flows instead of grepping.
2. **Inspect context** — MCP `inspect({action: "context", repo: "libreoffice-onlyoffice", target: "symbolName"})` for a symbol's callers, callees, and execution flows.
3. **Impact before edits** — MCP `impact({action: "symbol", repo: "libreoffice-onlyoffice", target: "symbolName", direction: "upstream"})` or CLI `ontoindex impact --repo libreoffice-onlyoffice <symbol>`; report the blast radius and MUST warn on HIGH or CRITICAL risk before editing.
4. **Verify scope before commit** — MCP `audit({action: "verify_diff", repo: "libreoffice-onlyoffice", scope: "all"})` or CLI `ontoindex detect-changes --repo libreoffice-onlyoffice` to confirm only expected symbols and execution flows changed.

## Never Do

- NEVER edit a function, class, or method without first running MCP `impact` or CLI `ontoindex impact` on it.
- NEVER ignore HIGH or CRITICAL risk warnings from impact analysis.
- NEVER rename symbols with find-and-replace — use MCP `refactor({action: "rename", ...})` which understands the call graph.
- NEVER commit changes without step 4 verification.

## Resources

| Resource | Use for |
|----------|---------|
| `ontoindex://repo/libreoffice-onlyoffice/context` | Codebase overview, check index freshness |
| `ontoindex://repo/libreoffice-onlyoffice/clusters` | All functional areas |
| `ontoindex://repo/libreoffice-onlyoffice/processes` | All execution flows |
| `ontoindex://repo/libreoffice-onlyoffice/process/{name}` | Step-by-step execution trace |

## CLI

| Task | Read this skill file |
|------|---------------------|
| Start here, any task | `.claude/skills/ontoindex/ontoindex-navigation/SKILL.md` |
| Understand architecture / "How does X work?" | `.claude/skills/ontoindex/ontoindex-exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/ontoindex/ontoindex-impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/ontoindex/ontoindex-debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/ontoindex/ontoindex-refactoring/SKILL.md` |
| Tools, resources, schema reference | `.claude/skills/ontoindex/ontoindex-guide/SKILL.md` |
| Index, status, clean, wiki CLI commands | `.claude/skills/ontoindex/ontoindex-cli/SKILL.md` |

<!-- ontoindex:end -->
