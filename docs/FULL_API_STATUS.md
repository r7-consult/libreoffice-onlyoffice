# Full API plan: status and evidence

Status update 2026-12-01. Tracks `PLAN_FULL_API.md` (revision 3). The inventory, policy, templates, and scripts below remain historical plan work. Linux evidence now includes a compiled `src/webhost_linux.cxx` backend plus measured native, static-hardening, packaging, provisioning, and install/uninstall gates. Live sidebar/renderer/resource/two-document rows remain unverified. This does not constitute a full UNO/API pilot PASS.

## Done here (source and scripts only)

| Item | Result | Where |
|---|---|---|
| F1 inventory | Names from call sites in the examples (see deviations). 2,114 rows: 2,063 methods and 51 `executeMethod` names. Signatures and read\|edit added from the `sdkjs` declarations for the 2,061 method rows with examples: 1,942 signatures; read 1,373, edit 580, UNCLASSIFIED 110 (recounted 2026-11-28 from `API_INVENTORY.csv`, after GroupDrawings and Ungroup were moved from read to edit; the earlier figures 1,372 / 582 / 109 did not match the file). Of the 110, 99 have no declaration in sdkjs and 10 are unclear. The 51 `executeMethod` names are all UNCLASSIFIED (0 read, 0 edit; recounted 2026-11-28). The last 155 decisions (64 read, 91 edit) and the 264 rows they cover come from a classification pass by three subagents; not yet checked by a person | `scripts/inventory.py`, `docs/API_INVENTORY.csv`, `docs/API_CLASSIFICATION_RULES.md` |
| D1 decisions (accepted 2026-11-28) | Permission policy: option A (user decision, round 1): plugins without `hostPermissions` get `document.read`, `document.edit` and `menu`, no prompt. Acceptable differences: MLR-1 to MLR-15 | `docs/adr/ADR-002-permission-policy.md`, `docs/adr/ADR-003-mapped-limited-rules.md` |
| F2 usage | 38 plugins from `sdkjs-plugins`, 139 names. 73 names are flagged `in_api_examples=no` (helpers bundled in plugins, such as `Tween` and `Decorate`) | `docs/API_USAGE.csv` |
| F7 templates and generator | Five member kinds, five test kinds, `new_card.py` with refusals. Generated class and test files parse with `node --check` (checked in a sandbox copy) | `templates/`, `scripts/new_card.py` |
| F9 card checker | Static checks: card fields, member limit, protected paths, tests unchanged vs HEAD, line limit, denied names. Tested on 4 failing cards and 1 clean card; the clean card returns BLOCKED because the runner is missing | `scripts/check_card.py` |

| Waivers (ADR-003) | `check_card.py` validates `tests/mlr_waivers.csv`: rule IDs are read from ADR-003, reason required, member must be on the card. Tested with valid and invalid waivers | `scripts/check_card.py` |
| Coverage file | `docs/API_COVERAGE.csv` created with all 2,114 rows at TODO, with the `mlr` column. Script refuses to overwrite it | `scripts/init_coverage.py`, `docs/API_COVERAGE.csv` |

Existing tests still pass: `tests/test_runtime.js` and `tests/test_api_shim.js` (both PASS).

## Not done, and why

| Item | Blocked by | Needs |
|---|---|---|
| F3 generic bridge, C++ native primitive | Source is present and the Linux native/static gates pass, but the full bridge/API pilot remains unverified. `src/bridge_native.cxx`, `src/bridge_convert.cxx`, and `src/bridge_native.hxx` support get, set, call and release for scalar, string, enum, interface and sequence values, while refusing structs, Any and out-parameters. The allowlist contains 15 UNO methods behind the first ten shim methods. | Build-machine bridge and pilot evidence |
| F4 conversion layer | Source/build gates are covered by the current Linux measurements; conversion behavior and performance budgets still need focused runtime evidence. | Build-machine conversion tests |
| F5 headless runner `tests/run_member.py` | Runner and `TestRunner` service are written. The Linux harness/build gates pass, while live UNO member execution and the ten-card pilot remain unverified. Test switches are compile-time only (`PH_TEST_HOOKS`, OFF by default); exit 2 remains the cannot-run result. | Live LibreOffice/TestRunner evidence |
| F6 expectations from Document Builder | Running Document Builder (licence now answered: inherited AGPL-3.0, see `docs/LICENSING.md`) | A machine that can run Document Builder, then Sonnet |
| F8 recipes | Each snippet must be tested | Sonnet, after F5 |
| D1 sign-off (ADR-002, ADR-003 are Accepted 2026-11-28) | Open questions listed in the ADRs, and the Document Builder licence | The user |
| read\|edit for the 161 UNCLASSIFIED rows (110 methods and 51 `executeMethod` names; recounted 2026-11-28; the earlier figure 262 did not match the file) | Needs a judgement pass or a manual check | Sonnet, then spot-check; blocks the allowlist in F3 |
| Pilot (10 cards) | F5, F6, F8 | After the foundation |

## Deviations from the plan (record these in the decision log)

1. **F1 source.** The plan says names and signatures come from ONLYOFFICE sources. `sdkjs` is too large to clone here,
   so names come from call sites in `office-js-api` and `sdkjs-plugins`. Signatures and properties are not extracted.
   Impact: no signatures, no properties, no events. Fix: a later pass over the `sdkjs` declarations.
2. **`editors` is multi-valued** (for example `cell;word`), because a name such as `RGB` appears in every area.
   The plan said single-valued.
3. **Usage source.** 38 plugins from `sdkjs-plugins`, not the top 50 of the marketplace. The 99 % gate needs the
   marketplace list, which is not in these repositories.
4. **Usage is counted by name only.** Dynamic `executeMethod(name)` calls are not traced yet (plan R-9).
5. **`check_card.py` treats an untracked test as changed.** So tests must be committed before a card is run. The
   generator says this on every run.
6. **Templates are provisional.** They assume the bridge contract in `templates/README.md`, which is not built yet.

## Next steps, in order

1. Commit the inventory, usage, templates and scripts (after review).
2. Done 2026-11-28: the permission policy (option A) and the MAPPED-LIMITED rules (D1) are accepted by the user; the Document Builder licence is answered (inherited AGPL-3.0).
3. Sonnet, on the build machine: F3, F4, F5, then F6, F8, then the read|edit classification.
4. Pilot (plan section 5), only after step 3.

## Classification pass: open judgement calls (check before the allowlist uses these)

The 155 decisions from the pass were made by reading sdkjs bodies. The agents flagged these for review:

- `ApiRange.Copy` is edit in cell, but the majority class was read. `SetOpacity` is edit by majority (pdf), while the word watermark variant only sets a detached settings object.
- `GetStartPage` is edit only because it calls `ForceRecalculate`, which the rules count as an edit. It is really a getter.
- `RecognizeContent` (pdf) is edit: it calls `EditPage`, which adds drawings.
- `RecalculateAllFormulas` and `ShowDetails` are edit. `ShowDetails` drills into a new sheet, so it may need its own rule.
- `Find` is read: it runs a search and sets `_searchOptions` on the object.
- `CreateGroup` is read, but `builder_CreateGroup` was not traced. `GetFormRoles` and `GetTablesOfFigures` are read from internal declarations only.
- `GetRightBorder` and `GetTopBorder` follow the `GetLeftBorder` getter pattern without reading their bodies.
- Unclear, left UNCLASSIFIED: `GetRangeBySelect`, `Redraw`, `GetKey`, `SetFormula` (declared only on word-internal classes), `SetMatchCase`, `GoTo`, `GoToPage`, `AddShape`, `AddImage`, `AddOleObject`.
- 99 members have no declaration in sdkjs at all. They stay UNCLASSIFIED. They include the form creators, `AddListObject`, `GetSort`, `GetTablesOfContents`, `SetTableStyle`, `Traverse` and `RemoveSlide`.
