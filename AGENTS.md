# Project scope

Build **one LibreOffice extension (.oxt) that hosts existing ONLYOFFICE web plugins**. Keep upstream plugins unmodified. When a plugin needs an unsupported API, implement the shared behavior in the host and map it to LibreOffice through UNO; do not port each plugin into its own extension.

- Target Linux x86_64 with prebuilt LibreOffice. The current UI is an undocked WebKitGTK window; do not assume sidebar docking works. Windows and macOS are outside the current scope.
- Choose work from the [active Linux plan](docs/PLAN_NEXT.md). Start with a real plugin action, then verify its observable result in LibreOffice (including Undo where applicable). Loading a plugin or receiving a successful API reply is not proof that the action worked.
- Record verified behavior and unsupported actions in [results](docs/RESULTS.md). The [full API roadmap](docs/PLAN_FULL_API.md) is not the active queue; do not claim marketplace-wide compatibility from individual plugin tests.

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
