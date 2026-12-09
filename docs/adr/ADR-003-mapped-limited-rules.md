# ADR-003: Rules for acceptable differences (MAPPED-LIMITED)

- Status: **Accepted by the user on 2026-11-28** (decision D1, part 2, of `PLAN_FULL_API.md`), except the
  Document Builder licence question, now answered (see "Open questions").
- Date: 2026-11-28
- Used by: factory cards (`PLAN_FULL_API.md` section 4, rule 4), card checker F9, `docs/API_COVERAGE.csv`.

## Context

A member is MAPPED-LIMITED when it is implemented but its observable result differs from the ONLYOFFICE
expectation (`tests/expected/<id>.json`) in a recorded, accepted way. Haiku must not judge differences, so the
acceptable ones are listed here once, by number. Anything not covered by a rule is an escalation.

## Decision

### How a rule is applied

1. A difference may be accepted only under exactly one rule below. One member may cite several rules if it has
   several independent differences; each difference names its own rule.
2. The rule's acceptance condition must hold **exactly**. A difference just outside a tolerance is an escalation,
   not a wider reading of the rule.
3. The card never edits tests or expectations. It records a waiver row in `tests/mlr_waivers.csv`
   (`member_id, rule, field, expected, actual, note`). F9 must be extended (Sonnet) to: accept a failing
   assertion only when a waiver row matches it; run the rule's machine check where the rule has one (column
   "Check" below: **M** = machine-checked by F9, **R** = needs Sonnet review of the card).
4. `API_COVERAGE.csv` gets state `MAPPED-LIMITED` and the rule IDs in column `mlr` (for example `MLR-1;MLR-6`).
5. Rule IDs are stable. A rule is never renumbered or reused; a withdrawn rule is marked "withdrawn" and kept.
   New rules are added only by an ADR amendment (Opus), never by a card.

### Rules

#### MLR-1 Unit rounding (M)
- **Difference:** a length, size, position or angle read back differs because LibreOffice stores it in its
  own unit (1/100 mm for lengths, 1/100 degree for angles) and ONLYOFFICE uses another (twips, EMU,
  half-points, points, mm, degrees).
- **Accept if:** the conversion goes through `_convert.js`, and `|actual - expected|` is at most one
  LibreOffice internal unit expressed in the source unit (for example 360 EMU, 1 twip, 0.01 mm, 0.01 degree).
  Values that are exactly representable in both units must round-trip exactly.
- **Record:** source unit, expected, actual, delta.

#### MLR-2 Floating-point results (M)
- **Difference:** a computed number (formula result, scaled value) differs in the last digits.
- **Accept if:** both are finite and agree to 15 significant digits; or both are integers and equal.
- **Record:** expected, actual, relative difference.

#### MLR-3 Document defaults (R)
- **Difference:** a property the test did **not** set (font name, font size, colour, spacing, style of a new
  paragraph, run or cell) reads back as the LibreOffice document default instead of the ONLYOFFICE default.
- **Accept if:** the value equals the default of the fixture document in LibreOffice, and the same property,
  when set explicitly by the test, reads back exactly (or under MLR-1).
- **Record:** property, ONLYOFFICE default, LibreOffice default, fixture name.

#### MLR-4 Environment-dependent values (M)
- **Difference:** a value comes from the machine or session: installed font list (`GetFontList`), user name,
  locale and language names, current date and time, file paths, application version.
- **Accept if:** type and format match the expectation (for example array of strings, ISO-like date string);
  values are not compared.
- **Record:** field, expected type/format, one sample actual value.

#### MLR-5 Generated identifiers (M)
- **Difference:** internal IDs (element IDs, comment IDs, content-control internal IDs, unique element IDs)
  have a different format or value.
- **Accept if:** same JS type as expected; unique within the document; stable for the session; looking the
  object up again by the ID returns the same object. User-visible IDs (for example a content-control `Id` or
  `Tag` the plugin set) are **not** covered and must match.
- **Record:** expected sample, actual sample.

#### MLR-6 Element indexing in Writer (R)
- **Difference:** `GetElementsCount` / `GetElement(i)` count differently from ONLYOFFICE because the fixture
  contains a construct LibreOffice represents differently.
- **Accept if:** the index rule in `_convert.js` is followed (top-level body blocks in document order; a table
  counts as one; content of frames, shapes, headers and footers is excluded), the difference is caused only by
  a construct named in the note (for example a LibreOffice section boundary, an empty paragraph LibreOffice adds
  after a table at the end of the body), and on fixtures without that construct the counts are equal.
- **Not covered:** block content controls (CORE, K-3), off-by-one errors, wrong element returned.
- **Record:** fixture, construct, expected count, actual count.

#### MLR-7 Special characters in extracted text (R)
- **Difference:** text returned by `GetText`, `GetSelectedText` and similar differs only in placeholder
  characters: field results versus field codes, anchors of footnotes, comments or inline objects, soft hyphen,
  non-breaking space or hyphen, the line-break and paragraph-end representation.
- **Accept if:** after removing or mapping only the characters listed in the record, the strings are equal.
  Letters, digits, punctuation and whitespace between words must be identical.
- **Record:** the character mapping used (code points), expected, actual.

#### MLR-8 List and numbering presentation (R)
- **Difference:** bullet glyph, bullet font, default indent and tab per level, label suffix spacing.
- **Accept if:** the list membership, list level and the computed number value of each item are equal (item 3
  is "3" in both, in the same format: decimal, letter, roman); only presentation differs.
- **Record:** property, expected, actual.

#### MLR-9 Number format codes (M)
- **Difference:** a Calc number-format code string reads back in LibreOffice's normalised form (for example
  `General` versus `Standard`, quoting, case of tokens).
- **Accept if:** for the test's sample values, the formatted display text is equal in the `en-US` locale.
- **Record:** expected code, actual code, sample values and display texts.

#### MLR-10 Built-in style names (R)
- **Difference:** a built-in style has a different programmatic name in LibreOffice.
- **Accept if:** the style-name table in `_convert.js` maps it, and the `Api` returns the ONLYOFFICE name. If the
  table has no entry, returning the LibreOffice programmatic name is accepted and recorded; custom style names
  must always match exactly.
- **Record:** ONLYOFFICE name, LibreOffice name, mapped yes/no.

#### MLR-11 Nearest enum value (R)
- **Difference:** an ONLYOFFICE enum value (underline style, border style, highlight colour, dash type,
  alignment variant) has no exact LibreOffice equivalent and is mapped to the nearest one.
- **Accept if:** the mapping is listed in the enum table of `_convert.js`; set-then-get returns the mapped
  value from that table; all values with an exact equivalent round-trip exactly.
- **Record:** set value, stored LibreOffice value, read-back value.

#### MLR-12 Theme and automatic colours (R)
- **Difference:** a theme or scheme colour, or "auto", comes back as a resolved RGB colour or as LibreOffice's
  automatic colour.
- **Accept if:** the resolved RGB equals the expectation's RGB; explicit RGB colours always match exactly.
- **Record:** colour identity lost (theme slot or auto), RGB.

#### MLR-13 Layout-derived values (R)
- **Difference:** values produced by layout (row heights after autofit, text width, line count, positions of
  floating objects, page count) differ because the layout engines differ.
- **Accept if:** within 5 % or 1 pt (whichever is larger) for lengths, and within one line or one page for
  counts, on fixtures that use only fonts installed on the test machine.
- **Record:** quantity, expected, actual, fonts of the fixture.

#### MLR-14 Order of unordered collections (M)
- **Difference:** a collection (all comments, all content controls, font list) comes back in a different order.
- **Accept if:** the ONLYOFFICE expectation does not depend on order (the members compared as a multiset are
  equal). If ONLYOFFICE returns document order, LibreOffice must too; that is not covered.
- **Record:** collection, ordering used.

#### MLR-15 Absent value and error text (M)
- **Difference:** `null` versus `undefined` for "no value"; the wording of an error message.
- **Accept if:** both sides mean "no value" (never `null`/`undefined` versus `""`, `0` or `false`); or both
  sides fail in the same way (both return the same failure value, or both throw) and only the message differs.
- **Record:** expected, actual.

### Amendment, round 3 (2026-12-03): measured pilot limits

These rules were added because three members that the Linux pilot tests (`docs/API_COVERAGE.csv` M0010, M2071,
M2097) were first recorded against MLR-5, which is **wrong**: MLR-5 covers generated identifiers, and these
differences are value coercion, paste content and unsupported formats. Adding a rule is allowed only by an ADR
amendment (see "How a rule is applied", point 5); this section is that amendment. They do not widen any other
rule.

#### MLR-16 Calc shared-write value coercion and bounds (M)
- **Difference:** through the shared Calc write path, a string is stored as literal text and not re-parsed into a
  number or formula (`"1"` stays text; ONLYOFFICE parses it); `null`/`undefined` clear the cell instead of
  writing `#N/A`; in a ragged (unequal-row) write, cells the payload omits are left untouched instead of being
  filled with `#N/A`; and more than 256 supplied cells in one ragged write is refused before any edit.
- **Accept if:** the test records exactly which of these applies, no cell outside the supplied cells changes,
  and a refused write mutates nothing and adds no Undo step. A scalar or equal-width write is not capped and
  must fill/convert as ONLYOFFICE does.
- **Record:** payload shape, coercion applied, omitted-cell behaviour, cap.

#### MLR-17 Literal-text paste (R)
- **Difference:** `executeMethod("PasteText", [text])` writes plain literal text: a leading `=` stays text (not a
  formula) and the source's rich formatting or embedded objects are not reproduced.
- **Accept if:** the pasted characters equal the payload exactly (row/column split by newline/tab), the block's
  top-left is the selection's top-left, and only plain text is claimed for this member.
- **Record:** payload, resulting cell type and text, Undo count.

#### MLR-18 Unsupported selection format is refused, not faked (M)
- **Difference:** `GetSelectedContent` implements `type:"text"`; other documented types (for example `"html"`)
  are answered with an explicit error instead of a wrong value.
- **Accept if:** a `"text"` request returns the current selection exactly (no added or lost characters) and any
  other `type` throws a message that names the unsupported type. This does not permit refusing `"text"`.
- **Record:** requested type, result or error text.

### Amendment, round 4 (2026-12-03): Calc `GetSelectedText` cell text

`GetSelectedText` (M1030) is recorded as MAPPED-LIMITED under this new rule. It is not MLR-16 (that is the write
path) and not MLR-5.

#### MLR-19 Calc selected cell text is displayed text in clipboard layout (M)
- **Difference:** for a Calc selection the host returns each cell's displayed text (formatted number, computed
  formula, not the stored value or formula string) laid out as the clipboard does: cells by tab, rows by newline,
  no escaping inside a cell. ONLYOFFICE also returns displayed text, so the values agree; the difference is that
  the host reads the controller transferable because a sheet selection has no text cursor. `Numbering`/`Math`
  properties are ignored. A single cell is returned verbatim (a tab or newline inside it is kept, never split);
  a multi-cell range is re-joined on the caller's `TableCellSeparator`/`TableRowSeparator`. An empty or non-text
  selection returns `""`.
- **Accept if:** the returned text equals ONLYOFFICE's for numeric, formatted, formula and empty cells; a single
  cell's embedded tab/newline survives unchanged; a multi-cell range honours the requested separators; and an
  empty selection is `""`, never an error. `Undo`/`Redo` are not applicable (read-only). This does not permit
  losing or re-splitting a single cell's content.
- **Record:** selection shape, cell values/types, separators requested, result, empty-selection result.

#### MLR-20 Undo/Redo act on the document's own undo stack (M)
- **Difference:** `executeMethod("Undo")` / `"Redo"` map onto the document's `XUndoManager`, so they revert or
  re-apply exactly what a user's Ctrl+Z / Ctrl+Y would, one action per call. `CanUndo` / `CanRedo` answer the
  stack's `isUndoPossible()` / `isRedoPossible()`. There is no host-side undo store and no plugin-scoped history.
  Upstream Text Cleaner (`textcleaner/scripts/textcleaner.js:498`, `:517`) and Text Highlighter
  (`texthighlighter/scripts/code.js:228`) rely on this to revert a multi-step edit; a document with no undo
  manager answers `false` for the poll methods and refuses the mutating ones.
- **Accept if:** after one edit, `CanUndo` is true, `Undo` reverts the edit (the affected cell returns to its
  previous value) and returns `true`; after that undo, `CanRedo` is true, `Redo` re-applies the edit and returns
  `true`, and `CanRedo` then reads false once the redo stack is drained. A reply claiming success without the
  matching cell change is a failure. A locked stack (a command in flight) is refused, not silently no-opped.
- **Record:** each step's reply and the cell value before/after Undo and Redo.

#### MLR-21 The plugin shim exists only in the top frame (M)
- **Difference:** `window.Asc`, `window.chrome.webview` and `messageHandlers.pluginhost` are injected into the
  plugin page's **top frame only**; a same-origin subframe of the plugin page has no shim and cannot reach the
  document bridge. This is a security boundary, not a feature gap: a subframe that inherited the bridge could
  `callCommand`/`executeMethod` as the plugin session (confused deputy). WebKitGTK 4.1 offers no frame id on
  `script-message-received`, so the boundary is enforced by `WEBKIT_USER_CONTENT_INJECT_TOP_FRAME` plus a
  `window.top !== window` guard in `send()`.
- **Accept if:** a non-top-frame page that still receives the source sends zero `ready`/`callCommand`/
  `executeMethod` messages, and the top frame is unaffected (no existing top-frame fixture changes behaviour).
  A subframe that needs plugin APIs must be given an explicit, separate channel, not the inherited bridge.
- **Record:** the static `TOP_FRAME` assertion and the non-top-frame `send()` gate.

#### MLR-22 PasteHtml inserts formatted HTML into Writer without the system clipboard (M)
- **Difference:** `executeMethod("PasteHtml", [html])` inserts the fragment at the caret by handing it to
  Writer as an in-memory `com.sun.star.io.SequenceInputStream` with `FilterName:"HTML (StarWriter)"`
  (`XDocumentInsertable::insertDocumentFromURL("private:stream", {InputStream, FilterName})`). It never
  touches the system clipboard: the item-14 crash was a nested `g_main_loop_run` from `gtk_clipboard_wait_*`.
  The target is a model-level `XTextCursor` cloned at the caret (the view cursor does not export
  `XDocumentInsertable`), so the user's selection is preserved and the insert replaces it exactly as
  `PasteText` does. Calc has no rich-text surface and is refused explicitly (`PasteHtml is Writer-only`)
  rather than silently degrading to literal text.
- **Accept if:** pasting `<b>Hello</b> world` into a Writer body with seed text yields body `seed Hello world`
  with the `Hello` run at `CharWeight >= 150` (bold) while surrounding text is not, and exactly one `Undo`
  restores the seed string. A reply of `true` without the matching text/format change, or an insertion that
  needs more than one Undo, is a failure. HTML that references external resources retains LibreOffice's
  import behaviour (images/links may load or not); only the inline text + run formatting is asserted.
- **Record:** body string, each run's text and `CharWeight`, undo titles before/after, and body after Undo.

#### MLR-23 `attachEditorEvent("onTargetPositionChanged"/"onSelectionChanged")` carries an empty payload on a coalescing timer (M)
- **Difference:** `Asc.plugin.attachEditorEvent(name, fn)` is accepted and the host attaches a real UNO
  `XSelectionChangeListener` to the document's `XSelectionSupplier` on first use; a delivered event reaches the
  page as `{type:"event", name, data:{}}`. Two differences from ONLYOFFICE are recorded here. First, the payload is
  `{}`: the measured callers (`quicktranslator/plugin.js:818`, `originality/scripts/editor/selection-watcher.js:63-64`)
  ignore the payload and re-read the selection inside the handler, so an empty object is honest for them and contains
  no invented data. Second, LibreOffice delivers a Calc selection change on a **coalescing timer** (measured ~4 s), not
  synchronously with `controller.select()`; a plugin must not assume the event fires before the next statement.
- **Accept if:** after the plugin calls `attachEditorEvent("onTargetPositionChanged", …)`, two distinct Calc selection
  moves each produce a delivery observable from the page (the fixture counts deliveries and writes `events=<n>` to a
  cell through `callCommand`), with `>= 2` delivered. A successful `attachEditorEvent` reply with no page-visible event
  is a failure. Any other event name is refused explicitly (`attachEditorEvent-unsupported`), not silently accepted.
- **Record:** the `protocol|attachEditorEvent` and `selection|attached` log lines, the delivered count read back from
  the cell, and the timing (events arrive in a burst after the timer fires, not inline with the select call).

#### MLR-24 `ApiRun` character properties apply only as one whole-run range in Writer (M)
- **Difference:** `Api.CreateRun()` / `Api.CreateTextPr()` / `ApiParagraph.AddElement(run)` /
  `ApiDocument.InsertContent([p])` build a text run with one property set (`SetBold`, `SetItalic`,
  `SetFontSize`, `SetFontFamily`, `SetColor`), and the host inserts the paragraph as one native block
  (`writer.insertRuns`) that sets `CharWeight`/`CharPosture`/`CharHeight`/`CharFontName`/`CharColor` on
  exactly that run's character range. Two deliberate limits are recorded. First, **Writer only**: a run
  carries no cell/impress/shape surface, so `writer.insertRuns` refuses a Calc session
  (`text runs are Writer-only`); `Settings` for Calc text properties are not claimed. Second, a run is a
  **single property set for its whole text** — ONLYOFFICE's `ParaRun` also carries one `Pr`, but per-character
  sub-formatting inside one run is not modelled. Formatting an *existing* selection is MLR-25.
- **Accept if:** inserting a paragraph of a bold+italic+20pt run `"RAN"` followed by plain `"TAIL"` at a
  `seed ` caret yields body `seed RANTAIL`, the `RAN` portion at `CharWeight >= 150`, `CharPosture=ITALIC`
  and `CharHeight == 20`, the `TAIL` portion at `CharWeight < 150`, `CharPosture=NONE` and default height,
  and exactly one `Undo` restores `seed ` (`tests/test_text_runs.py`, `tests/plugins/text-runs`). A reply of
  `true` without those portions, formatting that leaks onto `TAIL`, or more than one Undo step is a failure.
  The shim unit `tests/test_api_shim.js` must send `props` on the run segment and none on the plain segment.
- **Record:** body string, each portion's text plus `CharWeight`/`CharPosture`/`CharHeight`, the undo-action
  count, and the body after one Undo.

#### MLR-25 `ApiRange.SetTextPr` formats only the mapped character subset, Writer only (M)
- **Difference:** `ApiDocument.GetRangeBySelect()` returns the document's **live selection** and
  `range.SetTextPr(Api.CreateTextPr()...)` applies character properties to the *existing* selected text in
  place (no replacement), the way texthighlighter, textcleaner and zotero use it. Two limits. First, the
  applied property set is the same bounded subset as MLR-24: `bold`, `italic`, `fontSize`, `fontFamily`,
  `color`. Other `ApiTextPr` setters (`SetUnderline`, `SetHighlight`, `SetStrikeout`, `SetVertAlign`,
  `SetCaps`, `SetSpacing`, …) are not modelled and are absent from the shim. Second, **Writer only**:
  `writer.setTextPr` refuses a Calc session and `ApiRange.SetTextPr` on a Calc range throws
  `SetTextPr is not supported on Calc ranges`; Calc cell character formatting is not claimed.
- **Accept if:** with `seed ALPHA beta` and `ALPHA` selected, `Api.CreateTextPr().SetBold(true).SetFontSize(20)`
  + `range.SetTextPr(pr)` leaves the body exactly `seed ALPHA beta`, the `ALPHA` portion at `CharWeight >= 150`
  and `CharHeight == 20`, `seed ` / ` beta` unchanged, and one `Undo` removes the applied properties
  (`tests/test_text_pr_range.py`, `tests/plugins/text-pr-range`). A changed body (text replaced), formatting
  that reaches the neighbours, more than one Undo step, or a Calc range that silently succeeds is a failure.
- **Record:** body string, `ALPHA`/`seed `/` beta` (`CharWeight`, `CharPosture`, `CharHeight`), the undo-action
  count, and the portions after one Undo.

#### MLR-26 `ApiDocument.InsertContent` accepts one detached text/run paragraph and ignores `isInline`, Writer only (S)
- **Difference:** upstream `InsertContent(content, isInline, pr)` (`word/apiBuilder.js:8074-8175`) accepts a mixed
  array of paragraphs, tables, drawings, runs and strings, marks the collected content inline when `isInline` is
  true (`ForceInlineInsert`, `SelectedContent.js:145-147`), removes the live selection first, and applies
  `pr.KeepTextOnly` / `pr.OverwriteTableCells`. Our host models exactly one `[ApiParagraph]` of text and runs and
  inserts it at the caret (replacing the selection) as one Undo step. It accepts the optional `isInline` boolean
  (real plugins pass `true`: `ai/scripts/engine/library.js:531`, `marinamoji/scripts/composerHandoff.js:180,269`)
  and validates its type, but **ignores** it: every corpus caller that passes it inserts a non-empty paragraph, for
  which upstream's inline path is already the default (`private_IsInlineInsert`, `SelectedContent.js:892-895`), so
  ignoring the flag does not change any observed document. `pr` (arity 3) is **refused** with
  `insert options are not supported` because `KeepTextOnly` strips formatting and cannot be silently dropped; a
  table, drawing or content-control element is refused (`only ApiRun elements are supported` / one detached
  paragraph).
- **Accept if:** seeding `seed ` and running `InsertContent([paragraph carrying a bold run], true)` leaves the body
  `seed INLINE`, `INLINE` at `CharWeight >= 150`, and one Undo restores `seed ` exactly
  (`tests/test_inline_insert.py`, `tests/plugins/inline-insert`). A thrown TypeError on the 2nd argument, a lost
  run, more than one Undo step, or an accepted 3rd `pr` object is a failure.
- **Record:** body string, the inserted run's `CharWeight`/`CharPosture`/`CharHeight`, the undo-action count, and
  the body after one Undo.

#### MLR-27 `ApiTextPr` character getters report the detached object unless the object is a live read, and `SetUnderline` maps to Writer only (M)
- **Difference:** upstream `ApiTextPr` stores its properties in the document and `GetBold`/`GetItalic`/
  `GetUnderline`/`GetFontSize`/`GetFontFamily` read them back from the **live** run, inherited by `ApiRun`. A
  **detached** `ApiTextPr`/`ApiRun` carries the values in `_props` instead, so a getter answers for the object it was
  called on, not for the text the object was inserted into: a run read after insertion still reports its own
  last-set values, and an **unset** detached property reads as its upstream default (`false` / `0`) because the
  host does not model inherited character properties on detached objects. Live reads exist (MLR-29) for a
  selection, a paragraph mark and an indexed child; they return a snapshot, so a snapshot held across a later
  edit is stale, and setters on a snapshot do not write back. `SetUnderline` exists only for Writer runs and
  selections: `applyTextProperties`
  maps `underline` to Writer's `CharUnderline` (`FontUnderline.SINGLE` = 1, `NONE` = 0); there is no Calc cell
  character model, so a Calc range has no underline path and refuses rather than dropping it.
- **Accept if:** `Api.CreateTextPr().SetBold(true).SetFontSize(18).SetUnderline(true)` reads back
  `true`/`18`/`true` and an untouched `Api.CreateTextPr()` reads back `false`/`0`/`false`
  (`tests/test_api_shim.js`), and seeding `seed ALPHA beta`, selecting `ALPHA`, and running
  `GetRangeBySelect().SetTextPr(Api.CreateTextPr().SetUnderline(true))` leaves the text unchanged, puts
  `CharUnderline = 1` on `ALPHA` only (neighbours stay `0`, `CharWeight` stays `100`), and one Undo clears it
  (`tests/test_text_underline.py`, `tests/plugins/text-underline`). A missing getter, a getter that throws on an
  unset property, a bolded `ALPHA`, an underlined neighbour, or more than one Undo step is a failure.
- **Record:** each getter's value before and after its setter, the `ALPHA` `CharUnderline`/`CharWeight`, both
  neighbours' `CharUnderline`, and the underline state after one Undo.

#### MLR-29 Live character-property reads (`GetTextPr` / the `ApiTextPr` getters) are Writer-only snapshots, and a mixed target reads `null` (M)
- **Difference:** upstream `ApiParagraph.GetTextPr()` returns `Paragraph.TextPr.Value` (the paragraph **mark**;
  `word/apiBuilder.js`, `ApiParagraph.GetTextPr`), `ApiRun.GetTextPr()` returns `this.TextPr` and
  `ApiTextRange.GetTextPr()` returns a **calculated copy** of the range. The host models the read as one native
  snapshot op, `writer.getTextPr(target)` with `target` = `null` (current selection), `{kind:"paragraph",index}`
  (resolved to the paragraph **end**, which is the mark) or `{kind:"child",index,child}` (one Writer text portion).
  Four differences are recorded. First, **Writer only**: a Calc session has no text-character model, so the op
  refuses it and `ApiRange.GetTextPr()` does not exist. Second, a target whose properties differ across the
  covered text (LibreOffice `XPropertyState::getPropertyState` = `AMBIGUOUS_VALUE`, measured on 25.8.7.3 with a
  mixed bold/plain paragraph) answers JSON `null` for those keys, which the shim returns as `null`; upstream
  reports `undefined`. A plugin's `!!GetBold()` sees `false` for both, but `=== undefined` does not hold. Third,
  `{kind:"child"}` addresses a Writer **text portion**, not ONLYOFFICE's logical content object (MLR-28), so
  `ApiParagraph.GetElementsCount()`/`GetElement(i)` count portions: text that shares formatting is ONE child here.
  Fourth, the snapshot is a copy: it does not track later edits, and its setters do not write back to the
  document (a live child run refuses `AddText`, no setters are exposed on the snapshot). It adds no Undo action.
- **Accept if:** seeding one paragraph as plain `AB` + bold/20pt `CD`, the fixture reads `GetElementsCount()`
  = 2, `GetElement(0).GetText() = "AB"`, `GetElement(1).GetTextPr()` = bold/20pt/non-underlined, `GetElement(2) = null`,
  the paragraph mark bold/20pt, and a whole-paragraph selection's `GetTextPr()` = `null` for bold and size but a
  concrete font family; only after every read assertion passes does it append the marker `PASSED`, and the gate
  asserts through UNO that `ABCD` survived with `AB` at 100/12, `CD` at 150/20, the marker present and exactly
  **one** Undo action (`tests/test_text_pr_read.py`, `tests/plugins/text-pr-read`). A wrong count, a detached
  default leaking into a live read, a non-`null` mixed value, a reformatted seed, a missing marker or more than
  one Undo step is a failure.
- **Record:** body string and every portion's text/`CharWeight`/`CharHeight`, the undo-action count, and the
  `command|ok`/`command|error` host-log line.

#### MLR-28 `ApiParagraph.AddElement(element, nPos)` indexes Writer **portions**, not ONLYOFFICE's logical
paragraph children, and only `ApiRun` is modelled, Writer only (M)
- **Difference:** upstream `AddElement(oElement, nPos)` (`word/apiBuilder.js:11484`) appends when `nPos` is
  undefined and splices `Add_ToContent(nPos, …)` **before** the logical child at `nPos` otherwise; valid
  indexes are `0..GetElementsCount()` (`Content.length - 1`, includes the ParaEnd mark), and an out-of-range,
  negative or non-integer `nPos`, an unsupported element type or a run already in the document all return
  `false` without an edit (`:11487`). Accepted element types are
  `ApiRun | ApiInlineLvlSdt | ApiHyperlink | ApiFormBase | ApiMath` (`private_IsSupportedParaElement`,
  `:36501-36511`). Three limits are recorded. First, **Writer only**: a Writer paragraph has no cell/impress
  surface, so `writer.insertRunAt` refuses a Calc session. Second, our "child" is a **Writer text portion**,
  not a logical content object: Writer merges adjacent same-format text into one portion, so a paragraph
  seeded as plain `AB` + plain `CD` is ONE child here while upstream would see two runs; a caller that
  computes `nPos` from the number of separately added runs therefore hits a different boundary when the
  neighbours share formatting. Third, only `ApiRun` is modelled: hyperlinks, form fields, inline content
  controls and maths return `false` instead of being inserted (`ApiInlineLvlSdt`/`ApiHyperlink`/… are absent).
  The inserted run is one contiguous text block with one character-property set (MLR-24), inserted as one
  Undo step.
- **Accept if:** with one paragraph of two differently-formatted portions `AB` (plain) and `CD`
  (underline) and a bold run `XY`, `paragraph.AddElement(run, 1)` returns `true` and yields body `ABXYCD`:
  `XY` at `CharWeight >= 150`, `AB` and `CD` at `100`, exactly one Undo action, and one Undo restores
  `ABCD` (`tests/test_paragraph_index_insert.py`, `tests/plugins/paragraph-index-insert`). The shim unit
  (`tests/test_api_shim.js`) must return `true` for an append (omitted `nPos`) and for a valid index, and
  `false` (never a throw) for an unsupported element, a run already added or an out-of-range/non-integer
  index. Appended text at the wrong end, an off-by-one index, formatting that reaches `AB`/`CD`, more than
  one Undo step, or an accepted out-of-range index is a failure.
- **Record:** body string, every portion's text plus `CharWeight`, whether the seed portions stayed at
  `100`, the undo-action count, and the body after one Undo.

#### MLR-30 `ApiDocument.GetAllParagraphs` / `GetCurrentParagraph` list body paragraphs only, Writer only (S)
- **Difference:** upstream `ApiDocumentContent.GetAllParagraphs()` (word/apiBuilder.js:6978) returns
  `Document.GetAllParagraphs()` as `ApiParagraph[]` and `GetCurrentParagraph()` (:7080) returns the paragraph the
  cursor is in (`Document.GetCurrentParagraph()`; `CDocument` resolves it from `Controller.GetCurrentParagraph`,
  `Editor/Document.js:12190`, which uses the **selection start** when a selection spans paragraphs). The host adds
  `writer.currentParagraph` (a read) and two shim methods; both return `ApiParagraph` handles backed by
  `writer.paragraphCount`/`paragraphText`, so `GetElement(i)`, `GetAllParagraphs()[i]` and
  `GetCurrentParagraph().GetText()` agree. Three differences are recorded. First, **body paragraphs only**:
  `writerParagraphs()` enumerates the Writer body and skips text tables (it filters on the
  `com.sun.star.text.Paragraph` service), so a table and its cell paragraphs are neither counted nor returned --
  upstream's content tree includes table content. Second, **Writer only**: `writer.currentParagraph` refuses a
  Calc session. Third, `GetCurrentParagraph()` answers `null` when the cursor is not inside an enumerated body
  paragraph (measured: inside a table cell), which is upstream's "no current paragraph" case; the containment
  rule is the last body paragraph whose start is at or before the selection start
  (`XTextRangeCompare.compareRegionStarts`, measured on 25.8.7.3: 1 = paragraph starts before the caret,
  0 = same position, -1 = after), so a caret on a paragraph's end mark belongs to that paragraph. Neither method
  edits the document or adds an Undo action.
- **Accept if:** seeding body paragraphs `ALPHA`/`BETA`/`GAMMA` with the selection spanning from inside `BETA` to
  inside `GAMMA`, `GetAllParagraphs()` returns three paragraphs whose texts equal `GetElement(i)` in order,
  `GetCurrentParagraph().GetText()` is `BETA` (the selection start, not `GAMMA`), and after appending a marker to
  it the body is `ALPHA`/`BETAPASSED`/`GAMMA` with exactly one Undo action; a body paragraph after a text table is
  still enumerated while the table's cell text is not (`tests/test_paragraph_list.py`, `tests/plugins/paragraph-list`).
  A wrong length, a wrong order, `GAMMA` as the current paragraph, a table paragraph leaking into the list, a
  reformatted seed or more than one Undo step is a failure.
- **Record:** the body paragraph texts before and after, the current paragraph index/text, the table fixture's
  paragraph list, and the undo-action count.

#### MLR-31 `ApiParagraph.RemoveElement(nPos)` / `RemoveAllElements()` empty Writer **portions** and leave
one empty portion, Writer only (M)
- **Difference:** upstream `ApiParagraph.RemoveElement(nPos)` (`word/apiBuilder.js:11359`) returns `false` when
  `nPos < 0 || nPos >= Content.length - 1`, otherwise removes one content element, runs `CorrectContent()` and
  returns `true`; `RemoveAllElements()` (`:11380`) removes all content, runs `CorrectContent()` and returns `true`.
  `CorrectContent()` re-adds an empty run, so a paragraph always keeps **at least one** element. The host adds two
  native ops (`writer.removeChild`, `writer.clearParagraphChildren`) that set the targeted portion's string to `""`;
  measured on 25.8.7.3 a delete-portion-text leaves exactly one empty portion and the paragraph count unchanged,
  which is the same observable shape as upstream's `CorrectContent()`. Three limits are recorded. First, **Writer
  only**: both ops refuse a Calc session (`text runs are Writer-only`). Second, the unit is a Writer **text
  portion**, not ONLYOFFICE's logical content object (MLR-28): Writer merges adjacent same-format text into one
  portion, so a caller that counts separately-added runs reaches a different boundary when neighbours share
  formatting. Third, `RemoveElement` cannot express "remove only the text, keep the element object": the element
  survives as an empty portion, and because Writer coalesces adjacent same-format text, a later `AddText` at the
  paragraph end merges into the neighbouring portion (measured `CD` + `AddText("PASSED")` → one `CDPASSED` portion);
  upstream would coalesce the same way. An out-of-range or non-integer `nPos` returns `false` with no edit.
- **Accept if:** with a paragraph of `AB` (plain) then `CD` (bold 150), `RemoveAllElements()` returns `true` and
  leaves one empty portion, rebuilding with `AddElement` then `RemoveElement(0)` leaves body `CD`, and appending the
  marker yields body `CDPASSED` with exactly one remaining portion at `CharWeight 150` and exactly **one** Undo
  action; a refused `RemoveElement(99)` returns `false` and edits nothing (`tests/test_paragraph_remove.py`,
  `tests/plugins/paragraph-remove`). The shim unit (`tests/test_api_shim.js`) must return `false` (never a throw) for
  a negative, fractional or string index and for a positive out-of-range index, and `true` for a valid one; detached
  paragraphs must keep one empty part after either method. A lost element (zero portions), an edit on a refused
  index, a lost `CharWeight`, or more than one Undo step is a failure.
- **Record:** body string, every portion's text plus `CharWeight`, the portion count after each removal, the
  undo-action count, and the host-log `command|ok`/`command|error` line.

#### MLR-32 Calc range read/write acts on the live sheet with four recorded limits, Calc only (M)
- **Difference:** the Calc `ApiWorksheet`/`ApiRange` surface is mapped onto real sheet cells, but with limits that
  ONLYOFFICE does not have. (1) `ApiRange.ForEach` iterates one rectangular range **row-major** and the host caps
  it at 256 visited cells: a larger range is refused with a `RangeError` **at the JS shim** before any visit
  (`extension/js/api_shim.js`); the native `calc.iterationBounds` guard is the same 256-cell bound, but it throws a
  C++ exception that aborts the command and cannot be caught in JS, so the cap is proven at the shim layer
  (`tests/test_api_shim.js`), never inside a real-document fixture. (2) `ApiRange.SetNumberFormat` accepts only the
  seven pinned date codes the Date Picker emits plus the plain-text code `"@"` that `fixer` applies before a rate
  write (MLR-16's scope is the value write path, not formatting; the `"@"` extension is MLR-60); any other code is
  refused with `unsupported number format code` instead of being applied, and `GetNumberFormat` returns the **stored
  format code** normalised by Calc to uppercase date tokens (`"yyyy-mm-dd"` reads back `"YYYY-MM-DD"`) while `"@"`
  is stored verbatim, not a formatted value.
  (3) `ApiRange.GetValue` returns typed values: the bare value for a single cell, a row-of-rows array for a
  rectangle, and a **JSON `null`** for an empty cell (NOT `""`), because the native reader maps an empty `Any` to
  `null`. (4) `ApiRange.Clear` empties exactly the addressed cell(s) and leaves neighbours untouched.
  (5) `ApiWorksheet.GetSelection` returns the current selection only when it is a **single rectangular** cell
  range on the active sheet; a multi-area selection (`XSheetCellRanges`) or a selection on a non-active sheet is
  refused with an error instead of being flattened.
- **Accept if:** `Api.GetActiveSheet().GetName()` returns the real active sheet name; `GetRange(addr)` addresses
  that sheet; a rectangle `GetValue` returns the seeded rows in row-major order and a single-cell `GetValue` returns
  the bare value; `ForEach` visits row-major and a write through a visited `ApiRange.SetValue` lands in the sheet;
  `SetNumberFormat("yyyy-mm-dd")` on a numeric cell changes that cell's stored number format to the corresponding
  date code (read back case-insensitively with the date tokens present) and `SetNumberFormat("0.00")` is refused
  with an error and edits nothing; `Clear()` on one cell returns `true`, empties only that cell and leaves a
  neighbour unchanged; and the whole in-command sequence is exactly **one** Undo action. A lost value, a wrong
  cell, a neighbour edited by `Clear`, a formatting setter accepted with no effect, an applied non-date code, or
  more than one Undo step is a failure.
- **Record:** the sheet name, the rectangle and single-cell read shapes, the `ForEach` visit order and the write it
  produced, the normalised format code `GetNumberFormat` returned, the refusal text for the non-date code, the
  neighbour cell after `Clear`, and the undo-action count (`tests/test_calc_range_read.py`,
  `tests/plugins/calc-range-read`). `GetSelection` is proven separately on a real single rectangular selection,
  including a refused multi-area selection (`tests/test_replace_text_smart.py`, `tests/plugins/replace-text-smart`).

#### MLR-33 SearchAndReplace is a literal, case-sensitive whole-document replace in Writer (M)
- **Difference:** `ApiDocument.SearchAndReplace({searchString, replaceString, matchCase})` is mapped onto UNO
  `XReplaceable.replaceAll` over the whole Writer body (`src/api_bridge.cxx`, `writer.searchAndReplace`) with
  `SearchRegularExpression=false` and `SearchCaseSensitive=true`. The mapping is **literal only, no regex**: the
  search string is matched as plain text, so a pattern character (for example `.*` or `[`) is not interpreted;
  upstream ONLYOFFICE applies the caller's string the same way, but the host offers no regex mode, so a caller
  that wanted a regular expression gets a literal match (and therefore no match where a regex would have hit).
  `matchCase` **must be `true`**: the shim refuses `false`/non-boolean, and the native bridge refuses the same,
  so a case-insensitive request is an error rather than a case-insensitive replace. The mapping is **Writer
  only**: it is refused in a Calc session, and the sheet/cell and slide surfaces are not covered by it. The whole
  call is **one Undo action** (one native edit), not one action per match.
- **Accept if:** with a Writer paragraph `Ada Lovelace 12 St James Square`, `SearchAndReplace({searchString:
  "Ada Lovelace", replaceString: "Grace Hopper", matchCase: true})` makes the body contain `Grace Hopper` and
  no longer contain `Ada Lovelace`; a following `SearchAndReplace({searchString: "ada", replaceString: "ZZZ",
  matchCase: true})` changes nothing (no `ZZZ` in the body, the body is byte-identical to the state after the
  first call) because the match is case-sensitive; and the whole in-command sequence is exactly **one** Undo
  action. A regex-metacharacter search string that matched nothing because it was treated literally, a
  case-insensitive replace that changed text, a body that still holds the search string, a `ZZZ` inserted by the
  case-sensitive miss, or more than one Undo step is a failure. The shim unit (`tests/test_api_shim.js`) must
  keep refusing a missing/extra property, a non-string search string, an empty search string and
  `matchCase !== true`.
- **Record:** the body string before and after each call, the search string, the replacement string, the
  `matchCase` value, the undo-action count, and the host-log `command|ok`/`command|error` line
  (`tests/test_search_replace_live.py`, `tests/plugins/search-replace-live`).

#### MLR-34 `ApiWorksheet.GetActiveCell` returns the Calc cursor cell, not the selection bounds (M)
- **Difference:** `Api.GetActiveSheet().GetActiveCell()` returns an `ApiRange` built from the existing
  `calc.activeCell` native op (`src/api_bridge.cxx`, `extension/js/api_shim.js`) as
  a command-tagged single-cell range. With a 1×1 selection the address is known. For a larger rectangle
  the host reads `.uno:GoToCell` status on the frame and requires one view of the model, an absolute A1
  address and a cursor inside the selected rectangle. Multiple areas, missing or unsupported status,
  and oversized selections are refused. `GetSelection()` still returns the whole rectangle. The method is
  **Calc only** (the op is under the `calc.` namespace and is refused in a Writer session). `GetActiveCell()`
  takes **no arguments**; the shim throws `TypeError` for any argument. The returned value is a plain
  `ApiRange`, so only the range surface implemented in this host (`GetValue`, `SetValue`, `Clear`, `ForEach`,
  `GetNumberFormat`, `SetNumberFormat`, `GetClassType`) is meaningful on it.
- **Accept if:** with `C3` holding `seed-c3-value` and `C3` selected, `GetActiveCell()` returns an object whose
  `GetClassType()` is `"range"` and whose `GetValue()` is `seed-c3-value`; `GetActiveCell("C3")` throws; and the
  command's single write (marker `PASSED` in `A1`) is exactly **one** Undo action. A wrong cell, a non-range
  object, an accepted argument, a successful call with no selection, or more than one Undo step is a failure.
  Repeat with C3 active at the right of B3:C3 and a distinctive B3 value: the result must still be C3.
- **Record:** the selected address, the value read through the returned range, the `GetClassType()` string, the
  refusal text for the argument, the marker cell, and the undo-action count
  (`tests/test_calc_active_cell.py`, `tests/plugins/calc-active-cell`).

#### MLR-35 `executeMethod("GetVersion")` returns the host version, not the editor version (S)
- **Difference:** `Asc.plugin.executeMethod("GetVersion", [], cb)` is answered with the host's own version
  string (`1.0.0`, `src/document_bridge.cxx`, `document_bridge.cxx:383`) rather than the ONLYOFFICE editor
  build number. Plugins use it only as a capability probe (`GetVersion -> undefined ? PasteText : ...`), so a
  monotonic host version string is honest; but a plugin that parses or compares it against a real editor
  version must not assume ONLYOFFICE's numbering. The call is a **read** (it is in the read-only grant
  allowlist) and works in both Writer and Calc.
- **Accept if:** on a live Writer session `executeMethod("GetVersion")` calls back with the non-empty string
  `1.0.0`, and the same call on Calc answers `1.0.0` (proven together with `GetSelectionType` by
  `tests/test_version_probe.py:83,123`). An empty/undefined reply, a number instead of a string, or a
  version that changes per document is a failure.
- **Record:** the version string returned in each editor and the host-log `method|ok|GetVersion` line
  (`tests/test_version_probe.py`, `tests/plugins/version-probe`).

#### MLR-36 `executeMethod("GetSelectionType")` reports only none/text/drawing-free selections (M)
- **Difference:** `executeMethod("GetSelectionType", [], cb)` answers ONLYOFFICE's `"none" | "text"` set
  (`src/document_bridge.cxx`, `document_bridge.cxx:385`). **Calc** always has an active cell, so a sheet
  selection is always `"text"`. **Writer** answers `"text"` only for a **non-empty** text selection and
  `"none"` otherwise. A graphical selection is reported as `"none"`: the host has no `"drawing"` branch, and a
  plugin that keys image handling off `"drawing"` gets `"none"` and must fall back to
  `GetImageDataFromSelection` (which the host supports). The call is a **read** and works in both editors.
- **Accept if:** a Writer session with a whole-paragraph selection answers `"text"` and records
  `version=1.0.0 sel=text`; the same on Calc answers `sel=text` (`tests/test_version_probe.py:83,123`). A
  selection type outside `{"none","text"}`, `"drawing"` never being produced, or a Calc selection answering
  `"none"` is a failure.
- **Record:** the selection made in each editor, the `GetSelectionType` reply, and the host-log
  `method|ok|GetSelectionType` line (`tests/test_version_probe.py`, `tests/plugins/version-probe`).

#### MLR-37 `executeMethod("GetImageDataFromSelection")` re-encodes the selected graphic as base64 PNG (M)
- **Difference:** `executeMethod("GetImageDataFromSelection", [], cb)` answers
  `{src: "data:image/png;base64,…", width, height}` by asking the controller's `XTransferableSupplier` for an
  `image/png` flavor (`src/document_bridge.cxx`, `document_bridge.cxx:486`). ONLYOFFICE returns the image the
  editor itself would copy. The host **re-encodes** whatever UNO exports, so the base64 payload is
  byte-different from the original file even when the pixels are identical, and `width`/`height` are the
  **exported PNG's** IHDR dimensions (read from the PNG header), not the shape's layout size or the source
  file's stated size. Only `image/png` is accepted: a selection whose transferable offers only other flavors
  fails with `selection contains no image` (**Writer only** in this host — the proof is a Writer graphic; a
  Calc cell selection has no image flavor and fails the same way). The call is a **read**.
- **Accept if:** with a 2×1 red/green PNG inserted and **selected** in Writer,
  `executeMethod("GetImageDataFromSelection")` calls back with an object whose `src` starts
  `data:image/png;base64,`, whose base64 decodes to bytes beginning with the PNG signature, and whose
  `width`/`height` are exactly `2`/`1` (non-square, so swapped dimensions fail)
  (`tests/test_stage14.py`, `tests/plugins/probe-real`). A missing `src`, a non-PNG payload, or the shape's
  layout size instead of the exported dimensions is a failure.
- **Record:** the selected image's true dimensions, the byte length of the base64 payload, and the host-log
  `plugin-test|image_data|…` line with the parsed `{src,width,height}` (`tests/test_stage14.py`). This gate
  needs the `PH_TEST_HOOKS` build, because `LogTest` is the only reporting channel.

#### MLR-38 `executeMethod("AddToolbarMenuItem"/"UpdateToolbarMenuItem")` renders page-local HTML buttons (M)
- **Difference:** `Asc.plugin.executeMethod("AddToolbarMenuItem", [config], cb)` and
  `executeMethod("UpdateToolbarMenuItem", [config], cb)` are answered by the page runtime itself
  (`extension/content/runtime.js:495`, `toolbarTabs`/`renderToolbar` at `runtime.js:122,352`) and never reach the
  native bridge. ONLYOFFICE places these items in the editor's own **Plugins** tab / ribbon; this host renders
  them as **flat HTML `<button>` elements inside the detached WebKitGTK page** (one `role="toolbar"` row per tab,
  text labels and hints only). Only the flat-button shape is accepted: `config` must be a single-element argument
  array of `{guid, tabs:[{text, items:[…]}]}` where each item is `{id, type:"button", text, hint?, icons?,
  lockInViewMode?, separator?}` and every payload property is on that allowlist. A different control type
  (`"toggle"`, nested `items`, `"big-button"` as the *type*), a duplicate `id`, a `guid` that is not the active
  plugin, or a call while the plugin page is not the active one **rejects** (callback `undefined`) — it does not
  render and does not fall back to a native control. Icons (`%theme-type%`/`%scale%`) and `separator` are
  presentation only and are dropped. Clicks arrive through
  `Asc.plugin.attachToolbarMenuClickEvent(id, fn)` page-locally (`runtime.js:554`); the host emits no
  `onToolbarMenuClick` event (`runtime.js:481`). `Update` replaces the whole rendered row set (the plugin's DOM is
  preserved); there is one live toolbar per plugin page.
  **Calc-verified only:** the live gate below is a Calc session; Writer and Impress have no gate for this surface
  yet, so the coverage row names `cell` alone.
- **Accept if:** on a live Calc session, a plugin that calls `AddToolbarMenuItem` with a `type:"button"` item whose
  `id` it then binds via `attachToolbarMenuClickEvent` shows a clickable **text** button for that item, and a
  **physical** click runs the bound handler so the real edit happens (Chinese Formatter's `Smart Convert` →
  `ReplaceTextSmart` writes B3:C3 and records exactly one Undo; `tests/test_smart_convert.py`, driven through
  `tests/test_upstream_chinese_formatter.py --physical-click`). A payload the allowlist does not name (an added
  property, a `"toggle"` item, a duplicate id, a foreign `guid`) must leave the previous toolbar unchanged and
  answer `undefined`; the shim unit (`tests/test_runtime.js`) must keep rejecting exactly those shapes and must keep
  invoking only the currently registered handler per id. A rendered button whose click does not reach the plugin
  handler, a native-ribbon placement claim, or an accepted out-of-allowlist payload is a failure.
- **Record:** the payload sent, the visible button text/hint, whether the click reached the handler, the resulting
  cell contents and Undo count, and the host-log `command|ok`/`command|error` line
  (`tests/test_runtime.js`, `tests/test_upstream_chinese_formatter.py`, `tests/test_smart_convert.py`).

#### MLR-39 `window.Asc.PluginWindow` is a native GTK dialog, not an editor child window (M)
- **Difference:** a plugin that constructs `new window.Asc.PluginWindow()` and calls `.show(options)` gets a
  **native GTK dialog** hosting the plugin's local HTML page
  (`extension/content/runtime.js:232` constructor, `modalTarget` at `runtime.js:180`; native dialog at
  `src/webhost_linux.cxx:536-745`), not an ONLYOFFICE in-editor child window. The export exists only when the page
  has the native modal channel and an active `guid` (`runtime.js:443`); a page without it (for example a nested
  frame or a plugin page whose handshake never set the guid) has `window.Asc.PluginWindow === undefined`, so
  upstream code that guards on the export falls through and code that calls it unguarded throws `TypeError`. The
  accepted `options` keys are exactly `url, description, isModal, isVisual, size, EditorsSupport, buttons`
  (any other key rejects with `Unsupported modal options`); `isModal` must be a boolean and `isVisual` must be
  `"true"`. `buttons` must be 1–2 entries of `{text, primary?}`, each label trimmed, non-empty and at most **160
  UTF-8 bytes**; the first button is id **0** (primary) and the second id **1**, and the host's Cancel/Escape/close
  box reports **-1** to the runtime, which delivers it to the plugin as **1** (upstream reads only 0/1). `size`
  is an optional `[width, height]` of integers **100–4000** (default `450×380`). `url` must resolve to a
  same-origin page under the plugin origin whose path ends `.html` (no `%`, `\`, `?`, `#`, whitespace, control
  characters or `..` segments). A window opens **only** from a current toolbar opener with no other dialog open
  (`Modal requires a current toolbar action and no open dialog`); a non-modal report window (`isModal:false`)
  survives its button press so the parent can still `command(...)` the child and then `close()` it, while a modal
  form tears down on its button. `activate` and other ONLYOFFICE `PluginWindow` methods are **not** implemented.
- **Accept if:** on a live Calc session the unmodified Chinese Formatter Settings action opens a visible native
  dialog whose child page shows the form (Select all / Invert selection), a physical **Save** (or Escape→Return)
  closes/reopens it, and **no** B3:C3 / D3 cell, note, format or Undo/Redo state changes
  (`tests/test_upstream_chinese_formatter.py --settings`, also proving the non-modal report path via
  `tests/test_smart_convert.py`'s Apply & Save). The shim unit (`tests/test_runtime.js`) must keep refusing a bad
  `isVisual`/`isModal`, an unknown option key, an empty or over-long title/button label, a bad `size`, a
  cross-origin or non-`.html` `url`, an open attempt without a current toolbar opener, and a second concurrent
  dialog; and must keep delivering button `0`/`1` and mapping `-1`→`1`. A dialog that never becomes visible, a
  mapped Editor window instead of a native dialog, an accepted out-of-contract option, or a button id the plugin
  cannot distinguish is a failure.
  **Calc-verified only:** the live gates below are Calc sessions; Writer and Impress have no gate for this surface
  yet, so the coverage row names `cell` alone.
- **Record:** the options passed, the visible dialog title and button labels, which button was physically pressed,
  the button id the plugin received, and the unchanged cell/Undo snapshot
  (`tests/test_runtime.js`, `tests/test_upstream_chinese_formatter.py`, `tests/test_smart_convert.py`).

#### MLR-40 `ApiRange` row/column getters report the range's top-left cell and size (M)
- **Difference:** `ApiRange.GetRow()`/`GetCol()` return the **1-based** row/column of the range's **top-left**
  cell, and `GetRowsCount()`/`GetColumnsCount()` return the range **height/width**. Both are answered by the
  new read-only native op `calc.rangeBounds(sheet, addr) -> [startCol, startRow, endCol, endRow]` (zero-based)
  plus arithmetic in `extension/js/api_shim.js`. ONLYOFFICE builds the same numbers from its selection box, so
  a multi-cell range reports its first cell rather than an error. The getters are **read-only**: unlike the
  write paths they do **not** require a command Undo context, an unprotected sheet, or a standalone (merged/array
  free) cell, because a plugin may read an address while no command is running and a protected sheet still has
  addresses. **Calc only** in this host: there is no `calc.` session in Writer/Impress, so the row names `cell`
  alone.
- **Accept if:** with `B2:C3` populated, `GetRange("B2:C3")` answers `GetRow()===2`, `GetCol()===2`,
  `GetRowsCount()===2`, `GetColumnsCount()===2`, and `GetRange("AA10")` answers `10`/`27`/`1`/`1`
  (`tests/test_calc_range_read.py`, `tests/plugins/calc-range-read`), with the command still producing exactly
  one Undo action. A 0-based answer, a count that is an end index, a wrong corner for a multi-cell range, or a
  getter that fails on a protected/merged cell is a failure.
- **Record:** the four values read for both ranges and the undo-action count
  (`tests/test_calc_range_read.py`, `tests/plugins/calc-range-read`).

#### MLR-41 `executeMethod("AddContextMenuItem"/"UpdateContextMenuItem")` renders a flat native menu (M)
- **Difference:** `Asc.plugin.executeMethod("AddContextMenuItem", [config], cb)` and
  `executeMethod("UpdateContextMenuItem", [config], cb)` reach the page runtime
  (`extension/content/runtime.js:506`, `flattenMenu` at `runtime.js:112`, `setContextMenuItems` at
  `runtime.js:546`) and are then drawn by the native interceptor (`src/context_menu.cxx`, driven from
  `src/plugin_panel.cxx:192`). ONLYOFFICE renders these as a **nested** context-menu tree; this host
  **flattens** it: `flattenMenu` recurses into `item.items`, so a parent node that has children contributes
  **no** entry of its own and every leaf is inserted as one flat native menu item after a separator. The
  accepted shape is an items array of `{id, text, items?}`; a leaf needs an `id` and its `text` (or `text[lang]`)
  is the label. `Update` sends the **full replacement list** (not a merge), so only the last call's items are
  current; both calls share one native cache entry keyed by the plugin session. The click still runs the real
  UNO entry point — `vnd.pluginhost:<pluginId>:<itemId>` through the frame's `ProtocolHandler`
  (`src/menu_dispatch.cxx`) — and the page receives it via `Asc.plugin.attachContextMenuClickEvent(id, fn)`.
  **Difference that is NOT accepted:** the flattened tree loses ONLYOFFICE's parent grouping (a submenu header
  never renders) — a plugin that relies on grouped submenus sees a flat list.
  **Calc-verified only:** the live gate is a Calc session; Writer and Impress have no gate for this surface yet,
  so the coverage row names `cell` alone.
- **Accept if:** on a live Calc session a plugin that calls `AddContextMenuItem` then `UpdateContextMenuItem`
  shows each call in the native cache (`protocol|contextMenu|<id>|items=1`, twice), a **physical** right-click
  makes LibreOffice expose the Update's item as a **visible** `ROLE_MENU_ITEM` via AT-SPI, and a **physical**
  click on that item dispatches `ctxmenu|click|…|live-update` and runs the bound handler so the real edit
  happens (B1 is written); the earlier Add handler is still bound after Update (internal `MenuDispatch` of
  `live-add` writes A1). `tests/test_context_menu_live.py` with `tests/plugins/context-menu-live`. A menu item
  that never becomes visible, a click that does not reach the plugin handler, a `TODO`-level API reply treated
  as proof, or an accepted nested-submenu claim without a visible submenu is a failure.
- **Record:** the item payloads, the visible menu label AT-SPI saw (and its on-screen rectangle), whether the
  physical click reached the handler, the resulting cell contents, and the host-log `ctxmenu|returned` /
  `ctxmenu|click` lines (`tests/test_context_menu_live.py`, `tests/plugins/context-menu-live`).

#### MLR-42 `ApiParagraph.GetParaPr()` / `ApiParaPr` paragraph formatting covers six properties (M)
- **Difference:** `ApiParagraph.GetParaPr()` returns an `ApiParaPr` snapshot of the paragraph's formatting, and the
  setters `SetJc`, `SetSpacingBefore`, `SetSpacingAfter`, `SetIndLeft`, `SetIndRight` and `SetIndFirstLine` write it
  through a new native op pair `writer.getParaProps` / `writer.setParaProps`
  (`extension/js/api_shim.js:334-374`, `src/api_bridge.cxx:661-734`). ONLYOFFICE backs `ApiParaPr` with the
  paragraph's `Pr` copy (`word/apiBuilder.js:11260`) and converts twips with `private_Twips2MM`
  (`:36647`); this host maps **exactly six** fields and nothing else:
  - `jc`: `left|right|center|both` ⇄ UNO `ParaAdjust` `LEFT/RIGHT/CENTER/BLOCK`. Any other string is refused.
  - the five distances `spacingBefore`, `spacingAfter`, `indLeft`, `indRight`, `indFirstLine` (twips) ⇄
    `ParaTopMargin`, `ParaBottomMargin`, `ParaLeftMargin`, `ParaRightMargin`, `ParaFirstLineIndent`
    (1/100 mm), with `1/100 mm = round(twips * 2540 / 1440)` in both directions. A non-finite or
    unrepresentable value is refused; an unknown key is refused rather than silently ignored.
  Anything outside that set (borders, shading, tabs, outline level, keep-with-next, `Numbering`, …) is **not**
  implemented and is refused by name, so a plugin that sends an unnamed key gets an error, not a partial write.
  `GetParaPr()` returns a **fresh snapshot**: mutating it does not touch the document until a setter is called,
  matching upstream's "copy" semantics rather than a live handle.
  **Extension beyond upstream sdkjs:** `cvbuilder` and `zotero` call `SetJc`/`SetSpacingAfter`/`SetIndLeft`/
  `SetIndFirstLine` **directly on an `ApiParagraph`**, which upstream does not define (only `ApiParaPr` has them,
  so upstream ignores such a call). This host answers the direct calls as a pass-through to the same
  `writer.setParaProps` so the plugin's later `GetParaPr()` read matches what it asked for; that direct-call
  surface is an intentional extension, recorded as MAPPED-LIMITED, never as a `DONE` of a real sdkjs method.
  **Writer only:** the native pair is guarded by an `XTextDocument` query and answers
  `paragraph properties are Writer-only` on a Calc/Impress/PDF session.
  **Detached paragraphs** (`Api.CreateParagraph()` before insertion) carry no live paragraph mark, so the
  `ApiParagraph` direct setters record the six properties in a local `ApiParaPr` instead of calling
  `writer.setParaProps`. Previously that form threw `detached paragraph formatting is not supported`; MLR-46 now
  **carries** those six properties across `ApiDocument.Push(paragraph)` into the appended Writer paragraph.
  `GetParaPr()` on a detached paragraph returns the same local object, so a caller can observe what it set.
- **Accept if:** on a live Writer document whose first body paragraph starts with `First`, a plugin inside one
  `callCommand` calls `SetJc("center")` and `SetSpacingAfter(240)` on `GetDocument().GetElement(0)`, reads them
  back through `GetParaPr()` (`GetJc()==="center"`, `GetSpacingAfter()===240`), and appends `PASSED`; the paragraph
  is `ParaAdjust==CENTER (3)` and `ParaBottomMargin==423` (= `round(240*2540/1440)`), there is **exactly one**
  Undo action, and that Undo restores both the seed text and the original `LEFT`/`0` formatting
  (`tests/test_paragraph_props.py`, `tests/plugins/paragraph-props`). The shim unit must keep the six
  getter/setter round-trips, refuse an unknown `jc` and a non-finite distance, return a fresh snapshot
  (`GetParaPr()` twice is not the same object), and issue exactly one `writer.setParaProps` per setter
  (`tests/test_api_shim.js`). A 0-based/loose twips conversion, an accepted unknown key, a getter that returns a
  constant instead of the live value, or more than one Undo step is a failure.
- **Record:** the alignment and spacing read back, the UNO `ParaAdjust`/`ParaBottomMargin` observed, and the
  Undo-action count and restore result (`tests/test_paragraph_props.py`). **Live-proven subset:** indexed
  paragraph `jc` + `spacingAfter` only; the selection (`null` target) path, `spacingBefore`, `indLeft`,
  `indRight` and `indFirstLine` are implemented and unit-gated but **not** live-proven, and must be stated as such.

#### MLR-43 `ApiRange.GetAddress()` / `Api.GetSelection()` format the live Calc selection (M)
- **Difference:** `Api.GetSelection()` returns `Api.GetActiveSheet().GetSelection()`
  (`extension/js/api_shim.js:598-600`), matching upstream `cell/apiBuilder.js:1227` literally, so the
  `ApiWorksheet.GetSelection` preconditions and errors in MLR-32 apply unchanged. `ApiRange.GetAddress()`
  (`extension/js/api_shim.js:166-189`) formats the native `calc.rangeBounds` result as an xlA1 address and
  `ApiRange.Address` is `GetAddress(true, true)` (`:190-194`). The shim never parses the range address string:
  the bounds stay zero-based, and whole-column/whole-row forms are recognised from the native rows/columns.
  - Single cell: `B2` / `$B$2`; rectangle: `A1:B2` / `$A$1:$B$2`.
  - Whole column: `A:A` / `$A:$A`; whole row: `1:1` / `$1:$1`.
  - A reversed range formats top-left first (`C3:B2` → `B2:C3`), because native `jsonBounds` normalises.
  Only the xlA1 branch and the no-`External`/no-`RelativeTo` callers are proven. A non-`xlA1` `RefStyle`, a
  truthy `External`, or a non-null `RelativeTo` throws **before any native call** rather than returning a wrong
  address. `calc.rangeBounds` calls only `rangeOf` + `jsonBounds` and has no 256-cell iteration cap, so
  whole-column and whole-row reads are safe.
  **Calc only:** both members require a Calc active sheet; a Writer/Impress/PDF session answers through the
  existing MLR-32 errors. `ApiRange.Select` remains TODO: all eight real `.Select()` callers in the pinned
  marketplace corpus are Writer `ApiParagraph`/content-control callers, so it is not part of this rule.
- **Accept if:** on a live Calc document with C3 selected, a plugin inside one `callCommand` proves
  `B2`→`"B2"`/`"$B$2"` and `.Address==="$B$2"`, `A1:B2`→`"A1:B2"`/`"$A$1:$B$2"`,
  `A:A`→`"A:A"`, `1:1`→`"1:1"`, `Api.GetSelection().GetAddress(false,false)==="C3"`, and `xlR1C1` throws;
  it then writes `PASSED` to A1. The independent UNO gate requires A1=`PASSED`, C3 and its seeded neighbours
  unchanged, and **exactly one** Undo (`tests/test_calc_getaddress.py`, `tests/plugins/calc-getaddress`). The
  shim unit must also prove one `calc.rangeBounds` per call and zero native calls for each refusal
  (`tests/test_api_shim.js`). A silent xlR1C1 answer, a document mutation by a getter, or an API reply without
  the document/Undo check is a failure.
- **Record:** the observed relative/absolute/whole-column/whole-row strings, the selection address, the A1
  marker, C3/neighbour values and the Undo-action count (`tests/test_calc_getaddress.py`). **Live-proven
  subset:** xlA1 with no `External` and no `RelativeTo`; the other refusals are unit-gated only.

#### MLR-44 `ApiParagraph.Select()` moves the Writer selection onto the paragraph (M)
- **Difference:** upstream `word/apiBuilder.js:12847` does
  `RemoveSelection(); Paragraph.SelectAll(); Document_SetThisElementCurrent(); return true;`. This host maps it to
  one new native op, `writer.selectParagraph(index)` (`src/api_bridge.cxx`), which resolves the paragraph through
  the existing body enumeration and calls `XSelectionSupplier.select(paragraphRange)` on the view controller.
  The shim (`extension/js/api_shim.js:430-443`) validates zero arguments and refuses a detached paragraph with
  `TypeError` **before** any native call.
  - Selection is **not an edit**: the op opens no Undo context, and the empty command context is dropped, so
    `Select()` contributes **zero** Undo actions.
  - The paragraph index is resolved by the same `writerParagraphs()` enumeration that backs
    `ApiDocument.GetElement`, so indices agree with upstream; an out-of-range index throws.
  - **Writer only:** a Calc session is refused with `paragraph selection is Writer-only`.
  **Editor scope:** `docs/API_COVERAGE.csv` row `M0085 Select` is name-keyed across six editors; this rule proves
  **Writer `ApiParagraph` only**. `ApiRange.Select` (and therefore `ApiDocument.Search()[0].Select()`, used by
  `originality`) needs a separate native search op and stays TODO, as do the content-control
  (`ApiBlockLvlSdt`/`ApiInlineLvlSdt`) `Select` members that need a content-control object model.
- **Accept if:** on a live Writer document seeded with three real paragraphs (`ALPHA`/`BRAVO`/`CHARLIE`) and the
  caret inside the first, a plugin inside one `callCommand` calls `GetElement(1).Select()`, observes
  `GetCurrentParagraph().GetText()==="BRAVO"`, then appends `PASSED` to the last paragraph; the independent UNO
  gate requires the view selection to now read `"BRAVO"`, all three paragraphs to survive, exactly **one** Undo
  action (the marker edit, so `Select` contributed none) and no command error
  (`tests/test_paragraph_select.py`, `tests/plugins/paragraph-select`). The shim unit must prove one
  `writer.selectParagraph` call with the paragraph index for a live paragraph, a `TypeError` for a bad arity, and
  a `TypeError` with **zero** native calls for a detached paragraph (`tests/test_api_shim.js`). A `Select` that
  edits the document, leaves the selection where it was, or contributes an Undo action is a failure.
- **Record:** the observed selection string, the three paragraph strings after the marker, and the Undo-action
  count (`tests/test_paragraph_select.py`).

#### MLR-45 `ApiParagraph.Delete()` removes the paragraph and its mark in Writer (M)
- **Difference:** upstream `word/apiBuilder.js:11397` takes the paragraph's position in its parent
  (`this.Paragraph.GetIndex()`), returns `false` when there is no parent (`-1`), and otherwise removes one
  element from the parent content (`docContent.Remove_FromContent(posInParent, 1, true)`). This host maps it to
  one native op, `writer.deleteParagraph(index)` (`src/api_bridge.cxx:846-860`, dispatched at
  `:1401-1408`), which re-enumerates `writerParagraphs()`, resolves the paragraph by live index, and calls
  `XText::removeTextContent(paragraphRange)`. The shim (`extension/js/api_shim.js:494-510`) validates zero
  arguments and returns the native boolean.
  - **Measured semantics (25.8.7.3):** `removeTextContent` deletes the paragraph text **and its paragraph
    mark** — `ALPHA/BRAVO/CHARLIE` becomes `ALPHA/CHARLIE` with body `"ALPHA\nCHARLIE"` — and one Undo restores
    the paragraph in place. No empty paragraph is left behind.
  - **Index is re-resolved on every call.** A *stale* paragraph range silently deletes a **different** paragraph,
    so the op never caches a range. Each delete shifts later indexes, so a multi-paragraph caller must delete
    from the highest index down (zotero already does: `header.length - 1` downwards).
  - **Live paragraph handles are generation-guarded (slices 56-58).** `writerEpoch` is an **object identity**: every
    `ApiParagraph` (and every range from `GetRange()`, which inherits the paragraph's epoch) records the epoch it was
    resolved against, and any later epoch replacement makes it stale. The epoch advances at three points: (1)
    **command entry** — the shim IIFE returns a private rotator `advanceWriterEpoch`, and `CommandEngine::run`
    (`src/command_engine.cxx:209`) calls it once at the start of every `callCommand`, before `Asc` setup and plugin
    code, fail-closed if the shim did not supply a callable; (2) **post-success structural writes** inside a command —
    a successful `Delete`, `InsertTextForm`, `SetPlaceholderText`, `InsertContent` (all routes), `ReplaceTextSmart`
    Writer branch, or `SearchAndReplace`; (3) a failed/refused call does **not** advance it. `Delete()` on a stale
    handle returns `false` with no native call; guarded writes (`AddElement`, `AddDrawing`, `RemoveElement`,
    `RemoveAllElements`, `AddText`, `AddTabStop`, `AddLineBreak`, the paragraph text/para-property setters, `SetTabs`,
    `SetTextPr`, `Select`) and a stale range's `Select()` throw before native dispatch. `AddText` (paragraph and run)
    drops `\r` like upstream `CRun.AddText`, so text cannot split a paragraph and shift the ordinals. Re-read the
    handle with `ApiDocument.GetElement()` after any structural change. **Boundary:** without a native structural
    stamp there is no per-write detection *within* a single command — a structural change the conservative post-success
    bumps miss (a CR introduced by a path other than `AddText`, another plugin editing mid-command) is untracked, and
    a raw `__ph_call` caller bypasses the shim entirely. The cross-command case is live-proven:
    `tests/test_writer_command_handles.py` PASSes on the guarded build (`91d134f3…`) with `ALPHA / BRAVOPASSED /
    CHARLIE`, stale `Delete()===false` and stale `AddText`/`Select` throwing, and FAILs on the guard-less control
    (`ac9838c6…`) where the stale `Delete()` deletes the wrong paragraph. The shim unit proves zero native calls and no
    neighbour mutation for the guarded subset (`tests/test_api_shim.js`); there is no live gate for a same-command
    structural change made outside the bump set.
  - **Only paragraph:** Writer silently ignores the removal. Upstream returns `true` (`posInParent !== -1` even
    for the sole paragraph), but a `true` here would claim an edit that did not happen, so this host returns
    `false`. This is the one deliberate value difference and it is enumerated here.
  - **Undo:** the op opens no context of its own; `removeTextContent` joins the single `CommandEngine::run`
    context, so the whole `callCommand` stays **one** Undo action (titled `Plugin command #N`, not the raw
    `Delete Paragraphs`).
  - **Writer only:** a Calc session is refused with `paragraph deletion is Writer-only`.
  - **Detached paragraph:** `Api.CreateParagraph().Delete()` returns `true` once (no native call), then `false`.
- **Editor scope:** `docs/API_COVERAGE.csv` row `M0084 Delete` is name-keyed across four editors; this rule
  proves **Writer `ApiParagraph` only**. `ApiRange.Delete` (the `margin.Delete()` in zotero's style path) needs
  the same range-identity model as `Search` and stays `TODO`; the `cell`/`pdf`/`slide` `Delete` members stay
  `TODO`.
- **Accept if:** on a live Writer document seeded with three real paragraphs (`ALPHA`/`BRAVO`/`CHARLIE`), one
  `callCommand` deletes the middle paragraph, re-reads the list, deletes again by index (proving re-resolution),
  and gets `false` when only one paragraph remains; the independent UNO gate requires the surviving paragraph to
  carry the marker, **exactly one** Undo action whose title starts with `Plugin command #`, one Undo restoring
  `ALPHA/BRAVO/CHARLIE`, and no command error (`tests/test_paragraph_delete.py`,
  `tests/plugins/paragraph-delete`). The shim unit must prove one `writer.deleteParagraph` call with the live
  index, a `TypeError` with **zero** native calls for a bad arity, and true-then-false for a detached paragraph
  (`tests/test_api_shim.js`). A `Delete` that leaves an empty paragraph, edits a neighbour, opens a second Undo
  action, or reports `true` for the only paragraph is a failure.
- **Record:** the seed, surviving and restored paragraph lists, the body string, and the Undo-action titles
  (`tests/test_paragraph_delete.py`).

#### MLR-46 `ApiDocument.Push(paragraph)` appends one block to the Writer body (M)
- **Difference:** upstream `ApiDocumentContent.prototype.Push`
  (`/tmp/sdkjs2/word/apiBuilder.js:6773`) answers `false` for a non-paragraph or a paragraph already in the
  document (`IsUseInDocument`), answers `true` otherwise, and does **not** throw on arity. This host maps a
  detached `ApiParagraph` onto one new native op, `writer.appendParagraph(segments, paraProps)`
  (`src/api_bridge.cxx:873-917`, dispatched at `:1465-1474`):
  - **Append point:** one `XText::insertControlCharacter(PARAGRAPH_BREAK)` at `body->getEnd()`, then the new
    paragraph is re-resolved as the last entry of `writerParagraphs()`. Measured on 25.8.7.3: a
    paragraph/table/paragraph body grows by one paragraph at the very **end**, never inside or before a trailing
    table, and an empty detached paragraph still appends one (empty) body paragraph.
  - **Runs:** the shim flattens the detached paragraph's ordered parts into segments, `{text, props}` for runs
    and `{text}` for non-empty plain text; the native side reuses `insertSegmentsAt`'s two passes (text first,
    then per-run character properties). Measured split: bold `BRAVO` (`CharWeight` 150) followed by plain
    `CHARLIE` (`CharWeight` 100).
  - **Paragraph properties:** the six MLR-42 properties (`jc`, `spacingBefore`, `spacingAfter`, `indLeft`,
    `indRight`, `indFirstLine`) set on the **detached** paragraph are copied into `paraProps` and applied by
    `applyParagraphProperties` while the new paragraph is still empty, before the runs are inserted. This
    **lifts** MLR-42's old "detached paragraph formatting is not supported" refusal (noted there); properties
    outside the six are still refused by name. Measured: `ParaAdjust==3` (center) and
    `ParaBottomMargin==423` (240 twips).
  - **Undo:** the native op opens no context of its own; the paragraph break and the runs join the single
    `CommandEngine::run` context, so the whole `callCommand` is **one** Undo action. Measured title
    `Plugin command #1`; one `undo()` restores the seed `["ALPHA"]` and removes both pushed paragraphs.
  - **Repeat Push:** the shim tracks pushed detached paragraphs in a `WeakSet` and answers `false` with **zero**
    native calls on a second `Push` of the same object, matching upstream `IsUseInDocument`.
  - **Wrong receiver:** anything that is not a detached `ApiParagraph` (a live paragraph, a run, a bare
    object, `null`) throws `TypeError: Push: expected a detached paragraph` **before** any native call; a wrong
    arity throws `TypeError: Push: expected one paragraph`. Upstream would answer `false` for a non-paragraph;
    this host refuses instead, because a live paragraph's detached parts cannot be read and silently duplicating
    it would be wrong. This is the one deliberate value difference and it is enumerated here.
  - **Writer only:** the native branch refuses a Calc session with `paragraph push is Writer-only`.
- **Editor scope:** `docs/API_COVERAGE.csv` row `M0012 Push` is name-keyed across `cell;pdf;plugin;slide;word`;
  this rule proves **Writer `ApiDocument` only** and the row is narrowed to `word`/`MAPPED-LIMITED`/MLR-46.
  **Not covered:** `ApiParagraph.Push(run)` (termef's footnote path), an `ApiDocumentContent` receiver,
  `ApiTable`/`ApiBlockLvlSdt`/`ApiInlineLvlSdt` Push members, and the `cell`/`pdf`/`slide` Push members remain
  `TODO`.
- **Accept if:** on a live Writer document seeded with one real paragraph `ALPHA`, a plugin inside one
  `callCommand` builds a detached paragraph with a bold run `BRAVO`, plain text `CHARLIE`, and
  `SetJc("center")`/`SetSpacingAfter(240)` applied **before** the Push, pushes it, reads the paragraph list and
  `GetParaPr()` back, proves a repeat Push returns `false`, pushes an empty paragraph, proves five `TypeError`
  refusals, then appends `PASSED` to the pushed paragraph; the independent UNO gate requires paragraphs
  `ALPHA`/`BRAVOCHARLIEPASSED`/`""`, `BRAVO` `CharWeight>=150` and `CHARLIE` `<150`, `ParaAdjust==3`,
  `ParaBottomMargin==423`, exactly **one** Undo action titled `Plugin command #N`, one `undo()` restoring
  `["ALPHA"]`, and no `command|error` line (`tests/test_paragraph_push.py`, `tests/plugins/paragraph-push`). The
  shim unit must prove one `writer.appendParagraph` call with the exact segments/props, `false` with zero native
  calls on a repeat, and a `TypeError` with zero native calls for every wrong receiver
  (`tests/test_api_shim.js`). A duplicate paragraph, a lost run property, a dropped paragraph property, a second
  Undo action, or a refusal that reaches the document is a failure.
- **Record:** the paragraph list after the Push, the pushed portion `(text, CharWeight)` list, the UNO
  `ParaAdjust`/`ParaBottomMargin`, the Undo-action titles, and the restored paragraph list
  (`tests/test_paragraph_push.py`). **Live-proven subset:** both prebuilt releases 25.8.7.3 and 25.2.3.2.

#### MLR-47 `ApiTextPr` strikeout / double strikeout / caps / small caps / character spacing format existing Writer text (M)
- **Difference:** upstream `ApiTextPr` (`/tmp/sdkjs2/word/apiBuilder.js`) adds five more character
  properties to the same bounded subset as MLR-24/MLR-25/MLR-27. `SetStrikeout(:17573)`,
  `SetDoubleStrikeout(:17952)`, `SetCaps(:17980)` and `SetSmallCaps(:18009)` each take one boolean and
  return `this`; `SetSpacing(:17919)` takes a **number of TWIPS** or `null` to clear, and converts to
  1/100 mm with `private_Twips2MM` = `round(twips * 2540 / 1440)`. This host extends the **existing**
  `applyTextProperties` (`src/api_bridge.cxx`) and `readTextProperty` tables, so `writer.setTextPr` /
  `writer.getTextPr` keep their shape and the `ApiRun` / live child run / `ApiParagraph.GetTextPr()` /
  `ApiTextRange.GetTextPr()/SetTextPr()` inheritors get the five setters and getters for free:
  - **Properties:** `strikeout` -> `CharStrikeout` (`FontStrikeout.SINGLE` = 1 / `NONE` = 0);
    `doubleStrikeout` -> `CharStrikeout` (`DOUBLE` = 2 / `NONE` = 0); `caps` -> `CharCaseMap`
    (`CaseMap.UPPERCASE` = 1 / `NONE` = 0); `smallCaps` -> `CharCaseMap` (`SMALLCAPS` = 4 / `NONE` = 0);
    `spacing` -> `CharKerning` = `round(twips * 2540 / 1440)` (1/100 mm), `null` -> 0. A wrong JSON kind
    is refused with a `std::runtime_error` (`<key> must be a boolean` / `spacing must be a number of
    twips or null`), and unknown keys keep `unknown text property: <key>`.
  - **Reads:** booleans report `true` only for the non-NONE value; `spacing` reports back in TWIPS
    (`round(kerning / (2540/1440))`); a mixed selection (`XPropertyState::AMBIGUOUS_VALUE`) reads JSON
    `null`, unchanged from the MLR-25/MLR-29 null-means-mixed convention. A property value is never
    coerced: `GetSpacing()` returns `null` for a mixed selection and for a detached `SetSpacing(null)`.
  - **Caps vs small caps share one UNO property:** `CharCaseMap` is a single `sal_Int16`, so a single
    range that calls both `SetCaps(true)` and `SetSmallCaps(true)` holds only the last write
    (measured: `SMALLCAPS`). Upstream models them as separate booleans; this is the mapped limitation.
  - **Writer only:** this is **per-run character formatting**, not the paragraph mark; a Calc session
    has no text-character model and the native ops refuse it. `SetHighlight`/`GetHighlight` is **NOT**
    covered by this rule.
  - **Undo:** the formatters open no context of their own and join the single `CommandEngine::run`
    context, so one `callCommand` is **exactly one** Undo action (measured title `Plugin command #N`).
- **Editor scope:** the ten name-keyed `docs/API_COVERAGE.csv` rows (`SetStrikeout` M0210,
  `GetStrikeout` M0495, `SetDoubleStrikeout` M0154, `GetDoubleStrikeout` M0578, `SetCaps` M0115,
  `GetCaps` M0577, `SetSmallCaps` M0232, `GetSmallCaps` M0583, `SetSpacing` M0226, `GetSpacing` M0584)
  are narrowed to `word`/`MAPPED-LIMITED`/MLR-47/`ApiTextPr`. **Not covered:** `cell`/`pdf`/`slide`
  editors, `SetHighlight`/`GetHighlight`, and the separate-boolean caps-vs-small-caps distinction.
- **Accept if:** on a live Writer document seeded with real paragraphs `ALPHA` and `BRAVO` and `BRAVO`
  selected, a plugin inside one `callCommand` applies
  `Api.CreateTextPr().SetStrikeout(true).SetDoubleStrikeout(true).SetCaps(true).SetSmallCaps(true).SetSpacing(240)`
  through `range.SetTextPr(pr)`, reads the live selection back (`strikeout`/`doubleStrikeout`/`caps`/
  `smallCaps` = `true`, `spacing` = `240`), and appends `PASSED`; the independent UNO gate requires the
  body `ALPHA`/`BRAVOPASSED`, `BRAVO` `CharStrikeout == 1`, `CharCaseMap in {1,4}`, `CharKerning == 423`,
  `ALPHA` all default (`0`/`0`/`0`), exactly **one** Undo action titled `Plugin command #N`, one
  `undo()` restoring `["ALPHA"]`, and no `command|error` line (`tests/test_text_pr_extra.py`,
  `tests/plugins/text-pr-extra`). A lost property, a changed body, more than one Undo step, or a
  returned `true` with no observable edit is a failure.
- **Record:** the paragraph list after formatting, each portion's `CharStrikeout`/`CharCaseMap`/
  `CharKerning`, the Undo-action titles, and the restored paragraph list (`tests/test_text_pr_extra.py`).

#### MLR-48 `ApiParaPr` paragraph-flow members: line spacing, keep-next, keep-lines and outline level (M)
- **Difference:** this host extends MLR-42's six-property `ApiParaPr` with four more members, mapped through the
  same `writer.getParaProps` / `writer.setParaProps` pair and recorded in the same detached `ApiParaPr` so
  `ApiDocument.Push` carries them. All four property names and units were **measured** on 25.8.7.3 with an ODF
  flat-XML export as the physical-unit oracle; the inherited guesses in the plan were wrong in three places:
  - `SetSpacingLine(nLine, sLineRule)` -> `ParaLineSpacing` (`com.sun.star.style.LineSpacing{ Mode, Height }`).
    `"auto"` -> `Mode=PROP(0)` with `Height` as a **percentage** of one line: `Height = round(nLine * 100 / 240)`
    and `nLine = round(Height * 240 / 100)`. `"atLeast"` -> `Mode=MINIMUM(1)` and `"exact"` -> `Mode=FIX(3)`,
    both with `Height` in **1/100 mm** (not twips): `Height = round(twips * 2540 / 1440)`,
    `twips = round(Height * 1440 / 2540)` (360 twips -> 635 -> 0.25 in). Any other rule, a non-finite value, or
    a wrong arity is refused. UNO accepts `Height<=0` (and would persist a negative/zero ODF line height), so the
    native side **clamps** it to the `sal_Int16` range with a floor of 1/100 mm.
  - `SetKeepNext(boolean)` -> `ParaKeepTogether` (direct; ODF `fo:keep-with-next`). `SetKeepLines(boolean)` ->
    **`ParaSplit`, inverted** (ODF `fo:keep-together`): `SetKeepLines(true)` writes `ParaSplit=false`. These are
    two different flags; swapping them is a silent pagination regression, so the inversion is asserted in both the
    shim unit and the live gate.
  - `SetOutlineLvl(lvl)` -> `OutlineLevel` (a `short`). **`ParaOutlineLevel` does not exist** on a Writer
    paragraph range (`UnknownPropertyException`). Writer's `OutlineLevel` uses the same 1-based numbering as
    ONLYOFFICE's 0-based stored value plus one: `SetOutlineLvl(1)` -> `OutlineLevel=1` (measured: the Heading 1
    style itself carries `style:default-outline-level="1"` and reports UNO `1`), so the mapping is **identity**,
    not `+1`. A non-integer, an out-of-range `1..9`, or any non-`number`/`null` type is refused; omitted or
    `null` clears to `OutlineLevel=0`.
  **Readback:** `GetSpacingLineValue()/GetSpacingLineRule()`, `GetKeepNext()`, `GetKeepLines()` and
  `GetOutlineLvl()` read the live paragraph through the same snapshot. An unset property reads `undefined`; a
  cleared outline level reads `undefined` while the document holds `OutlineLevel=0`.
  **Detached paragraphs:** the four setters record into the local `ApiParaPr` (like MLR-42/MLR-46) and
  `GetParaPr()` reads them back before `Push`; a direct call on a detached `ApiParagraph` is the same
  intentional extension MLR-42 records.
  **Writer only:** the native pair refuses non-Writer sessions with `paragraph properties are Writer-only`.
- **Editor scope:** the nine name-keyed `docs/API_COVERAGE.csv` rows (`SetSpacingLine` M0159, `SetOutlineLvl`
  M0281, `GetOutlineLvl` M0301, `GetSpacingLineRule` M0440, `GetSpacingLineValue` M0441, `SetKeepLines` M0731,
  `SetKeepNext` M0732, `GetKeepLines` M1524, `GetKeepNext` M1525) are narrowed to
  `word`/`MAPPED-LIMITED`/MLR-48/`ApiParaPr`. **Not covered:** the `cell`/`pdf`/`slide` editors, page-break
  control (`SetPageBreakBefore`), widow/orphan control, borders/shading/tabs/numbering, and the separate
  DirectFormatting-vs-style distinction.
- **Accept if:** on a live Writer document whose first body paragraph is `First`, a plugin inside one
  `callCommand` calls `SetSpacingLine(360, "exact")`, `SetKeepNext(true)`, `SetKeepLines(true)` and
  `SetOutlineLvl(2)`, reads them back through `GetParaPr()`, and appends `PASSED`; the independent UNO gate
  requires `ParaLineSpacing` `{Mode:FIX(3), Height:635}`, `ParaKeepTogether=true`, `ParaSplit=false`,
  `OutlineLevel=2`, exactly **one** Undo action titled `Plugin command #N`, one `undo()` restoring
  `{Mode:PROP(0), Height:100}`, `ParaKeepTogether=false`, `ParaSplit=true`, `OutlineLevel=0`, and no
  `command|error` line (`tests/test_para_flow.py`, `tests/plugins/para-flow`). A lost property, an inverted
  keep flag, a twips/percent unit mix-up, more than one Undo step, or a returned `true` with no observable edit is
  a failure.
- **Record:** the observed `ParaLineSpacing` mode/height, `ParaKeepTogether`, `ParaSplit`, `OutlineLevel`, the
  Undo-action titles and the restored values (`tests/test_para_flow.py`). **Live-proven subset:** both prebuilt
  releases 25.8.7.3 and 25.2.3.2, first body paragraph only; the selection (`null` target) path is implemented and
  unit-gated but not live-proven.

#### MLR-49 `ApiStyle` named paragraph/character style catalogue (M)
- **Difference:** this host adds a minimal `ApiStyle` handle: a style is a **document-global named object**,
  not an index, and the shim keeps no registry. `ApiDocument.GetStyle(name)` answers an `ApiStyle` or `null`;
  `CreateStyle(name, type)` creates an idempotent style of type `"paragraph"` or `"run"`; `ApiStyle.GetName()`
  and `GetType()` read the family the style actually lives in. `GetTextPr()/GetParaPr()` return **write-through**
  property bags (setting a property edits the style itself), because the real styletemplates plugin mutates the
  returned Pr without an explicit `SetTextPr`/`SetParaPr`. Both Pr readers/converters are the **same** ones the
  range/paragraph MLRs use (`applyTextPropertySet`, `getParaPropsJson`), so a style cannot drift from a run.
  - `GetStyle`/`CreateStyle` resolve `"paragraph"` -> `ParagraphStyles` and `"run"` -> `CharacterStyles` only.
    Table, numbering, cell, page and frame styles are **not** exposed; an unsupported type is refused, never
    silently written into the wrong family. A run style cannot be created in `ParagraphStyles` (asserted live).
  - **Creation must use the document's `XMultiServiceFactory`** (`com.sun.star.style.ParagraphStyle` /
    `CharacterStyle`). Measured on 25.8.7.3: the global ServiceManager returns an empty reference. `CreateStyle`
    with an existing name returns the existing style without re-creating it (upstream contract).
  - `SetBasedOn(parent)` maps to `XStyle::setParentStyle`; a **missing** parent name is validated first because
    Writer silently accepts it as an empty parent (measured), and a non-style or a different family returns
    `false` with **no** native write (upstream returns `false`). `GetParentStyle` is not exposed.
  - **`GetTextPr`/`GetParaPr` are live bags:** each setter writes the whole property bag through
    `writer.setStyleProps` and refreshes the snapshot, so a fresh `Get*Pr()` reads the style's stored value.
    A style object has no UNO mixed state, so the reader passes an empty `PropertyState`.
- **Editor scope:** the three name-keyed `docs/API_COVERAGE.csv` rows (`GetStyle` M0033, `CreateStyle` M0038,
  `SetBasedOn` M0048) are narrowed to `word`/`MAPPED-LIMITED`/MLR-49/`ApiStyle`; `GetName`/`GetType` share the
  existing name rows. **Not covered:** table/numbering/page/frame/cell style families, renaming a style
  (`SetName`), style-linked updates, default-style accessors, conditional table styles, and the
  `styletemplates` export/import formats.
- **Accept if:** on a live Writer document whose first body paragraph is `First`, one `callCommand` creates
  `Heading 1` idempotently, creates `CV Heading` (paragraph) and `CV Run` (run), sets bold/color/size and
  center/keep-next through the style's own Pr objects, bases `CV Heading` on `Heading 1`, reads them back, and
  appends `PASSED`; the independent UNO gate requires `CharWeight=150`, `CharHeight=20`, `CharColor=0x0A141E`,
  `ParaAdjust=CENTER(3)`, `ParaKeepTogether=true`, `ParentStyle="Heading 1"`, the styles present in the correct
  family, exactly **one** Undo action, one `undo()` removing both styles and the marker, and no
  `command|error` line (`tests/test_style_catalog.py`, `tests/plugins/style-catalog`). A missing style, a
  style created in the wrong family, a silently detached parent, a lost property, or more than one Undo step is a
  failure.
- **Record:** the observed `CharWeight`, `CharHeight`, `CharColor`, `ParaAdjust`, `ParaKeepTogether`,
  `ParentStyle`, the style families, the Undo-action titles and the restored state
  (`tests/test_style_catalog.py`). **Live-proven subset:** both prebuilt releases 25.8.7.3 and 25.2.3.2;
  `GetName`/`GetType` are unit-gated only.

#### MLR-50 `ApiColor` value object and `ApiTextPr.GetColor`/`SetColor(ApiColor)` colour Writer text (M)
- **Difference:** this host adds the `ApiColor` value object and the colour factories that the real plugins
  use to read and write text colour. It is a **pure value object** — one `[r, g, b]` triple, no document state —
  so every conversion is local and there is no colour registry.
  - `Api.HexColor(str)` strips an optional leading `#` and parses hex; an unparsable string becomes black (`0`),
    exactly as upstream `word/apiBuilder.js:5552`. `Api.RGB(r, g, b)` packs the channels with `& 0xFF` (fractional
    parts truncate, out-of-range wraps) as upstream does. `Api.AutoColor()` builds an auto-flagged colour.
  - `ApiColor.GetRGB()` returns an **object `{r, g, b}`** (upstream `word/apiBuilder.js:25348`), **not** a packed
    integer — real callers read `rgb.r`/`rgb.g`/`rgb.b` (`vn-document-format/scripts/plugin.js:41`).
    `GetHex()` returns a `"#RRGGBB"` uppercase string; `GetClassType()` returns `"color"`;
    `IsAutoColor()`/`IsThemeColor()` are present so guarded call sites work (`IsThemeColor` is always `false`
    here — theme colours are **not** modelled).
  - `ApiTextPr.GetColor()` returns `null` when unset/auto, else an `ApiColor`; a mixed-format selection reads
    `null` (upstream reports the property as `undefined`). `ApiTextPr.SetColor` accepts **both** upstream forms:
    the 9.1+ `SetColor(ApiColor | null)` and the legacy `SetColor(r, g, b[, isAuto])`; `isAuto === true` and
    `null` both clear the colour. Every form collapses to one `[r, g, b]` triple or `null`, written as the
    0xRRGGBB `CharColor` this host already uses, and `null` writes Writer's `COL_TRANSPARENT` (`-1`) so the run
    inherits its style. `ApiParagraph` inherits these through its `ApiTextPr` base.
- **Editor scope:** the colour rows are `HexColor` (M0049), `RGB` (M0004), `AutoColor` (M0471), `GetRGB` (M0490),
  `GetHex` (M0153) and `GetColor` (M0261), narrowed to `word`/`MAPPED-LIMITED`/MLR-50/`ApiColor`. **Not covered:**
  theme colours (`ThemeColor`, `IsThemeColor` always false), `RGBA`/`GetRGBA` (alpha), `CreateRGBColor`, per-cell
  character colour (Calc text-property model is absent), and colour in slides/pdf.
- **Accept if:** on a live Writer document seeded `ABCD` with `CD` selected, one `callCommand` builds
  `Api.HexColor("#0A141E")`, asserts `GetRGB` `{10,20,30}` / `GetHex` `"#0A141E"` and the black fallback,
  applies it through `Api.CreateTextPr().SetColor(ApiColor)` + `range.SetTextPr`, reads it back with
  `GetColor()`, and appends `PASSED`; the independent UNO gate requires the `CD` character range to carry
  `CharColor == 0x0A141E`, `AB` to stay at Writer's no-colour (`-1`), exactly **one** Undo action, one `undo()`
  restoring `ABCD` and clearing the colour, and no `command|error` line (`tests/test_color_value.py`,
  `tests/plugins/color-value`). A colour that does not reach `CharColor`, leaks onto the neighbour, a packed-int
  `GetRGB` shape, or more than one Undo step is a failure.
- **Record:** the observed `CharColor` (hex) on `CD`, the neighbour's `CharColor`, the Undo-action titles and the
  restored state (`tests/test_color_value.py`). **Live-proven subset:** both prebuilt releases 25.8.7.3 and
  25.2.3.2.

#### MLR-51 `ApiParagraph` paragraph-wide character setters on Writer (M)
- **Difference:** upstream `ApiParagraph` defines eleven paragraph-wide character setters — `SetBold`,
  `SetItalic`, `SetFontSize`, `SetFontFamily`, `SetColor`, `SetUnderline`, `SetStrikeout`,
  `SetDoubleStrikeout`, `SetCaps`, `SetSmallCaps`, `SetSpacing` — each implemented as
  `Paragraph.SetApplyToAll(true); Paragraph.Add(new ParaTextPr({Prop: value})); SetApplyToAll(false)`
  (`word/apiBuilder.js:11761-12061`). This host adds all eleven to `ApiParagraph`, reusing
  `ApiTextPr.prototype[method]` as the **single** validator so a paragraph setter can never accept a value a
  run setter refuses (no second validation table). Upstream's apply-to-all reaches **every run and the
  paragraph mark** (`word/Editor/Paragraph.js:4757-4769`, mark-only `TextPr` at `:81-82`; `GetTextPr()` reads
  `this.Paragraph.TextPr.Value` at `apiBuilder.js:12736`), and the host matches that:
  - **Live paragraph:** one native `writer.setParagraphTextPr({kind:"paragraph",index}, props)` per call, which
    writes `Char*` on the paragraph's own `XPropertySet`. Measured on 25.8.7.3: this formats every run of the
    paragraph AND its mark, leaves the neighbouring paragraph untouched, and coalesces into the command's one
    `Plugin command #N` Undo. When the whole paragraph becomes uniform Writer coalesces its runs into one
    portion — that collapse is itself the proof the write reached every run.
  - **Detached paragraph (before `ApiDocument.Push`):** the setters record into a `detachedCharPrs` WeakMap
    and `Push` forwards the merged bag as the optional third argument of `writer.appendParagraph(segments,
    paraProps, charProps)`. No new native op: `src/api_bridge.cxx:1255-1263` accepts 2 **or** 3 args (an older
    2-arg caller still validates), and `charProps` is applied on the paragraph `XPropertySet` **after**
    `insertSegmentsAt`. Post-run ordering is required and must stay: upstream applies `ParaTextPr` after the
    runs, so a paragraph-level key overrides a conflicting per-run key; reversing it would silently lose
    paragraph formatting whenever runs carry their own props.
  - **Bulk form — `ApiParagraph.SetTextPr(textPr)`:** upstream (`word/apiBuilder.js:12750`) returns a
    **boolean** (`false` for a wrong argument, never throws) and applies the whole `ApiTextPr` paragraph-wide.
    The host reuses the **same** native owner — no new op — by merging the Pr's set keys and issuing one
    `writer.setParagraphTextPr` (live) or recording them into `detachedCharPrs` (detached, forwarded by `Push`).
    Two upstream behaviours are preserved because they differ from the individual setters: a wrong arity or a
    non-`ApiTextPr` argument returns `false` (the setters throw `TypeError`), and an empty Pr returns `true`
    without any native call (upstream applies a no-op `ParaTextPr`). A live snapshot Pr from `GetTextPr()` is
    resolved through its getters so an unmodified copy round-trips current formatting; a snapshot `null`
    (mixed/auto colour) is **skipped**, not treated as "clear", because `null` there means *mixed*, whereas
    `SetColor(null)` means *clear*. Corpus callers (`texthighlighter/scripts/code.js:194`,
    `textcleaner/scripts/textcleaner.js:180,245`) all pass a fresh `Api.CreateTextPr()`.
  - **Known limitation (detached only):** `Object.assign` collapses all interleaved paragraph-setter calls into
    one merged bag applied after all runs, whereas upstream applies each `ParaTextPr` at call time. A run added
    *between* two paragraph setters would therefore inherit the earlier mark upstream but receive the merged bag
    here. Corpus scan found **no** such interleaving (zero `Set*`-before-`AddText`/`AddElement` blocks and zero
    `AddText→Set*→AddElement` sequences on a paragraph handle), so the divergence is currently unobservable.
    `SetColor(null)` clears to Writer's `COL_TRANSPARENT` (`-1`) exactly like the run setter; mixed/mark
    colour reads `null`.
- **Editor scope:** Writer only, both prebuilt releases 25.8.7.3 and 25.2.3.2. These eleven are **name-keyed**
  `docs/API_COVERAGE.csv` rows already claimed by MLR-24/MLR-27/MLR-47 at `class=ApiTextPr` (the run-level
  owner); one row cannot name two classes, so this slice **does not narrow them to `ApiParagraph`** — doing so
  would erase the existing run-level claim. The paragraph-owner behaviour is proven by
  `tests/test_para_chars.py` and recorded here, not by a second coverage row. The `SetTextPr` row (`M0101`,
  `SetTextPr`) is likewise left at `class=ApiTextRange`/MLR-25 — its existing range-level claim — because the
  paragraph bulk form is the *same* name and one row cannot name two classes; the `ApiParagraph` owner is
  recorded here and proven by `tests/test_para_chars.py` step 6. **Not covered:** `SetHighlight`/`SetLanguage`/
  `SetStyle` at paragraph level (`SetStyle` is a distinct native concern, out of scope here), and the
  `cell`/`pdf`/`slide` editors.
- **Accept if:** on a live Writer document seeded `ALPHA` (default) and `BRAVO` (mixed: `BR` bold 20pt, `AVO`
  plain 12pt), one `callCommand` calls `SetBold(true).SetFontSize(20).SetColor(Api.RGB(10,20,30))` on the live
  `BRAVO`, reads them back through `GetTextPr()`, confirms `ALPHA` is untouched, pushes a detached paragraph
  with `SetBold(true).SetFontSize(20)` set before `Push`, proves `SetBold("yes")` throws `TypeError`, and appends
  `PASSED`; then `ALPHA.SetTextPr(Api.CreateTextPr().SetBold(true).SetItalic(true))` returns `true` (bulk
  form), `SetTextPr({})`/`SetTextPr()` return `false`. The independent UNO gate requires every portion of
  `BRAVO` to carry `CharWeight=150`, `CharHeight=20`, `CharColor=0x0A141E` (coalesced to one portion), `ALPHA`
  to become bold + `CharPosture=ITALIC` at its default `CharHeight=12`, `CharColor=-1` (the `SetTextPr` proof),
  the pushed paragraph to be bold 20pt, exactly **one** Undo action titled `Plugin command #N`, one `undo()`
  restoring the mixed `BRAVO` baseline (`150/20` and `100/12` runs), `ALPHA` back to `100`/upright, and
  `ALPHA`/`BRAVO` text, and no `command|error` line (`tests/test_para_chars.py`, `tests/plugins/para-chars`). A
  lost property, formatting that leaks onto a neighbour, a detached property that does not survive `Push`, or
  more than one Undo step is a failure.
- **Record:** the observed `CharWeight`/`CharHeight`/`CharColor` of every `BRAVO`, `ALPHA` and pushed portion,
  the Undo-action titles and the restored values (`tests/test_para_chars.py`). **Live-proven subset:** both
  prebuilt releases; the detached/Push carry is exercised in the same gate. Note Writer paragraph-break
  inheritance gives the appended mark the preceding mark's colour, so the pushed paragraph also starts at
  `CharColor=0x0A141E`; that is Writer's own model (pre-existing from the slice-33 `Push`), not this slice.

#### MLR-52 `ApiParagraph`/`ApiParaPr` `SetStyle` on Writer (M)
- **Difference:** upstream defines the paragraph-style base method on `ApiParaPr` — `ApiParaPr.SetStyle(style)`
  — and inherits it as `ApiParagraph.SetStyle(style)` (`word/apiBuilder.js:18360-18400`), the form the corpus
  calls. It accepts an `ApiStyle` of the **paragraph** family (a `run` style throws "is not a paragraph style"),
  a `string` style name, or `null`/`undefined` to remove the style; a **nonexistent** name throws, but a
  **wrong type** (number, plain object, a non-`ApiStyle`) silently returns `this` (`return this;` in the
  `else` branch, no throw). cvbuilder calls it on **detached** paragraphs (`oParagraph.SetStyle(oHeading1Style)`,
  463 sites). This host writes Writer's existing `ParaStyleName` `XPropertySet` property (value `OUString`;
  the empty string is Writer's "Default Paragraph Style") through the **single** paragraph-property owner
  `applyParagraphProperties` (`src/api_bridge.cxx:837-925`): a **live** call issues one
  `writer.setParaProps({target,props:{style}})`, a **detached** call records `style` in the SAME `paraProps`
  bag `ApiDocument.Push` forwards to `writer.appendParagraph` (no second WeakMap, no new registry, no new op).
  `appendParagraph` already applies `paraProps` while the paragraph is **empty** (before the runs), so the
  style lands before run content — matching upstream's style-before-content order, and per-run formatting
  still wins for per-run keys. `getParaPropsJson` reads `ParaStyleName` back as `"style"` (omitted when empty),
  so `GetParaPr()` of a styled paragraph round-trips the name; `ApiParaPr.GetStyle` (a resolved effective
  `ApiStyle`) is **not** implemented this slice — out of scope.
- **Deliberate divergence (recorded):** a **wrong type** — or an `ApiStyle` that is not the paragraph family —
  **throws `TypeError`** here (with ZERO native calls), whereas upstream silently returns `this`. This follows
  this host's house setter convention (every other setter throws `TypeError` on a bad argument) rather than
  upstream's silent no-op. A **nonexistent style name** still throws (the string reaches Writer's
  `ParaStyleName` and the write fails), matching upstream's `throwException`. `null`/absent clears the style
  (`""`), matching upstream's "remove".
- **Editor scope:** Writer only, both prebuilt releases 25.8.7.3 and 25.2.3.2. The `SetStyle` coverage row
  `M0028` is narrowed to `word`/`MAPPED-LIMITED`/MLR-52/`ApiParagraph`. **Not covered:** the `cell`/`pdf`/`slide`
  editors (no `ParaStyleName` there), `ApiParaPr.GetStyle`/`ApiParagraph.GetParaPr().GetStyle` (needs a
  resolved effective style), and `SetStyleName` (a distinct member, `M1195`).
- **Accept if:** on a live Writer document seeded `ALPHA` and `BRAVO` (both default-styled), one `callCommand`
  applies `GetElement(0).SetStyle("Heading 1")` to the live `ALPHA`, creates a custom paragraph style via
  `CreateStyle`, sets it on two detached paragraphs (`SetStyle(ApiStyle)` and `GetParaPr().SetStyle(ApiStyle)`),
  `AddText`, pushes both, proves `SetStyle(runStyle)` throws `TypeError`, and appends `PASSED` to `BRAVO`; the
  independent UNO gate requires `ALPHA`'s `ParaStyleName == "Heading 1"`, `BRAVO` to stay `"Default Paragraph
  Style"`, both pushed paragraphs (`STYLED`, `VIA_PR`) to carry the custom style, exactly **one** Undo action
  titled `Plugin command #N`, one `undo()` restoring `[ALPHA, BRAVO]` and clearing both `ParaStyleName` values
  back to `"Default Paragraph Style"`, and no `command|error` line (`tests/test_para_style.py`,
  `tests/plugins/para-style`). A style that does not reach `ParaStyleName`, a style that leaks onto a neighbour,
  a detached style that does not survive `Push`, a wrong-type that does not throw, or more than one Undo step
  is a failure.
- **Record:** the observed `ParaStyleName` of `ALPHA`, `BRAVO` and both pushed paragraphs, the Undo-action
  titles and the restored values (`tests/test_para_style.py`). **Live-proven subset:** both prebuilt releases.

#### MLR-53 `ApiParagraph.AddTabStop` / `ApiParagraph.AddLineBreak` on Writer (M)
- **Difference:** upstream appends a control run to the paragraph and returns a new `ApiRun`
  (`ApiParagraph.AddTabStop`, `word/apiBuilder.js:11512-11518`; `AddLineBreak`, `:11187-11193`). This host
  inserts the control character through the same segment model as text, and the paragraph methods return
  `this` instead of an `ApiRun`. A tab is Writer's literal **TAB** character (`"\t"`; the prebuilt
  `ControlCharacter` header has no `TAB` constant) and a soft line break is
  `ControlCharacter::LINE_BREAK` (**not** a new paragraph, which would be `PARAGRAPH_BREAK`). Both are real
  text positions of length 1. `ApiRun.AddTabStop`/`AddLineBreak` append **one trailing** control character
  after the run's text (the measured mendeley `CreateRun().AddText(n).AddTabStop()` then `AddElement`
  shape) and return `true`; a control character in the middle of a run's text is not represented.
- **Editor scope:** Writer only, both prebuilt releases 25.8.7.3 and 25.2.3.2. The coverage rows `M0027`
  (`AddLineBreak`) and `M0178` (`AddTabStop`) are each narrowed to `word`/`MAPPED-LIMITED`/MLR-53/
  `ApiParagraph`. **Not covered:** the `cell`/`pdf`/`slide` editors; `ApiRun.AddTabStop`/`AddLineBreak`
  cannot place a control character anywhere but after the run's text. (The `SetTabs` tab-stop array this rule
  originally cited as a blocker is now implemented — slice 41 / MLR-54 — so update that cross-reference there,
  not here.)
- **Accept if:** one `callCommand` on a Writer document seeded `ALPHA`/`BRAVO` builds a detached paragraph
  with `AddText("entry")`, `CreateRun().AddText("1").AddTabStop()` + `AddElement`, `AddLineBreak()`,
  `AddText("tail")`, pushes it, and appends `PASSED` to `BRAVO`; the independent UNO gate finds the pushed
  paragraph's string exactly `"entry1\t\ntail"` (real TAB and `\n`), `ALPHA` unchanged, exactly **one**
  Undo action titled `Plugin command #N`, and one `undo()` restoring `["ALPHA","BRAVO"]`
  (`tests/test_para_tab_break.py`, `tests/plugins/para-tab-break`). A missing/replaced control character,
  a second paragraph, a changed `ALPHA`, or more than one Undo step is a failure.
- **Record:** the observed `getString()` representation and code points of the pushed paragraph, the
  Undo-action titles and the restored values (`tests/test_para_tab_break.py`). **Live-proven subset:** both
  prebuilt releases.

#### MLR-54 `ApiParaPr.SetTabs` / `ApiParagraph.SetTabs` (and `GetTabs`) on Writer (M)
- **Difference:** upstream `ApiParaPr.SetTabs(aPos, aVal)` (`word/apiBuilder.js:19203-19217`) returns
  **false** (no throw) unless **both** arguments are arrays of **equal length**; on success it returns
  **true**. This host matches that shape contract exactly: an unequal-length or non-array argument answers
  `false` with **zero** native calls. The positions are **twips** in the API; they are written to Writer's
  paragraph property **`ParaTabStops`** (`sequence<com.sun.star.style.TabStop>`,
  `TabStop{sal_Int32 Position, TabAlign Alignment, sal_Unicode DecimalChar, sal_Unicode FillChar}`), whose
  `Position` is **1/100 mm** — MEASURED on both prebuilt releases: `4320 twips -> 7620`, `7200 -> 12700`,
  i.e. exactly `round(twips * 2540/1440)`, on the way in, and the inverse on read-back. Only three
  alignment names are written — `left|center|right|decimal` (a per-element bad name throws `TypeError`
  before any native call, unlike the shape mismatch above which returns `false`); `num`/`clear`/`bar` are
  **refused**, not silently dropped. `DecimalChar`/`FillChar` (tab leader) are **not modelled** and are
  written as `0` (none), which is all `SetTabs` carries upstream. `GetTabs` **is** implemented: it reads
  the bag (detached) or the live paragraph's `ParaTabStops` back as `[{Pos:<twips>, Val:"..."}]`, undoing
  the measured conversion; an unset bag answers `[]`. `ApiParagraph.SetTabs` returns the paragraph
  (like the MLR-42 setters/SetStyle), while the bare `ApiParaPr.SetTabs` returns upstream's boolean `true`.
  One `callCommand` is one Undo.
- **Editor scope:** Writer only, both prebuilt releases 25.8.7.3 and 25.2.3.2. The coverage rows `M0370`
  (`SetTabs`) and `M1621` (`GetTabs`) are narrowed to `word`/`MAPPED-LIMITED`/MLR-54/`ApiParaPr`. **Not
  covered:** the `cell`/`common`/`pdf`/`slide` editors; the `num`/`clear`/`bar` alignments; tab leader
  (`DecimalChar`/`FillChar`). (The earlier `InsertContent` paragraph-property gap that made this gate use
  `Push` was closed in slice 42 / MLR-55; `tests/test_para_tabs.py` keeps `Push` as the slice-41 proof and
  `tests/test_insert_content_props.py` proves the `InsertContent` route.)
- **Accept if:** one `callCommand` on a Writer document seeded `ALPHA`/`BRAVO` builds a detached paragraph
  `p.SetTabs([4320,7200],["center","right"]); p.AddTabStop(); p.AddText("Bibliography"); p.AddLineBreak();
  p.AddText("entry")`, pushes it, and appends `PASSED` to `BRAVO`; the independent UNO gate finds the pushed
  paragraph's string exactly `"\tBibliography\nentry"` (real TAB and `\n`), its `ParaTabStops` a 2-element
  sequence with `Alignment` `CENTER`/`RIGHT` at `Position` `7620`/`12700` (the measured twips→1/100 mm
  values), `ALPHA` unchanged, exactly **one** Undo action titled `Plugin command #N`, and one `undo()`
  restoring `["ALPHA","BRAVO"]` (`tests/test_para_tabs.py`, `tests/plugins/para-tabs`). A missing/wrong stop,
  a wrong alignment, a changed `ALPHA`, or more than one Undo step is a failure.
- **Record:** the observed `ParaTabStops` `Position`/`Alignment` values with the measured unit, the pushed
  `getString()` and code points, the Undo-action titles and the restored values (`tests/test_para_tabs.py`).
  **Live-proven subset:** both prebuilt releases.

#### MLR-55 `ApiDocument.InsertContent` carries a detached paragraph's properties on Writer (M)
- **Difference:** upstream `ApiDocument.InsertContent(content, isInline, pr)` (`word/apiBuilder.js:8088-8200`)
  inserts a detached `ApiParagraph` as a **new block** and copies its direct paragraph/character properties
  onto it; with `isInline` truthy it splices the runs inline instead. This host already spliced the runs at
  the caret but **dropped** the detached paragraph's properties, so easybib's bibliography
  (`easybib/scripts/easybib.js:205-242`, `doc.InsertContent([oParagraph])` with no `isInline`) lost its
  `SetTabs` stops. Now `writer.insertRuns` takes `(segments, paraProps|null, charProps|null)`; native
  inserts the runs, then applies `paraProps` through the existing `applyParagraphProperties` owner and
  `charProps` through `applyTextPropertySet` on the paragraph that now holds the text. **Deviation:** the
  insertion still lands in the **current** paragraph at the caret (selection replaced, as before) rather
  than creating a new block, so a caret inside a paragraph keeps that paragraph's text and adds the inserted
  runs after it. `pr` (`KeepTextOnly`/`OverwriteTableCells`) is refused, not dropped. One `callCommand` is
  one Undo.
- **Editor scope:** Writer only, both prebuilt releases 25.8.7.3 and 25.2.3.2. Row `M0361`
  (`InsertContent`) is narrowed to `word`/`MAPPED-LIMITED`/MLR-55/`ApiDocument`. **Not covered:** the
  `cell`/`common`/`pdf`/`slide` editors; a true block insert that splits the caret paragraph; tables and
  block content controls (still refused by `Push`/`InsertContent`).
- **Accept if:** one `callCommand` on a Writer document seeded `ALPHA`/`BRAVO` with a collapsed caret inside
  `ALPHA` builds `p.SetTabs([4320,7200],["center","right"]); p.AddTabStop(); p.AddText("Bibliography");
  p.AddLineBreak(); p.AddText("entry")`, calls `doc.InsertContent([p])`, and appends `PASSED` to `BRAVO`;
  the independent UNO gate finds the caret paragraph's string `"ALPHA\tBibliography\nentry"` (real TAB and
  `\n`), its `ParaTabStops` a 2-element sequence with `Alignment` `CENTER`/`RIGHT` at `Position`
  `7620`/`12700` (the measured twips→1/100 mm values), the document still two paragraphs, exactly **one**
  Undo action titled `Plugin command #N`, and one `undo()` restoring `["ALPHA","BRAVO"]`
  (`tests/test_insert_content_props.py`, `tests/plugins/insert-content-props`). The promoted guard
  (`73e56d7c…`) fails the same gate with `TypeError: not a function`, proving it measures the new code.
  This gate calls `Api.*` **directly**; it proves the `Api` route only. The easybib plugin reaches the same
  methods through `Asc.plugin.executeCommand("command", script)`, which is a separate channel covered by
  **MLR-56** (`tests/test_exec_command.py`).
- **Record:** the observed paragraph `getString()` and code points, the `ParaTabStops` `Position`/`Alignment`
  values, the Undo-action titles and the restored values (`tests/test_insert_content_props.py`).
  **Live-proven subset:** both prebuilt releases.

#### MLR-56 `Asc.plugin.executeCommand("command", script)` runs a raw Document Builder script (M)
- **Difference:** upstream `plugin_base_api.js:402-421` defines `executeCommand("command", ...)` as: run the
  supplied Document Builder **script** in the plugin's `Api` scope and **leave the plugin window open** (unlike
  `"close"`). easybib (`scripts/easybib.js:243`) and pixabay (`scripts/pixabay.js:268`) build the script as a
  **string** and pass it here, rather than calling `Api.*` themselves. This host previously handled only
  `"close"`, so the script was silently dropped and no edit reached the document. Now the page runtime
  (`extension/content/runtime.js`, `Asc.plugin.executeCommand("command", ...)`) sends a `{type:"command",
  script, scope}` message; `ProtocolAdapter` (`src/protocol_adapter.cxx`) requires the **`document.edit`**
  permission for it (the same gate as `callCommand`) and routes it to
  `CommandEngine::run(..., statement=true)`, which wraps the raw statement list in an implicit function body
  (`JSON.stringify((function(){\n<script>\n})())`) so `var …;` scripts parse; the callback receives the returned
  value, or `onCallCommandCallback` is used when no callback is passed. The whole script is **one Undo** command
  (same `beginUndoContext`/rollback as `callCommand`). Any other command name is a no-op, not a hang.
- **Editor scope:** `command` is a **page-runtime lifecycle channel, not an `Api*` method**, so it has **no
  `docs/API_COVERAGE.csv` row and no `SCOPED_MLRS` entry** (that table keys editor-area claims by member name;
  this channel has no member name and is proven by the live gate, like the `callCommand`/`executeMethod` paths).
  The script it runs is still bounded by the ordinary per-member rules: only members this host already maps work
  inside it (here Writer `SetTabs`/`AddTabStop`/`AddText`/`AddLineBreak`/`InsertContent`, MLR-53/54/55). **Not
  covered:** the drawing/slide cluster, so easybib/pixabay remain blocked at `Api.CreateImage`/`AddDrawing`; the
  `cell`/`pdf`/`slide` editors. *Correction (2026-12-05):* an earlier revision said `"close"` never emits a
  `command` message. Since slice 44 a non-empty `"close"` script is forwarded on the `command` channel and the
  panel closes only after it settles; an empty/absent script keeps the immediate close with no `command` message
  (`tests/test_runtime.js`).
- **Accept if:** one `executeCommand("command", rawScript)` on a Writer document seeded `ALPHA`/`BRAVO` runs a raw
  statement-list string shaped like easybib's (`SetTabs([4320,7200],["center","right"]); AddTabStop(); AddText(
  "Bibliography"); AddLineBreak(); AddText("entry"); doc.InsertContent([p]); doc.GetElement(1).AddText("PASSED")`)
  and the independent UNO gate finds the caret paragraph `"ALPHA\tBibliography\nentry"` (real TAB and one soft
  break), `ParaTabStops` at `Position` `[7620,12700]` `Alignment` `["CENTER","RIGHT"]` (the measured
  twips→1/100 mm values), `BRAVO` → `BRAVOPASSED`, exactly **one** Undo titled `Plugin command #N`, and one
  `undo()` restoring `["ALPHA","BRAVO"]` (`tests/test_exec_command.py`, `tests/plugins/exec-command`). The seed is
  read first through `callCommand`, so the observable edit is produced **only** by the `command` channel. The
  promoted guard (`73e56d7c…`), which drops the `command` message, fails the same gate with
  `executeCommand script did not land: ['ALPHA','BRAVO']`, proving it measures the new channel.
- **Record:** the observed paragraph `getString()`, `ParaTabStops` `Position`/`Alignment`, the Undo-action titles
  and the restored values (`tests/test_exec_command.py`); the `command` message shape and that `"close"` never
  emits it (`tests/test_runtime.js`). **Live-proven subset:** 25.8.7.3 (25.2.3.2 not re-fetched this session).

#### MLR-57 `executeMethod("GetCurrentWord")` / `ReplaceCurrentWord` act on the caret word in Writer (M)
- **Difference:** upstream Word-based plugins (`context_menu_example`, `example_search_replace`) read the
  word under the caret with `GetCurrentWord` and rewrite it in place with `ReplaceCurrentWord(text)`. The
  host implements both against a **caret-anchored `XWordCursor`** cloned from the view cursor
  (`src/document_bridge.cxx`, `wordCursorAtCaret`): the user's selection is not hijacked, `GetCurrentWord`
  returns the word spanning that cursor (`gotoStartOfWord`/`gotoEndOfWord`), and `ReplaceCurrentWord`
  rewrites exactly that span (`setString`). Both are Writer-only; on Calc the word cursor is unavailable and
  the call errors (that refusal is the existing contract, already pinned by `tests/test_stage12.py`).
- **Editor scope:** Writer only, prebuilt 25.8.7.3. Rows `M0645` (`GetCurrentWord`) and `M1102`
  (`ReplaceCurrentWord`) are narrowed from `slide;word`/`TODO` to `word`/`MAPPED-LIMITED`/MLR-57/`n/a`
  (these are `executeMethod` paths, not `Api*` shim classes). **Not covered:** the `slide` editor; word
  boundaries inside a word with a selection (the cursor is collapsed to the caret before navigation), and
  non-Word document models.
- **Accept if:** on a Writer document seeded `alpha beta` / `ALPHA` / `BRAVO` with the caret collapsed
  inside `beta`, the fixture reads the caret word, upper-cases it, and writes it back with
  `ReplaceCurrentWord`; the UNO gate finds the body exactly `["alpha BETA","ALPHA","BRAVO"]` — so a wrong
  read (empty, or the whole line) or a wrong replaced span changes the text and fails — with `ALPHA`/`BRAVO`
  untouched, exactly **one** Undo action, and one `undo()` restoring `["alpha beta","ALPHA","BRAVO"]`
  (`tests/test_word_ops.py`, `tests/plugins/word-ops`). This is a document-effect gate; the earlier
  `probe-real` fixture only logged replies, and `test_stage12` pinned only the denied path.
- **Record:** the observed body before/after, the Undo-action titles and the restored values
  (`tests/test_word_ops.py`). **Live-proven subset:** 25.8.7.3.

#### MLR-58 `ApiWorksheet.GetRangeByNumber` is zero-based while `GetRow`/`GetCol` are one-based (M)
- **Difference:** upstream ONLYOFFICE is internally inconsistent about range origins.
  `ApiWorksheet.GetRangeByNumber(nRow, nCol)` indexes from **zero**: it calls `getCell3`
  (`cell/apiBuilder.js:9749`) -> `getRange3` -> `new Range(...)` (`cell/model/Workbook.js:19247`), which
  stores the two numbers **verbatim** into the range `bbox` (`cell/utils/utils.js:420-437`). But
  `ApiRange.GetRow`/`GetCol` (`apiBuilder.js:10991,11006`) report `bbox.r1 + 1` / `bbox.c1 + 1`, i.e.
  **one-based**. The host keeps both behaviours exactly: `GetRangeByNumber` composes the A1 address with
  the existing `columnLetters(nCol)` and `nRow + 1` and returns the normal `ApiRange`
  (`extension/js/api_shim.js`); `GetRow`/`GetCol` stay one-based (MLR-40). It does **not** add one to the
  inputs, because a "helpful" +1 would shift every plugin write by a row and a column: with the active
  cell A1 (`GetRow()==1`, `GetCol()==1`), `num2word`/`fixer` write `GetRangeByNumber(row, col)`, which this
  host maps to **B2** (not B1), and `GetRangeByNumber(row + 1, col)` to **B3**.
- **Editor scope:** Calc (`cell`) only, prebuilt 25.8.7.3. Row `M0264` (`GetRangeByNumber`) is narrowed
  from `cell`/`TODO` to `cell`/`MAPPED-LIMITED`/MLR-58/`ApiWorksheet`. **Not covered:** the `pdf`/`slide`
  editors; a negative or fractional index (refused with a `TypeError` before any native call, asserted at
  the shim layer). The `"@"` text format `fixer` applies was unsupported when this slice landed and is now
  accepted by MLR-60 (`tests/test_calc_number_format_text.py`), so the `calc-range-by-number` fixture asserts
  only that an unsupported code such as `"0.00"` is still refused. `symboltable` needed `SetFontName`, which
  MLR-59 lands; neither plugin's full panel flow is claimed.
- **Accept if:** with the active cell A1, a `close`-channel script in the `num2word`/`fixer` shape writes
  `GetRangeByNumber(row, col)` = **B2**, `GetRangeByNumber(row + 1, col)` = **B3**, and
  `GetRangeByNumber(row, col + 1)` = **C2**; the UNO gate finds exactly `B2="RBCELL"`, `B3="RBNEXT"`,
  `C2="RBCOL"`, `C3` untouched (so a one-row/one-column base error changes a cell and fails), exactly
  **one** `Plugin command #N` Undo action, and one `undo()` restoring the seed
  (`tests/test_calc_range_by_number.py`, `tests/plugins/calc-range-by-number`). The same slice proves
  `Asc.plugin.executeCommand("close", script)` sends the script on the `command` channel and closes only
  after it settles (`tests/test_runtime.js`), the host-owned silent drop those three plugins hit.
- **Record:** the four addressed cells before/after, the Undo-action title and the restored values
  (`tests/test_calc_range_by_number.py`). **Live-proven subset:** 25.8.7.3.

#### MLR-59 `ApiRange.SetFontName` sets the cell font family, Calc only (M)
- **Difference:** upstream `ApiRange.SetFontName(sName)` (`cell/apiBuilder.js:11923`) sets the range's font
  family and returns `true`; a protected sheet throws `Cannot modify protected sheet`. The host maps it to the
  cell's `CharFontName` property through the same single-cell guards as `SetNumberFormat` (MLR-32/MLR-60):
  `calc.setFontName` (`src/api_bridge.cxx`) requires an unlocked command Undo context, an unprotected sheet, a
  non-merged/non-array single cell, and a non-empty font name; the shim (`extension/js/api_shim.js`) refuses a
  non-string or empty name with a `TypeError` **before** any native call. No new object model.
- **Editor scope:** Calc (`cell`) only, prebuilt 25.8.7.3. Row `M1921` (`SetFontName`) is narrowed from
  `cell`/`TODO` to `cell`/`MAPPED-LIMITED`/MLR-59/`ApiRange`. **Not covered:** the `pdf`/`slide` editors; a
  multi-cell range (refused like every other single-cell Calc property write, MLR-32); a font that is not
  installed on the machine (LO falls back to a substitute, and the readback reports the substituted name, not
  the requested one); the `FontName` setter alias on the `ApiRange` **prototype** is a plain JS property, but
  only the method form is proven here.
- **Accept if:** with the active cell A1, symboltable's exact cell script
  (`scripts/symboltable.js:512-520`) — `GetRangeByNumber(row, col).SetFontName(font)` then
  `GetRangeByNumber(row, col).SetValue(text)` — sent through `executeCommand("close", script)` sets
  **B2** to `"FONTCELL"` with `CharFontName` `"Liberation Mono"`, leaves `C2` at its seed text and
  `"Liberation Serif"` font, produces exactly **one** `Plugin command #N` Undo action, and one `undo()`
  restores both the seed text **and** the seed font (`tests/test_calc_set_font_name.py`,
  `tests/plugins/calc-set-font-name`). The same fixture asserts an empty name and a non-string are refused
  with no document effect. A reply alone is never accepted as proof.
- **Record:** the observed text and `CharFontName` before/after and after Undo, plus the Undo title
  (`tests/test_calc_set_font_name.py`). **Live-proven subset:** 25.8.7.3.
- *Correction (2026-12-05):* the `createScript` shape used by this gate is the plugin's own builder, but at the
  pinned revision both `executeCommand('command', sScript)` call sites in `symboltable.js` are **commented out**;
  the live double-click/Insert path uses `executeMethod("PasteHtml", …)` and close sends `''`. So this rule
  proves the `SetFontName` member and its guards, **not** that Symbol Table's Insert button works (it is blocked
  at Calc `PasteHtml`, `src/document_bridge.cxx:473`).

#### MLR-60 `ApiRange.SetNumberFormat("@")` applies Calc's plain-text format, Calc only (M)
- **Difference:** `ApiRange.SetNumberFormat(sFormat)` (`cell/apiBuilder.js:12262`) sets a cell's
  number-format code through UNO. The host had narrowed the native `calc.setNumberFormat` op to the seven
  pinned Date Picker codes (MLR-32), so `"@"` — the plain-text format `fixer` applies before writing a
  currency rate (`scripts/fixer.js:84-91`) — threw `unsupported date number format` and aborted the whole
  `close` script. The op now accepts exactly one more code, `"@"`, and still refuses every other format.
  The helper is `calcNumberFormatCode` (`src/api_bridge.cxx`), which upper-cases date tokens and returns
  `"@"` verbatim because Calc stores text exactly as `"@"`. The error text is now the neutral
  `unsupported number format code`. No new object model or op family.
- **Editor scope:** Calc (`cell`) only, prebuilt 25.8.7.3. Row `M0224` (`SetNumberFormat`) moves from
  MLR-32 to `cell`/`MAPPED-LIMITED`/MLR-60 with the new live test. **Not covered:** the `pdf`/`slide`
  editors; any other code, numeric, currency, percent, custom and locale-dependent formats (still refused);
  a multi-cell range (points 1-4 of MLR-32 apply unchanged); `fixer`'s network fetch and full panel flow.
- **Accept if:** with the active cell A1 and C2/C3 seeded in General, fixer's exact close script writes
  `EUR`/`USD` in B2/B3 and `1.2345`/`0.9876` in C2/C3 after `SetNumberFormat("@")`, the UNO gate reads
  `FormatString == "@"` for C2 and C3 (a real text-format change, not a reply), B2/B3 stay General, D2 keeps
  its seed text and format, the whole script is exactly **one** `Plugin command #N` Undo action, and one
  `undo()` restores every seeded value and format (`tests/test_calc_number_format_text.py`,
  `tests/plugins/calc-number-format-text`). The fixture asserts an unsupported code is still refused and a
  non-string is a `TypeError` before the native call, with no document effect. **Live-proven subset:** 25.8.7.3.

#### MLR-61 `ApiRange.AddComment(text[, author])` adds a Calc note on the range's top-left cell; an explicit author is refused (M)
- **Difference:** upstream `ApiRange.prototype.AddComment(sText, sAuthor)` (`cell/apiBuilder.js:12433`) takes the
  text first and an optional author second, anchors the note on the range's **top-left** cell
  (`bbox.c1`/`bbox.r1`), defaults the author to the current user, and returns `ApiComment|null` (null when the
  text is not a non-empty trimmed string). `ApiWorksheet.ActiveCell` is itself an `ApiRange`
  (`cell/apiBuilder.js:9447` returns `new ApiRange(cell)`), so `ActiveCell.AddComment(text)` is the same method.
  The host maps the text to a Calc cell note via `calc.addComment` (existing owner: `requireCommandUndo`,
  `requireUnprotected`, single-cell + duplicate guards, one Undo context). It now (a) returns a real `ApiRange`
  from `ActiveCell`, (b) supports the range form by re-anchoring to the range's top-left cell, and (c) returns
  `null` (upstream's empty-text contract). LibreOffice exposes a note's author **read-only**
  (`XSheetAnnotation.getAuthor`) and no writable `Author` property or `XSheetAnnotations` author argument
  exists, so an **explicit** non-empty author is refused with a `TypeError` before any edit instead of being
  silently dropped; an omitted/empty author uses Calc's default note author. Returning a real `ApiComment`
  object is **not** implemented yet (documented null).
- **Editor scope:** Calc (`cell`) only, prebuilt 25.8.7.3. Row `M0066` (`AddComment`) moves from
  `cell;slide;word`/`TODO` to `cell`/`MAPPED-LIMITED`/MLR-61 with the new live test. **Not covered:** the
  `word`/`slide` editors (`M0066` keeps their `TODO`); setting an explicit note author; a marketplace plugin
  that reads the returned `ApiComment` object; a note on a merged cell (the existing single-cell/standalone
  guard applies).
- **Accept if:** with an authored neighbour note already at E4 and a formula at D4, a fixture that calls
  `ActiveCell.AddComment(text)` on selected D4 and `GetRange("B2:C3").AddComment(text)` adds exactly the D4
  and B2 notes (B2 proving top-left anchoring; C3 stays empty), leaves the E4 neighbour and the D4 formula
  unchanged, produces exactly **one** `Plugin command #N` Undo action, and one `undo()` restores the note map
  (`tests/test_calc_add_comment.py`, `tests/plugins/calc-add-comment`). The fixture also asserts `ActiveCell`
  is a real range (`GetClassType()=="range"`, `GetValue/GetRow/GetCol`), a duplicate note on a busy cell is
  refused, empty text returns `null` with no write, and an explicit author is refused with no write. **Live-proven
  subset:** 25.8.7.3.

#### MLR-62 A denied raw `command` gets a `PermissionDenied` reply so a deferred `close` still fires (M)
- **Difference:** `Asc.plugin.executeCommand("command", script)` and `executeCommand("close", script)` are the
  page-runtime lifecycle channel (MLR-56). Both send a `{type:"command", …}` message that requires `document.edit`.
  The permission gate in `src/protocol_adapter.cxx` (`onPageMessage`) previously sent a denial reply only for
  `executeMethod`/`callCommand`; a denied raw `command` was logged and silently dropped with **no** reply. The
  page keeps that request in its `pending` table, so the promise never settles — and the runtime's deferred
  `{type:"close"}` (sent from `p.then(...)` **and** the reject handler) never runs, leaving the plugin window
  visible with its request leaked. The gate now also replies `command_result` with `PermissionDenied` for
  `type == "command"`, so the rejected promise settles and the panel hides. This reuses `sendResult`; it adds no
  op, object model, or new reply channel.
- **Editor scope:** all editors (a page-runtime channel, **not** an `Api*` member), so **no
  `docs/API_COVERAGE.csv` row and no `SCOPED_MLRS` entry**. **Not covered:** granting the permission (a denied
  command correctly does not edit); drawing/slide content inside such a script; latency/throughput (not measured).
- **Accept if:** with an empty `hostPermissions` grant and a Calc document, a fixture calls
  `executeCommand("close", script)` where `script` would write A1. A hooks-off host logs
  `protocol|denied|<plugin>|command|needs document.edit` **and then** `protocol|close|<plugin>|` in the same
  second, A1 is empty, and the document has no Undo action (`tests/test_calc_denied_close.py`,
  `tests/plugins/calc-denied-close`). The promoted guard `73e56d7c…`, which predates the reply, never logs the
  `protocol|denied|…|command` line and fails the same gate. **Live-proven subset:** 25.8.7.3.

#### MLR-63 the handshake `init` payload follows the variation's `initDataType`; `"text"` carries the selected text (M)
- **Difference:** ONLYOFFICE builds the `init` message from the variation's `initDataType`
  (`common/plugins.js:1298-1311`): `"text"` sends the current selection, `"html"` sends the selected HTML,
  `"none"`/`""`/absent sends `""`. This host hardcoded `init.data = ""` (`src/protocol_adapter.cxx`), so every
  `initDataType:"text"` plugin started with empty data. The pinned `num2word` (`config.json:18` `initDataType:"text"`,
  `EditorsSupport:["cell"]`) reads `init(text)` and writes `sum_propis(text)`; with `""` it takes its `num==0`
  branch (`num2word.js:45`) and writes `"zero"` instead of the words for the selected number. The fix carries
  `initDataType` on `PluginConfig` (first variation, same one `variationUrls` uses) and, only when it is `"text"`
  **and** the plugin holds `document.read`, sends the selection through the existing `GetSelectedText` reader
  (MLR-19) as `init.data`; every other value keeps `""`, and any failure falls back to `""` so the handshake is
  never lost. It adds no read surface, listener, timer, or polling.
- **Editor scope:** all editors (a page-runtime handshake field, **not** an `Api*` member), so **no
  `docs/API_COVERAGE.csv` row and no `SCOPED_MLRS` entry**. **Not covered:** `initDataType:"html"` (needs a
  selected-HTML reader; `symboltable` also needs Calc `PasteHtml`, still refused — it keeps `""`);
  `initOnSelectionChanged` re-fire; a plugin that omits `document.read` (correctly receives `""`).
- **Accept if:** with A1=`12`, B1=`neighbor`, B3=`seed` and A1 selected, a hooks-off `initDataType:"text"` fixture
  whose `init(text)` writes one row below the active cell makes B3=`twelve` (not `zero`), leaves A1/B1 unchanged,
  and one Undo restores B3 (`tests/test_init_data_text.py`, `tests/plugins/init-data-text`). The single-variable
  differential control runs the **same candidate build** with `tests/plugins/init-data-none/` (identical fixture, only
  `initDataType:"none"`): it delivers `""`, so B3 becomes `zero` and `tests/test_init_data_none.py` passes — proving the
  text gate's `twelve` came from the selection payload, not an unconditional write. (The promoted guard `73e56d7c…`
  also fails the text gate, but with `B3='seed'` and **no Undo**: its older runtime never routes a raw `command`, so it
  writes nothing at all rather than `zero`; it is a failure, not this slice's differential.) **Live-proven subset:** 25.8.7.3.

#### MLR-64 `ApiTextRange.SetColor(r,g,b[,isAuto])` colours the live Writer selection in place (M)
- **Difference:** `example_search_and_change_text_background_color` (Format>Color) calls
  `Api.GetDocument().GetRangeBySelect().SetColor(r,g,b,isAuto)`, and its Reset button calls
  `SetColor(null,null,null,true)` (`scripts/code.js:44-47,74-76`). The host's `ApiTextRange` exposed only
  `GetClassType`/`GetText`/`SetTextPr`/`GetTextPr`, so `SetColor` threw and nothing was coloured. The method now
  validates through the single owner `ApiTextPr.prototype.SetColor` (0..255 integers, `isAuto` clears, `ApiColor`
  accepted) and writes `{color:[r,g,b]|null}` through `writer.setTextPr` — the same native owner `SetTextPr`
  already uses (`applyTextPropertySet` maps the triple to `CharColor`). It is a pure-JS shim method: no new native
  op, no object model.
- **Editor scope:** Writer only (`word`); `ApiTextRange` is the Writer live-selection handle, and `ApiRange`
  (Calc) deliberately refuses `SetTextPr`. `docs/API_COVERAGE.csv` row `M0082` (`SetColor`) is scoped to its
  `ApiTextPr` receiver (`MLR-24`, `tests/test_text_runs.py`); this range receiver shares the member name but is a
  distinct class and is proven by `tests/test_writer_range_color.py`. **Not covered:** `ApiDocument.Search()`
  based "Color all" (`M0208` still TODO); per-character sub-formatting inside one run.
- **Accept if:** with body `AAA BBB` and `AAA` selected, the fixture colours it `0xEE3322`; the body text is
  unchanged, the `AAA` portion's `CharColor` is exactly `0xEE3322`, the ` BBB` portion is **not** red, and one
  Undo removes the colour (`tests/test_writer_range_color.py`, `tests/plugins/writer-range-color`). The promoted
  guard `73e56d7c…` has no `ApiTextRange.SetColor`, so the same fixture fails. **Live-proven subset:** 25.8.7.3.

#### MLR-65 `Api.CreateImage` + `ApiParagraph.AddDrawing` insert one inline Writer image (M)
- **Difference:** `archive/adobephotoeditor/scripts/photoeditor.js:113-127` (word branch) does
  `oImage = Api.CreateImage(sUrl, nEmuWidth, nEmuHeight); oParagraph.AddDrawing(oImage);
  oDocument.InsertContent([oParagraph])`, with EMU = `(px/96)*914400`. The host inserted **nothing** for images
  (the shim documented them as "refused, not silently dropped"). Now `CreateImage` returns an `ApiImage`,
  `AddDrawing` appends `{image:{src,widthEmu,heightEmu}}` to the existing paragraph-segment list, and
  `insertSegmentsAt` inserts a single `TextContentAnchorType.AS_CHARACTER` `TextGraphicObject` at the caret,
  sized `Width = Height = EMU/360` (1/100 mm). It extends the existing segment/InsertContent owner: no new native
  op, no `ApiDrawing`/shape/chart model. A `data:` URL is decoded in-process (base64) and fed through
  `SequenceInputStream` + `GraphicProvider`; upstream's EMU→mm conversion (`/36000`) matches `/360` at 1/100 mm.
- **Editor scope:** Writer only (`word`). `insertImageAt` refuses Calc; `cell`/`slide` image paths, `CreateShape`,
  `ReplaceCurrentImage`, `AddObject` (OLE), `SetWidth`/`SetHeight` on the image, rotation/crop/wrap anchoring and
  per-run image anchoring are **not covered**.
- **Accept if:** with body `HEADTAIL` and the caret after `HEAD`, a fixture that packs a 96 px image
  (`CreateImage(src, 914400, 914400)` → `Width=Height=2540`) via `CreateParagraph`/`AddDrawing`/`InsertContent`
  leaves the body text unchanged, produces exactly **one** `AS_CHARACTER` graphic of `2540×2540` (±1) whose Frame
  sits between the `HEAD` and `TAIL` portions, and one Undo removes it and restores the text
  (`tests/test_writer_image_insert.py`, `tests/plugins/writer-image-insert`). The promoted guard `73e56d7c…` has no
  `Api.CreateImage`, so the same fixture fails (`TypeError: not a function`). **Live-proven subset:** 25.8.7.3.
  - **Two insertion paths, only one live-proven (slice 56).** The gate above is the *detached* path:
    `CreateImage` → `AddDrawing` on an `Api.CreateParagraph()` → `InsertContent`, which inserts at the live caret.
    `AddDrawing` on a paragraph already in the document instead appends to **that paragraph** through
    `writer.insertRunAt(index, null, [{image}])`, never the caret; this is shim-unit proven
    (`tests/test_api_shim.js`: exact dispatch, receiver index, retryable image after a native refusal) but has
    **no** live Writer gate. A live `AddDrawing` also passes the MLR-45 generation guard and consumes the image
    only after the native insert succeeds. **Not claimed:** the live-receiver anchor position in a real document,
    and any image path other than `ApiImage` on a body paragraph.

#### MLR-66 `ApiDocument.Search(sText, isMatchCase)` returns one live range per literal hit (M)
- **Difference:** `example_search_and_change_text_background_color` (Format>Color all) does
  `var arrRanges = oDocument.Search(text, false); for (...) arrRanges[i].SetColor(r,g,b,false)`
  (`scripts/code.js:57-70`), and `converterToOform` searches per paragraph. The host had no
  `ApiDocument.Search`, so the click threw and nothing was coloured. `Search` now returns ONE range handle
  per hit in document order; each handle exposes `GetText`, `SetTextPr(ApiTextPr)` and `SetColor(r,g,b[,isAuto])`
  through the SAME character-property owner as `ApiTextRange.SetColor` (`applyTextProperties`), so no new
  native text-property path and no `ApiRange` (Calc) model. Each search enumerates the document ONCE,
  appends its hits to one command-owned vector, and returns `{first,count,generation}`; a hit is addressed by
  a **nonrecycling integer id** into that vector, so colouring K hits costs one search plus K range writes
  (not K+1 full searches), and a range saved before a later `Search` still names its own word. A handle that
  carries a generation other than the running command's is refused natively, and the hit setter requires an
  unlocked command Undo context before writing.
- **Scope:** the BODY only. LibreOffice's own `XSearchable` search continues into headers, footers, footnotes
  and frames after the body (`SwXTextDocument::FindAny` → `InOther`,
  `sw/source/uibase/uno/unotxdoc.cxx:815-881`); a hit is kept only when its owning `XText` is the body, so a
  body-scoped plugin cannot colour a header. Table cells have their own `XText` and are likewise excluded.
  A search exceeding 10000 hits is a hard error, never a silent partial result.
- **Editor scope:** Writer only (`word`). The search is LITERAL (`SearchRegularExpression=false`) and
  case-optional (`isMatchCase` defaults to false). **Not covered:** the RegExp form of `sText`, searching a
  single `ApiParagraph`/`ApiTable` receiver (only the document body is searched), overlapping/nested hits,
  Unicode case folding beyond what LO's descriptor does, and a search that outlives its `callCommand` (the
  vector is command-scoped; a stale handle fails loudly rather than formatting an earlier command's search).
- **Accept if:** with body `Alpha beta Alpha gamma alpha` and a fixture that runs
  `Search("Alpha", false)` then `SetColor(0xEE,0x33,0x22)` on every hit, UNO observes the body text
  unchanged, the FULL per-character colour vector equal to the baseline except exactly the three
  `Alpha`/`Alpha`/`alpha` body hits (`CharColor 0xEE3322`), a same-token header left at baseline, and one Undo
  that restores the exact baseline vector (`tests/test_writer_search_color.py`,
  `tests/plugins/writer-search-color`). The promoted guard `73e56d7c…` has no `ApiDocument.Search`, so the
  same fixture fails. **Live-proven subset:** 25.8.7.3.

#### MLR-67 `ApiDocument.InsertTextForm` + `ApiTextForm` create one inline text form; placeholder is the control's own text, form key is `Tag` (M)
- **Difference:** `converterToOform`'s `CreateFields` (`scripts/ToFormsConverter.js:404-414`) selects a range with
  `ApiParagraph.GetRange(nStart, nEnd).Select()`, then `oRange.InsertTextForm({placeholderFromSelection:false,
  keepSelectedTextInForm:false})` and calls `oForm.SetPlaceholderText(str)` / `oForm.SetFormKey(str)`. The host
  had no `InsertTextForm`, no `ApiTextForm`, and no `ApiParagraph.GetRange`, so the whole conversion click threw.
  **Mapping:** a text form is an inline `com.sun.star.text.ContentControl` inserted over the live selection
  (`text.insertTextContent`). Its **placeholder is the control's own visible text** — LO 25.8.7.3 silently drops a
  `PlaceholderDocPart` set over UNO on an inserted control (reads back `""`, probes 6/7), so the host replaces the
  control's own `XText` string and sets `ShowingPlaceHolder=true` instead. The **form key is the control's `Tag`**
  property (empty clears). `SetPlaceholderText`/`SetFormKey` follow upstream's shape: a non-string (or, for the
  placeholder, an empty string) returns `false` and writes nothing; any non-empty string key is accepted.
  `GetRange(start,end)` is addressed by **paragraph index + UTF-16 offsets into that paragraph's text**, not a live
  range object; its `Select()` moves the view cursor so `InsertTextForm` replaces exactly that slice.
- **Scope / not covered:** Writer only (`word`). The upstream form **key-sharing / sync model** is NOT reproduced
  (`SdtPr.js:884-916`, `FormsManager.js:186-204`): each control is independent, so two forms that share a key in
  ONLYOFFICE do not mirror each other here. `GetFormKeysByRole` (`M1497`) is NOT implemented. `placeholderFromSelection:true`
  is **refused** (only the caller's `false` path is proven). Checkboxes, comboboxes, dropdowns, date forms and the
  `keepSelectedTextInForm:true` path are out of this rule. A control inserted this way is plain-text (`PlainText=true`).
- **Accept if:** seed `Hello {world} token here`, put the caret at the start, and have a fixture call
  `GetRange(6,13)`, refuse `placeholderFromSelection:true`, `range.Select()`, `InsertTextForm({...false})`,
  `SetPlaceholderText("{world}")`, `SetFormKey("WORLDKEY")`, then read both back. UNO observes exactly **one**
  content control (portion `TextPortionType=="ContentControl"`) whose text is `{world}`, `Tag=="WORLDKEY"`,
  `ShowingPlaceHolder==true`, `PlainText==true`, the body unchanged apart from `world`→`{world}`, exactly **one**
  Undo, and one Undo restores the seed and removes the control (`tests/test_writer_text_form.py`,
  `tests/plugins/writer-text-form`). The promoted guard `73e56d7c…` has no `InsertTextForm`, so the same fixture
  fails (`TypeError: not a function`). **Live-proven subset:** 25.8.7.3.

#### MLR-68 `ApiParagraph.GetRange(start,end).Select()` resolves UTF-16 offsets to text, not cursor steps (M)
- **Difference (hardening of MLR-67):** the first slice-53 `rangeSelect` implementation moved a cursor with
  `goRight(start)`, `goRight(end-start)`. That is wrong in three measured ways on 25.8.7.3: (1) `XTextCursor.goRight`
  takes a **`sal_Int16`** (`XTextCursor.idl`), so a 32-bit offset narrows silently — `goRight(70000)` moved only
  `4464` and still returned `true`; (2) a **surrogate pair** is two UTF-16 code units but **one** cursor step
  (`"A😀B"` steps `0→1→3→4`), so offset `2` is unreachable; (3) an **inline `AS_CHARACTER` object** is zero
  characters but **one** step (`"A<image>B"` has string `"AB"`, steps `0→1→1→2`). `GetText()` used a plain
  `OUString::copy`, so `GetText()` and `Select()` disagreed about which text a range names.
  **Mapping:** resolve the two UTF-16 offsets to cursor positions through the paragraph's **text portions**
  (`writerParagraphChildren`), counting Unicode **scalars** inside each text portion and stepping the cursor in
  `≤32767` chunks. An offset that **splits a surrogate pair** is refused by both `rangeSelect` and
  `paragraphRangeText` (they must agree on which ranges exist). A range whose interior strictly contains an inline
  object is refused (no contiguous Writer selection can cover both sides without including the object). Before the
  view selection is moved, the resolved cursor's string is compared with `text.copy(start,end)` and a mismatch is a
  hard error, so a wrong selection is never published. A range ending exactly on the paragraph end is allowed.
- **Scope / not covered:** Writer only. `Select()` is *supposed* to move the user's selection (that is the
  contract); the fix is that it now moves it to the **right** text. Selecting a range that would have to span an
  inline image is refused rather than approximate. Nested content controls and multi-paragraph ranges are not
  addressed here.
- **Accept if:** `writer_text_form` seeds paragraphs `A😀B`, `A\tB`, and 40000 `x`, and asserts in-command
  `GetRange(0,1)=="A"`, `GetRange(1,3)==emoji`, `GetRange(3,4)=="B"`, tab slice, and the 40000-char tail slice
  equals JS `slice`; a split-pair `GetRange(2,4).GetText()` is refused; and after `GetRange(1,3).Select()` the UNO
  **view cursor** reads back exactly the emoji. The whole fixture still yields exactly one content control, one
  Undo, and one Undo restores the seed. The promoted guard `73e56d7c…` fails the same gate (`TypeError: not a
  function`). **Live-proven subset:** 25.8.7.3.

#### MLR-69 Content-control read + navigation: token identity, supplier scope, inner-story caret (M)
- **Difference (inverse hardening: the host adds the identity LO lacks):** ONLYOFFICE hands a plugin an opaque
  `InternalId` per content control and four navigation members key off it (`GetAllContentControls`,
  `GetCurrentContentControl`, `SelectContentControl`, `MoveCursorToContentControl`). LO 25.8 has **no native stable
  control id**: the `Id` property repeats (`three controls all read Id==0`) and index/offset shift on every edit.
  Returning `Id` or a live index would navigate to the **wrong control** after any edit. A retained `XTextContent`
  reference **does** compare equal across re-enumeration (UNO wrapper reuse), so the host owns a document-scoped
  token registry and emits `cc<N>` as `InternalId`. Tokens are per-`XComponent`, monotonic, never reused, and the
  entry holds a **weak** reference (a strong one would keep a closed document alive); a stale/unknown token is
  refused, never resolved to a different control.
  **Mapping:** `GetAllContentControls` enumerates the document's `XContentControlsSupplier`, which includes **table
  cell** controls that a body paragraph walk misses; each record is `{InternalId, Id, Tag}`. `GetCurrentContentControl`
  returns the token whose control range contains the view cursor, using `XTextRangeCompare.compareRegionStarts` and
  skipping controls in a different story (a cell control cannot be compared to the body cursor). `SelectContentControl`
  selects the control's **whole** range and `MoveCursorToContentControl(id, isBegin)` collapses the caret at its
  start (default `isBegin=true`) or end. The control is an **`XText`** (its own story): the anchor's
  `getStart()`/`getEnd()` are boundary points *outside* the inner story, so addressing through the anchor leaves a
  collapsed caret and `PasteText` then writes **before** the control (`FIRST`→`FIRSTREPLACED`) instead of replacing
  it. `SelectContentControl` therefore selects with two **distinct** inner cursors (one cursor is a live position;
  reusing it for both endpoints aliases start and end), while `MoveCursorToContentControl` places one inner cursor
  and `GetCurrentContentControl` compares the anchor range against the view cursor **without moving it** (a pure
  read). **Permission:** `SelectContentControl` and `MoveCursorToContentControl` move the live view cursor, so unlike
  pure readers they require `document.edit` (see ADR-002); `GetAllContentControls` and `GetCurrentContentControl` are
  readers and run under `document.read`. A read-only grant cannot navigate. In the `writer_content_controls` fixture
  read/select/move add **zero** Undo - but that measures this fixture only: a live-caret move out of a Writer table
  cell with pending number recognition can apply the cell format and append an Undo with no user input, so zero Undo
  is not a general guarantee.
- **Scope / not covered:** Writer only. The legacy `onMethodReturn` + `Asc.plugin.info.methodName` dispatch the pinned
  tags/navigation examples use is served (`extension/content/runtime.js`); the runtime does **not** implement
  upstream's `isWaitMethod` queue, so concurrent legacy requests are each answered by id. No native `InternalId`
  exists, so tokens are host-local (not stable across close/reopen — a reopened file is a new `XComponent` and a new
  token sequence). Supplier enumeration is C indexed reads with LO-side sorting (`O(C^2 log C)` worst case,
  analytic only, unmeasured). A stale select followed by an *unawaited* upstream paste is not specially guarded
  (the paste uses whatever the live caret is); nested controls and cross-control selections are not addressed here.
- **Accept if:** `writer_content_controls` seeds two body controls (both `Tag "dup"`, so a token is provably not the
  Tag) and one table-cell control; the fixture drives the chain through the **legacy** dispatch only
  (`GetAllContentControls → MoveCursorToContentControl → SelectContentControl → PasteText("REPLACED") →
  GetCurrentContentControl → MoveCursorToContentControl(second,true) → PasteText("SECOND")`) and asserts, read back
  through UNO: all three controls listed (the cell proves the supplier path), body controls read exactly
  `["REPLACED","SECONDSECOND-CONTROL"]`, the cell control is untouched, the text after control #1 (`" tail"`)
  survives, `InternalId`s are selector-safe and unique, and there are **exactly 2** Undo actions (the two pastes;
  the two navigations and one select add none). **Live-proven subset:** 25.8.7.3.

#### MLR-70 Writer text highlighter: `CharHighlight` is a third colour property, and document metadata needs a command-owned Undo (M)
- **Difference (inverse hardening: the host adds both the property and the undo LO lacks):** three measured gaps
  block the pinned Text Highlighter's Apply/Revert in Writer 25.8. (1) ONLYOFFICE `ApiTextPr.SetHighlight(name)`
  writes a dedicated highlight colour that is **not** the foreground (`CharColor`) and **not** the shading
  (`CharBackColor`); LO exposes it as a distinct `CharHighlight` (`sal_Int32`, `-1` = none). Mapping it onto either
  of the other two would repaint the wrong thing. ONLYOFFICE passes a **named** palette (16 names: black…lightgray),
  so the host packs each name to `0xRRGGBB`; an unknown name **keeps the prior value** (upstream's `switch` falls
  through, it does not throw mid-command); a non-string is refused loudly. (2) `ApiDocument.GetCore()` +
  `ApiCore.SetLanguage(tag)`/`GetLanguage()` read and write the **document** metadata language
  (`XDocumentProperties.Language`), which is a different thing from `GetDocumentLang`/the default style's
  `CharLocale` and must not be conflated with it. (3) LO writes `dc:language` but records **zero** Undo titles for
  that metadata-only change (measured probe), so a plugin's single `executeMethod("Undo")` would restore the
  highlight and leave the language changed. The host therefore records a **command-owned `XUndoAction`** inside
  the open `Plugin command #N` context that restores the whole `Locale`.
  **Mapping:** `SetHighlight` → `CharHighlight` (`0xRRGGBB` integer, `-1` clears), never `CharColor`/
  `CharBackColor`. `writer.getCoreLanguage` reads `XDocumentPropertiesSupplier`→`XDocumentProperties.Language` and
  `writer.setCoreLanguage` writes it; an equal-locale write is a **no-op** (no extra Undo), and
  `requireCommandUndo()` runs **before** the write so a command that cannot roll back never mutates metadata; if
  `addUndoAction` then fails the prior `Locale` is restored. `LanguageUndoAction` holds a **weak** model reference
  and throws `UndoFailedException` if the target is disposed. The language tag is parsed as `lang[-REGION]` only
  (2–3 letter language, 2-char region upper-cased); a script/variant subtag is **refused, never truncated**, so a
  tag the host cannot represent is not silently narrowed.
- **Setter refusal boundary (ADR-003 rule 9):** `SetHighlight` never throws. A non-string, an absent argument, or
  an unknown name is a no-op that returns `this`, because upstream's `private_getHighlightColorByName`
  (`word/apiBuilder.js:37212`) falls through to `private_OnChange()` and returns `this` with the old value intact.
  Only the literal lowercase `"none"` clears.
- **`qlt` round-trip:** `Locale.idl` (since LO 4.2) stores a language tag that has no ISO 639/3166 form as
  `Language=="qlt"` with the full BCP-47 tag in `Variant`. `GetLanguage` returns that stored tag verbatim; it never
  reports `"qlt"`, which would name a language the document does not have.
- **Scope / not covered:** Writer only (Calc refuses `setCoreLanguage`); `GetHighlight` has no reader yet
  (`M0651` stays TODO), so a plugin cannot read the applied colour back in this slice. The metadata language is the
  document property, not the character or proofing language. Save/reopen persistence of `dc:language` is not
  measured by this gate.
- **Accept if:** the `writer_text_highlighter` fixture runs the pinned receiver order
  (`GetCore → SetLanguage("fr-FR") → GetLanguage → GetRangeBySelect → SetTextPr(SetHighlight("yellow"))` + the
  search-hit `SetTextPr` path) and, read back through UNO, the **full per-character `CharHighlight` vector** equals
  the baseline everywhere except the three body hits (`"Alpha","Alpha","alpha"`), which are `0xFFFF00`
  (`yellowCount=15`); body text is unchanged; `CharBackColor` shading and `CharColor` foreground are untouched; the
  page-header token is unchanged (body-only search scope); document metadata is `fr-FR`; there is **exactly one**
  Undo title; **one** Undo restores **both** the highlight vector and the metadata (`en-US`), and Redo replays both.
  The promoted guard `73e56d7c…` fails the same fixture (`TypeError: not a function`) with metadata staying
  `en-US` and zero Undo titles. **Live-proven subset:** 25.8.7.3.

#### MLR-71 Calc `ApiRange.GetFormula` returns the raw value (no format, no apostrophe escape); one cell only (M)
- **Difference (narrowed member):** ONLYOFFICE `ApiRange.GetFormula` (sdkjs `cell/apiBuilder.js:11593`)
  answers a **formula** cell's formula text with its leading `=`; for a non-formula cell it falls back to
  `GetValue2` — the **raw** value, without number formatting and without text escaping — and so preserves the
  JS type (number vs string). It also answers a multi-cell block with a 2-D array of formulas. The host
  implements the **single-cell** read with a type split that matches that contract:
  a FORMULA cell returns UNO `XCell.getFormula()`, whose stored text is `{=…}` for a **matrix** formula and is
  therefore normalised by stripping the surrounding braces so the result always starts with `=`;
  a non-formula cell returns `XCellRangeData.getDataArray()`'s cell value as-is (double → JSON number,
  string → JSON string, empty → `""`). Multi-cell is **not** implemented: a rectangle wider than one cell is
  refused loudly (`getFormula requires a single cell`) instead of returning a wrong shape.
- **Mapping:** shim `ApiRange.GetFormula()` (no arguments; extra args throw `TypeError`) → native
  `calc.getFormula(sheet, address)`, which resolves the range, refuses a multi-cell rectangle, then returns
  either `quoteJson(utf8FromOUString(formula))` (FORMULA, braces stripped) or `jsonFromAny(rows[0][0])`
  (non-formula). It is a **read** at the UNO level, but that does not make it a `document.read` method: it is
  reached through `callCommand`, and `src/protocol_adapter.cxx:128–132` gates **every** `callCommand` on
  `document.edit`. A plugin that needs it therefore needs both permissions (the pinned Serbian Text Converter
  already declares both).
- **Why this exact mapping:** the first implementation used UNO `XCell.getFormula()` for *all* cells. That is
  **not** upstream's `GetValue2` fallback: LO's `getFormula()` returns a number-format-shaped string, and for
  numeric-looking text it applies an apostrophe escape. Measured on 25.8.7.3, TEXT `"007"` came back `"'007"`
  and TEXT `"'007"` came back `"''007"`; VALUE `1e20` came back in LO `General` form (`1E+020`) instead of the
  JS number. Plugin code that compares or writes back the value would corrupt the cell, so this is a real
  contract defect, not a cosmetic one.
- **Why multi-cell is refused, not approximated:** a cell-by-cell consumer (the pinned Serbian Text Converter's
  `ForEach` loop, `code.js:339`) only ever calls `GetFormula()` on one `ApiRange` per iteration, so the
  single-cell path is the whole measured demand. Returning a scalar for a multi-cell range would violate
  ADR-003 item 1 (scalar versus array); fabricating a 2-D array would add a shape no pinned plugin reads.
  Refusing is honest and testable. Note also that the host's `ForEach` refuses a selection above **256** cells
  (a read-budget guard) while upstream allows **2000**; that is a separate, already-recorded limitation of the
  range iterator, not of `GetFormula`.
- **Encoding:** all strings cross the JSON boundary through `utf8FromOUString()` (`src/utf8.hxx`), which keeps
  the full byte length. The earlier `ou.toUtf8().getStr()` idiom silently truncated at an embedded NUL; that was
  a shared defect across fifteen call sites and is fixed at the owner, not with per-call copies.
- **Scope / not covered:** Calc only. `GetFormula` is not a Writer/Impress/PDF reader here. Arbitrary
  formula-dialect equivalence is **not** claimed — the host returns LibreOffice's stored formula text, so a
  formula that ONLYOFFICE and LO spell differently (function names, argument separators) is returned in LO's
  spelling, not normalised to ONLYOFFICE's. The multi-cell 2-D shape is not claimed.
- **Accept if:** `tests/test_calc_formula_read.py` seeds B2 TEXT Cyrillic, C2 FORMULA `="<same>"`, D2 VALUE 42,
  E2 an unselected sentinel, and a T1–T7 contract block (TEXT `"007"`, TEXT `"'007"`, VALUE `42`,
  **matrix** `{=T3*2}`, empty, `=1+2`, `"Hello"`), selects B2:C2, and the pinned receiver order runs. It then
  asserts the plugin wrote **exact** `Z1` probe output (`string:"007"`, `string:"'007"`, `number:42`,
  `string:"=T3*2"`, `string:""`, `string:"=1+2"`, `string:"Hello"` — value *and* type per cell), and that the
  region snapshots round-trip through one full Undo and Redo. Read back through UNO: B2 becomes the Latin text
  (TEXT), C2 stays a FORMULA with its `="…"` intact and its Cyrillic displayed string, D2 stays 42, E2
  untouched; exactly one Undo title. The physical leg `tests/test_upstream_serbian_converter.py` drives the
  **unmodified** pinned plugin's `Convert to Latin` button by an AT-SPI/xdotool click whose ancestor path is
  asserted (`frame:'Plugin Host' > document web:'Serbian text converter' > push button:'Convert to Latin'`) so a
  stray "contains latin" button cannot pass, and compares full before/after snapshots plus exact Undo/Redo.
  The pre-slice guard `4e21299d…` flattens C2 to TEXT (the reproduced red control).
- **Live-proven subset:** LibreOffice 25.8.7.3, Linux x86_64.

### Differences that are NOT acceptable (always escalate)

A card that sees one of these stops work on the member, marks it `ESCALATE` (section 4, rule 3) and does not
change code to hide it.
Items 1 and 9 below do not apply to a member whose value difference or refusal is enumerated in MLR-16, MLR-17 or
MLR-18; those members are still escalated for any difference those rules do not name.

1. Different return type or shape: number versus string, scalar versus array, wrong array dimensions, an
   object where `null` is expected or the reverse (beyond MLR-15).
2. Different user-visible text content: lost, extra or changed letters, digits, punctuation (beyond MLR-7).
3. The operation acts on the wrong target: another cell, paragraph, run, sheet or element; off-by-one indexes.
4. Wrong computed value: a list number, formula result or count outside MLR-2, MLR-8 or MLR-13.
5. A setter that is accepted but has no effect, or a getter that returns a constant default instead of the
   real value.
6. Side effects outside the target: neighbouring content, styles or document settings change.
7. Data not kept when the document is saved and reopened in ODF; data lost in OOXML (classify as CORE, K-3,
   by Sonnet; never MAPPED-LIMITED).
8. Undo: a `callCommand` takes more than one undo step, or a failed command leaves the document changed.
9. Throwing where ONLYOFFICE returns a value, or returning a value where ONLYOFFICE fails (beyond MLR-15).
10. Crash, hang, watchdog timeout, or a performance budget of the checker exceeded.
11. Any fix that would need a denylisted interface or method (ADR-002), or an edit of a test, expectation,
    template, recipe, allowlist, denylist or C++ file.
12. A difference that seems to fit a rule but exceeds its tolerance, or would need two rules for one value.
13. A difference in a member whose behaviour depends on content controls, plugin objects or OLE data
    (WP9, K-3): classify, do not waive.

## Consequences

- Haiku applies rules by ID; judgement stays with Opus (rule set) and Sonnet (review of **R** rules).
- Sonnet reviews every card that cites an **R** rule, in addition to the 1-in-10 spot check; this raises review
  cost for Writer formatting cards. **M** rules are checked by F9 alone.
- Required follow-up (Sonnet): F9 support for `tests/mlr_waivers.csv` and the **M** checks; an `mlr` column in
  `API_COVERAGE.csv`; index rule, style-name table and enum tables in `_convert.js` (F4).
- The usage-weighted gate counts MAPPED-LIMITED as covered. If more than 10 % of the usage-weighted calls end up
  MAPPED-LIMITED under **R** rules, Opus reviews whether a rule is too loose.

## Open questions (user decisions)

**User decisions, 2026-11-28:**

1. **Tolerances in MLR-1, MLR-2 and MLR-13: ANSWERED, kept as proposed.** Tighten them later only when
   real test runs give measured values.
2. **MLR-3 (document defaults): ANSWERED, accepted.** New content uses LibreOffice's default fonts and sizes.
   Each affected test is recorded as MAPPED-LIMITED with MLR-3.
3. **Document Builder licence (F6): ANSWERED 2026-11-28.** The project inherits the licence of its sources.
   Document Builder is AGPL-3.0 (`ONLYOFFICE/DocumentBuilder`), so expectations generated with it are treated as
   AGPL-derived. Running it to make expectations is allowed; shipping its binaries is not in scope. Open points for
   counsel are in `docs/LICENSING.md`. Desktop Editors runs are not covered by this answer.

## Decisions (round 2, 2026-11-28)

- Pilot members: the ten shim methods in `docs/UNO_MAPPING.md` (`docs/DECISION_LOG.md`, item 13).
- Classification of a member that has no sdkjs declaration or that is unclear: UNCLASSIFIED, which the host treats as edit
  (`docs/API_CLASSIFICATION_RULES.md`, revision 2026-11-28).

#### MLR-72 Writer `ApiImage.SetWrappingStyle`: only `"inline"` and `"inFront"` are mapped; `"inFront"` is measured as Writer's "In Front of Text" (M)
- **Difference (narrowed member):** upstream `ApiDrawing.SetWrappingStyle(sType)` accepts
  `inline | square | tight | through | topAndBottom | behind | inFront`, mutates the drawing and returns
  **`true`**, or returns **`false`** for an unknown string (sdkjs `word/apiBuilder.js`, `ApiDrawing`). The host
  models only the two styles measured against LibreOffice's own importers:
  - **`"inline"`** — the drawing stays inline (Writer `AS_CHARACTER`), the behaviour the pre-slice host already
    produced for `CreateImage`/`AddDrawing`/`InsertContent` (MLR-65);
  - **`"inFront"`** — the drawing becomes **anchored and text-ignoring**. ONLYOFFICE names this triple
    `(Anchor, WRAPPING_TYPE_NONE, BehindDoc=false)`, but that naming is NOT Writer's: a synthetic DOCX with
    `<wp:wrapNone/> behindDoc="0"` (LibreOffice's own "In Front of Text") read back through UNO on 25.8.7.3
    reports **`AnchorType=AT_CHARACTER`, `Surround=WrapTextMode_THROUGH`, `Opaque=true`,
    `SurroundContour=false`** (Writer's importer maps `wrapNone` to `THROUGH`; `NONE` would push text
    above/below). The host sets exactly that triple before the insert, so `inFront` lands as Writer's
    foreground image rather than as a guess from ONLYOFFICE's enum spelling. Every **other** upstream string
    returns `false` with **no mutation and no side effect** — the host has no measured mapping for their wrap
    and behind semantics, and approximating them silently is worse than refusing.
- **Receiver:** `ApiImage` (the object `Api.CreateImage` returns), matching upstream's `ApiImage extends
  ApiDrawing`. The method returns a **boolean**, not `this`; it takes exactly one string argument and throws
  `TypeError` otherwise. The chosen value rides an **optional** `wrapping` key on the existing image segment,
  so an image that never calls `SetWrappingStyle` serialises exactly as before.
- **Timing limit (measured, not claimed beyond):** this is a **pre-insertion** contract. `SetWrappingStyle` sets a
  JS field that `partsToSegments` serialises when the image is inserted. Called **after** a live `AddDrawing`
  (the image is already a Writer frame), the setter still returns `true` but changes only that detached JS field;
  it cannot reach the already-inserted UNO graphic, whose wrapping stays as it was. A post-insertion change is a
  **refusable** action (return `false`) or a documented no-op, not a silent field update that looks successful.
- **Why the cursor-step model changed too (owner defect found while measuring):** `insertSegmentsAt` had
  hard-coded **1 cursor step per image segment** for the pass-2 formatting walk. Measured on 25.8.7.3, an
  inline `AS_CHARACTER` frame costs **1** step but an anchored frame costs **0** — inserting text on the same
  cursor lands immediately after an anchored frame. With the old constant, any block containing text *after*
  an image formatted the WRONG characters (`[AA, image, BB]` marked `"A"` instead of `"B"`). The step count is
  now `wrapping == "inFront" ? 0 : 1`, which is a fix at the owner of both paths, not a per-call workaround.
- **Mapping:** shim `ApiImage.SetWrappingStyle` → the value is carried in `partsToSegments`' image segment →
  native `insertSegmentsAt` image branch validates the string (`unsupported image wrapping style: …` before
  any edit) and `insertImageAt` applies the anchor/wrap/opaque triple. It is reached through `callCommand`, so
  it needs `document.edit` (`src/protocol_adapter.cxx`).
- **Layout oracle, not a property read:** `tests/test_writer_image_wrap.py` first inserts a **direct-UNO
  inline control image of the same size** and requires it to push the following paragraph down
  (measured `+3606` 1/100 mm on 25.8.7.3) and Undo to restore it — otherwise a host that inserted nothing would
  also report "no movement". Only then does it assert the fixture's floating image is
  `AT_CHARACTER`/`THROUGH`/`Opaque`/4000x4000 and leaves that paragraph's caret Y at **exactly delta 0**, with
  one Undo removing it and Redo restoring it. A property read alone is NOT accepted as proof.
- **Scope / not covered:** Writer images only. `square`/`tight`/`through`/`topAndBottom`/`behind` are not
  claimed; `SetWrappingStyle` on shapes, charts, tables, slide or cell editors is not claimed; OnlyDraw's own
  multi-step canvas UI gesture is not claimed (the pinned API call sequence is what is proven).
- **Live-proven subset:** LibreOffice 25.8.7.3, Linux x86_64.

#### MLR-73 Writer `ReplaceTextSmart`: selected body paragraphs and bounded character formatting (M)

- **Consumer and owner.** The unmodified Serbian Text Converter transliterates (it does not uppercase).
  It drops one trailing paragraph separator before calling `executeMethod("ReplaceTextSmart", …)`.
  This dispatch and the `Api.ReplaceTextSmart` command shim share `replaceTextSmartInWriter` in
  `src/document_bridge.cxx`. Only the synthetic formatting fixture uppercases text.
- **Paragraphs.** The caller supplies an array of strings and optional string tab/newline symbols;
  the host does not split the entries again. Each entry replaces only the selected intersection of
  a main-body paragraph. A selected leading mark consumes an empty slice; a trailing mark alone
  does not select the next paragraph. LF remains a soft break; a literal CR in an entry is refused.
  Missing entries empty the remaining supported slices without merging paragraphs. Surplus entries
  append real paragraphs after the last selected paragraph, including an explicit final empty entry.
  The selection and the output are each limited to 10,000 paragraphs.
- **Formatting and refusal.** Before writing, inspect the clipped Writer text portions. Replace each
  changed slice once, last paragraph first. Replay weight, posture, height, font name, color,
  underline, strikeout and escapement at Unicode scalar positions. One portion may change length;
  a length change across multiple portions or an intersecting non-text portion is refused before
  writes. The tests check independent weight/color boundaries, including an emoji, and that a selected
  DateTime field survives refusal as the same object. The other six properties were not independently tested.
- **Undo.** A standalone conversion owns one Undo context; a command reuses its own. A locked
  manager refuses the edit. A caught native replacement error still fails the command and rolls
  back its earlier edit. In a separate test, a command that failed before writing left the user's
  identically titled edit undoable and redoable. Preflight
  refusal preserved pending Redo. Standalone failure *after* a write was not injected; preserving
  pre-existing Redo after rollback or recovering from a foreign Undo context is not guaranteed.
- **Limits.** No guarantee for hyperlink destinations (Writer can expose these as ordinary text),
  zero-width markers on selection endpoints, arbitrary styles, disjoint selections, table cells or
  frames. Calc's own conversion uses cell operations, not this Writer API. See the [physical clicks,
  Undo/Redo, synthetic refusal controls and lifecycle failures](../RESULTS.md#writer-smart-replacement-on-linux)
  on the private Linux 25.8.7.3 candidate; 25.2 and other platforms were not qualified here.
