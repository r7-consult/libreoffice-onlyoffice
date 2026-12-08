# Full API plan: status and evidence

Status update 2026-12-01. Tracks `PLAN_FULL_API.md` (revision 3). The inventory, policy, templates, and scripts below remain historical plan work. Linux evidence now includes a compiled `src/webhost_linux.cxx` backend plus measured native, static-hardening, packaging, provisioning, and install/uninstall gates. Live sidebar/renderer/resource/two-document rows remain unverified. This does not constitute a full UNO/API pilot PASS.

## Coverage-tracking state (updated 2026-12-07)

`docs/API_COVERAGE.csv` is the tracking file for API surface; `docs/PLAN_NEXT.md` is the active work queue.
`python3 tests/check_coverage.py` reports **23 DONE, 119 MAPPED-LIMITED and 1,998 TODO** across 2,140 rows.
Across the 541 usage rows, **541 of 1,142 plugin–member incidences (47.4%)** match at least one DONE or
MAPPED-LIMITED row on both `kind` and `member`. Count each matching usage row's `plugin_count` once.
This measures overlap with tested API surfaces. A plugin's editor, receiver class and action still require
their own evidence. The join leaves 124 object-method spellings and four `executeMethod` spellings
(`AddComment`, `AddOleObject`, `CoAuthoringChatSendMessage`, `ConvertDocument`) without a coverage row.

Three live fixtures call these four members through `Asc.plugin.executeMethod`. Their coverage belongs to dispatch rows, and the
original object-method IDs retain their inventory editor scopes as TODO.

| Member | Object-method ID (TODO) | Dispatch ID (MAPPED-LIMITED) | Verified editors |
|---|---|---|---|
| GetVersion | M0399 | M2137 | Calc and Writer |
| GetCurrentWord | M0645 | M2138 | Writer |
| GetSelectedText | M1030 | M2139 | Calc and Writer |
| ReplaceCurrentWord | M1102 | M2140 | Writer |

The four new inventory entries use literal calls in the `office-js-api` example tree at
`c35e582b62cc0459f4575e1d09e7e27f1d4dc28f`. Each records its number of matching example files and
first source path. The corresponding coverage rows cite the live gates for the narrower verified editor sets.

### Usage-corpus reconciliation (2026-12-06, slice 62)

Joining `docs/API_USAGE.csv` to `docs/API_COVERAGE.csv` by `member` left **134 of 541** usage rows without a
coverage row. Twelve of them are `kind=executeMethod` (21 plugin–member incidences) and were absent from
`docs/API_INVENTORY.csv` too. Two independent causes:

- **Parser regex.** The old `EXEC = re.compile(r"executeMethod\(…")` required the exact text
  `executeMethod(`, so the real call spelling `executeMethod (` with whitespace
  (`context_menu_example/scripts/context_menu.js`) was never captured. Fixed to
  `r"\bexecuteMethod\s*\(\s*[\"']([A-Za-z0-9_]+)[\"']"`.
- **Two source corpora.** `--plugins` fills `API_USAGE.csv` but only `--examples` fills `API_INVENTORY.csv`;
  a plugin-only literal therefore lands in usage alone. `--examples` is now optional and the existing
  inventory is preserved when omitted.

The 12 `executeMethod` rows were reconciled append-only as `TODO` rows `M2124–M2135` (class `*`), with real
plugin callers: `ResizeWindow` (mendeley, numbered-equation, originality, zotero), `StartAction`/`EndAction`
(mendeley, zhipu, zotero), `RemoveSelectedContent` (mendeley, zotero), `SetButtonDisabled` (drawio, ocr),
`AddContentControl` (mendeley), `AddContentControlButtons` (chineseautoformattool), `GetFileHTML` (wordpress),
`GetFontList` (highlightcode), `GetSelectedOleObjects` (insertQR), `InputText` (autocomplete),
`PutImageDataToSelection` (idphoto). The remaining 122 `member`-kind gaps mix genuine API members with
JS/helper noise (`DateTimeFormat`, `Tensor`, `ByteBuffer`, `UNSAFE_componentWillMount`, …); they need
receiver/path evidence before either an API row or a skip-list entry, so they stay unreconciled rather than
guessed. Do **not** regenerate either CSV with `--examples`: `write_inventory` opens the file in `"w"` mode and
would rewrite 1,942 signatures and every classification as empty/`UNCLASSIFIED`.

### Defect register: implemented-but-untracked methods (closed 2026-12-04, after slice 24)

Cross-checking `extension/js/api_shim.js` against the table found **16 of 41 implemented methods still marked
`TODO`**. This makes the table an unfaithful map of the shim: it understates finished work, so any "what is
left" figure derived from it is wrong in both directions. Rows are name-keyed (2073 of 2114 use class `*`),
so the honest fix is to narrow `editors` and name the concrete class — the same convention slices 15 and 20
used — not to mark a name-level row `DONE`.

Fixed so far (each row cites the live gate that asserts the method inside a passing command). Slice 21:
`M0055 GetText`/`M0026 GetClassType` → `word`/DONE/`ApiParagraph` (gate `tests/test_paragraph_list.py`). Slice 22
resolved eight of the nine remaining Calc rows to `cell`/`MAPPED-LIMITED`/MLR-32:

| id | member | class | gate |
|---|---|---|---|
| M0009 | `GetRange` | `ApiWorksheet` | `tests/test_calc_range_read.py` |
| M0131 | `GetValue` | `ApiRange` | `tests/test_calc_range_read.py` |
| M0068 | `GetName` | `ApiWorksheet` | `tests/test_calc_range_read.py` |
| M0195 | `Clear` | `ApiRange` | `tests/test_calc_range_read.py` |
| M1413 | `ForEach` | `ApiRange` | `tests/test_calc_range_read.py` |
| M0434 | `GetNumberFormat` | `ApiRange` | `tests/test_calc_range_read.py` |
| M0224 | `SetNumberFormat` | `ApiRange` | `tests/test_calc_number_format_text.py` (MLR-60) |
| M0284 | `GetSelection` | `ApiWorksheet` | `tests/test_replace_text_smart.py` |
| M0066 | `AddComment` | `ApiRange` | `tests/test_calc_add_comment.py` (MLR-61) |

`SearchAndReplace` (M1104) is now `MAPPED-LIMITED`/MLR-33 with a real Writer gate
(`tests/test_search_replace_live.py`), so no implemented member is left `TODO` among the Calc/Writer surface.

**Coverage blindness is closed (slice 24).** The earlier note that `GetSelectionType`/`PluginWindow` were "not
coverage holes" was wrong in effect: nothing checked the table against the code, so a member the host really
dispatches but no example calls had no row and was silently invisible. `tests/check_coverage.py` now greps every
`src/*.cxx` for `name == "Member"` and requires a row for each reviewed name, with a self-checking
`DISPATCH_EXEMPT` map (`LogTest` = `PH_TEST_HOOKS`-only switch; `onSelectionChanged` = not an ONLYOFFICE plugin
event). New/corrected rows: `M0399 GetVersion` `DONE` → `MAPPED-LIMITED`/MLR-35 (it answered its own `1.0.0`, not
the editor build, and had no test), `M2117 GetSelectionType` → `MAPPED-LIMITED`/MLR-36,
`M2118 GetImageDataFromSelection` → `MAPPED-LIMITED`/MLR-37. `GetImageDataFromSelection` had a **stale** gate
(fixture reported `{bytes,head}`, gate expected `{src,width,height}`); fixed and now passes live on a 2×1 PNG
(`/tmp/ph-engine/runs/25.8.7.3.ILWS`). `M0925 GetActiveCell` → `MAPPED-LIMITED`/MLR-34 with a live Calc gate.
`check_coverage.py` → `PASS; DONE=20 MAPPED-LIMITED=37 TODO=2061`.

**Page-local members are now gated too (slice 25).** `PluginWindow` (10 plugins,
`extension/content/runtime.js:232`) is a **native GTK dialog** and `AddToolbarMenuItem`/`UpdateToolbarMenuItem`
are answered by the page runtime (`runtime.js:495`); neither reaches `src/*.cxx`, so slice 24 still did not see
them. `tests/check_coverage.py` now also scans `extension/content/runtime.js` (`name === "X"` and
`window.Asc.X = …`) and the rows exist: `M2119 AddToolbarMenuItem`, `M2120 UpdateToolbarMenuItem`
(`MAPPED-LIMITED`/MLR-38) and `M2121 PluginWindow` (`MAPPED-LIMITED`/MLR-39). `check_coverage.py` →
`PASS; DONE=20 MAPPED-LIMITED=40 TODO=2061`. `ResizeWindow` now has a `TODO` row (slice 62); the `OAuth*` names in
`API_USAGE.csv` are usage-observed literals whose owning call site is unverified, so they are **not** yet evidence of
a missing row; OnlyMath's `"big-button"`/nested toolbar payload is refused by design (MLR-38), not a coverage gap.

**Context-menu pair now has a physical gate (slice 27).** `AddContextMenuItem` (`M2064`) and
`UpdateContextMenuItem` (`M2075`) are the same `extension/content/runtime.js:506` branch, but `M2064` was `DONE`
on a JS-only test and `M2075` was `TODO`, and the live `tests/test_stage15.py` gate needs a `context_menu_example`
fixture absent from the pinned corpus. `tests/test_context_menu_live.py` + `tests/plugins/context-menu-live` now
prove the full chain on a real Calc document: two `protocol|contextMenu|…|items=1` registrations, a **physical**
right-click running the native interceptor (`ctxmenu|returned`), the plugin item exposed as a **visible**
`ROLE_MENU_ITEM` via AT-SPI, and a **physical** click dispatching `ctxmenu|click|…|live-update` and writing `B1`.
Both rows → `cell`/`MAPPED-LIMITED`/MLR-41 (nested submenus are flattened). `check_coverage.py` at slice 47 →
`PASS; DONE=19 MAPPED-LIMITED=103 TODO=1999`; the slice-27 usage-weighted figure was **403/1142 = 35.3%**.

## Done here (source and scripts only)

| Item | Result | Where |
|---|---|---|
| F1 inventory | Names from call sites in the examples (see deviations). 2,114 rows: 2,063 methods and 51 `executeMethod` names. Signatures and read\|edit added from the `sdkjs` declarations for the 2,061 method rows with examples: 1,942 signatures; read 1,373, edit 580, UNCLASSIFIED 110 (recounted 2026-11-28 from `API_INVENTORY.csv`, after GroupDrawings and Ungroup were moved from read to edit; the earlier figures 1,372 / 582 / 109 did not match the file). Of the 110, 99 have no declaration in sdkjs and 10 are unclear. The 51 `executeMethod` names are all UNCLASSIFIED (0 read, 0 edit; recounted 2026-11-28). The last 155 decisions (64 read, 91 edit) and the 264 rows they cover come from a classification pass by three subagents; not yet checked by a person | `scripts/inventory.py`, `docs/API_INVENTORY.csv`, `docs/API_CLASSIFICATION_RULES.md` |
| D1 decisions (accepted 2026-11-28) | Permission policy: option A (user decision, round 1): plugins without `hostPermissions` get `document.read`, `document.edit` and `menu`, no prompt. Acceptable differences: MLR-1 to MLR-15 | `docs/adr/ADR-002-permission-policy.md`, `docs/adr/ADR-003-mapped-limited-rules.md` |
| F2 usage | *(Regenerated 2026-12-04 from the local 66-plugin corpus.)* 541 names over 56 distinct plugins; 140 names are absent from `API_INVENTORY.csv` and 173 are flagged `in_api_examples=no` (helpers bundled in plugins, such as `Tween` and `Decorate`). The original 38-plugin / 139-name figure was a smaller, non-reproducible corpus | `docs/API_USAGE.csv` |
| F7 templates and generator — **historical, not wired into any gate** | Five member kinds, five test kinds, `new_card.py` with refusals. Generated class and test files parse with `node --check` (checked in a sandbox copy). No card directory exists and no build/test/CI step consumes the output; see `templates/README.md` | `templates/`, `scripts/new_card.py` |
| F9 card checker — **historical, not wired into any gate** | Static checks: card fields, member limit, protected paths, tests unchanged vs HEAD, line limit, denied names. Tested on 4 failing cards and 1 clean card; the clean card returns BLOCKED because the runner is missing. A card PASS is not product evidence | `scripts/check_card.py` |

| Waivers (ADR-003) | `check_card.py` validates `tests/mlr_waivers.csv`: rule IDs are read from ADR-003, reason required, member must be on the card. Tested with valid and invalid waivers | `scripts/check_card.py` |
| Coverage file | `docs/API_COVERAGE.csv` created with all 2,114 rows at TODO, with the `mlr` column. Script refuses to overwrite it | `scripts/init_coverage.py`, `docs/API_COVERAGE.csv` |

Existing tests still pass: `tests/test_runtime.js` and `tests/test_api_shim.js` (both PASS).

## Not done, and why

| Item | Blocked by | Needs |
|---|---|---|
| F3 generic bridge, C++ native primitive | **Removed 2026-12-04 (dead surface).** `src/bridge_native.cxx` and `src/bridge_convert.cxx` were never in `src/CMakeLists.txt` `PH_SOURCES`, `extension/js/bridge.js` / `bridge_boot.js` / `bridge_allowlist.json` were never loaded (`src/command_engine.cxx` evaluates only `api_shim.js`), and nothing called their JS or C++ entry points. The only live use of `bridge_native.hxx` was the `utf8ToOUString` helper, now `src/utf8.hxx`. The real plugin API path is `api_shim.js` → `__ph_call` → `src/api_bridge.cxx`. | Nothing; the path a plugin actually uses is measured by the live shim gates. |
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
3. **Usage source.** Regenerated 2026-12-04 from the locally reproducible 66-plugin `sdkjs-plugins` clone (56 of them
   actually call SDK members), not the top 50 of the marketplace. The original 38-plugin figure came from a smaller
   corpus that is not locally reproducible. The 99 % gate needs the marketplace list, which is not in these repositories.
4. **Usage counts literal calls by kind and member.** Dynamic `executeMethod(name)` calls are not traced yet (plan R-9).
5. **Vendored-library false positives (found 2026-12-03).** The first usage pass walked plugin `vendor/` trees, so
   bundled third-party libraries were counted as ONLYOFFICE members: `Callbacks`, `Deferred`, `Tween` (jQuery),
   `Decorate`, `Extend` (select2), `Event` (jQuery/select2), `GetData` (select2) and many C#/PHP/TypeScript
   internals. Re-running `build_usage` over the unminified 66-plugin marketplace clone with `vendor`,
   `node_modules` and `bower_components` skipped drops **282** names and zeroes exactly those rows
   (`Callbacks` 22→0, `Deferred` 22→0, `Event` 24→0, `Tween` 22→0), while real members (`GetDocument`,
   `AddText`, `PasteText`) are unchanged. `scripts/inventory.py` now skips those directories. **The committed
   `docs/API_USAGE.csv` predates the fix and must be regenerated with the fixed script before it drives any
   ranking.** Do not choose next API work from the `Callbacks`/`Deferred`/`Tween`/`Decorate`/`Extend`/`Event`/
   `GetData` rows.
6. **`check_card.py` treats an untracked test as changed.** So tests must be committed before a card is run. The
   generator says this on every run.
7. **Templates are provisional.** They assume the bridge contract in `templates/README.md`, which is not built yet.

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
