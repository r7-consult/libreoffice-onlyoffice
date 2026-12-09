# UNO mapping for the Api shim (historical generic-bridge proposal — REMOVED)

> **REMOVED 2026-12-04.** The generic bridge this file mapped (`src/bridge_native.cxx`, `src/bridge_convert.cxx`,
> `extension/js/bridge.js`, `extension/js/bridge_allowlist.json`) was dead surface: none of it was compiled into
> `PH_SOURCES` or loaded by the engine, which evaluates only `api_shim.js`. The file is kept as a historical record
> of that abandoned proposal. The **live** plugin API path is `extension/js/api_shim.js` → `__ph_call` →
> `src/api_bridge.cxx`; the measured contract lives in [API_COVERAGE.csv](API_COVERAGE.csv),
> [ADR-003](adr/ADR-003-mapped-limited-rules.md) and [RESULTS.md](RESULTS.md). Do not treat the table below as the
> current mapping.

The table and its status column describe the **historical generic-bridge proposal**, not the running Linux shim. In the prototype, `extension/js/api_shim.js` routes range reads and writes through `__ph_call` to `src/api_bridge.cxx`. A 10,000-cell write with typed Undo and a dirty-formula read with explicit recalculation have been exercised in prebuilt Calc; see [measured results](RESULTS.md). Those tests do not qualify the generic bridge.

Each row maps one public `Api` method to the proposed UNO call chain.

| Shim method | Bridge call chain (handle in, handle out) | Kind | Status |
|---|---|---|---|
| `Api.GetActiveSheet()` | root (model) `XModel.getCurrentController` → controller `XSpreadsheetView.getActiveSheet` | read, read | Written, not run once handles and object results are wired |
| `ApiWorksheet.GetName()` | sheet `XNamed.getName` | read | Written, not run |
| `ApiWorksheet.GetRange(addr)` | sheet `XCellRange.getCellRangeByName(addr)` | read | Written, not run |
| `ApiRange.GetValue()` | range `XCellRangeData.getDataArray` | read | Needs sequence results (written in C++, not compiled) |
| `ApiRange.SetValue(v)` | range `XCellRangeData.setDataArray(rows)` | edit | Needs sequence arguments (written in C++, not compiled) |
| `Api.GetDocument()` | root (model) itself | read | Written, not run (no call) |
| `ApiDocument.GetElementsCount()` | text `XEnumerationAccess.createEnumeration`, then `XEnumeration.hasMoreElements` and `nextElement` in a loop | read | Written, not run, but a loop of bridge calls |
| `ApiDocument.GetElement(i)` | same enumeration, stop at index `i` | read | Written, not run, same loop |
| `ApiParagraph.GetText()` | paragraph `XTextRange.getString` | read | Written, not run |
| `ApiParagraph.AddText(t)` | paragraph `XTextRange.getEnd` → end range, text `XSimpleText.createTextCursorByRange(end)` → cursor, then `XSimpleText.insertString(cursor, t, false)` | read, read, edit | Written, not run. Appends at the **end** of the paragraph, as ONLYOFFICE does. A cursor made from the paragraph itself would insert at its start (`unotext.cxx` `createTextCursorByRange`), so the chain must go through `getEnd` |

Writer's text object is reached from the model through `XTextDocument.getText` (read). It is not in the table
above because the shim does not call it directly yet; it is needed in the chain for `ApiDocument` and `ApiParagraph`.

## Allowlist entries (declaring interface → methods)

| Interface | Method | Kind | Used by |
|---|---|---|---|
| `com.sun.star.frame.XModel` | `getCurrentController` | read | GetActiveSheet |
| `com.sun.star.sheet.XSpreadsheetView` | `getActiveSheet` | read | GetActiveSheet |
| `com.sun.star.sheet.XSpreadsheetDocument` | `getSheets` | read | not in the first ten; listed for `GetSheets` later |
| `com.sun.star.container.XNameAccess` | `getByName` | read | sheet lookup by name |
| `com.sun.star.container.XNamed` | `getName` | read | GetName |
| `com.sun.star.table.XCellRange` | `getCellRangeByName` | read | GetRange |
| `com.sun.star.sheet.XCellRangeData` | `getDataArray` | read | GetValue (blocked) |
| `com.sun.star.sheet.XCellRangeData` | `setDataArray` | edit | SetValue (blocked) |
| `com.sun.star.text.XTextDocument` | `getText` | read | document text |
| `com.sun.star.container.XEnumerationAccess` | `createEnumeration` | read | GetElement, GetElementsCount |
| `com.sun.star.container.XEnumeration` | `hasMoreElements`, `nextElement` | read | GetElement, GetElementsCount |
| `com.sun.star.text.XTextRange` | `getString` | read | GetText |
| `com.sun.star.text.XTextRange` | `getEnd` | read | AddText |
| `com.sun.star.text.XSimpleText` | `createTextCursorByRange` | read | AddText |
| `com.sun.star.text.XSimpleText` | `insertString` | edit | AddText |

## Value semantics (decision 2026-11-28)

Evidence: `sdkjs/cell/apiBuilder.js` (`ApiRange.prototype.GetValue`, `SetValue`) and `sdkjs/cell/model/Workbook.js`
(`Range.prototype.getTypedValue`) in the ONLYOFFICE sources.

- **GetValue returns typed values, not strings.** A numeric cell gives a number, a boolean cell a boolean, a text cell
  a string, an empty cell `""`. One cell gives the bare value; more than one cell gives an array of rows. The shim
  already does this (`getDataArray` gives doubles and strings), so no conversion is added. Gap: a boolean cell reads
  as `1` or `0` in LibreOffice.
- **SetValue** converts the value to a string and parses it as typed input. Known differences in the shim, kept on
  purpose for the pilot: a string is stored as text, not parsed (`"1"` stays text, ONLYOFFICE makes a number); a
  scalar fills the whole range (as ONLYOFFICE; the native op `calc.setRange` gets `expand = true`); a 1-D array is one
  row; a 2-D array is written from the top-left cell and cut to the range (ONLYOFFICE fills missing cells with `#N/A`,
  the shim leaves them alone). When row widths differ **after clipping**, the host edits only the supplied
  cells (empty rows are skipped); more than 256 supplied in-range cells is refused before editing. Equal clipped
  widths and scalar fills do not have this 256-cell cap. All three shapes preflight the supplied cells before
  writing numbers with `XCell.setValue` and literal text with `XTextRange.setString` in the command's native Undo
  context. The Linux write path does not use `setDataArray` or custom Undo callbacks. See the
  [formatter controls](RESULTS.md#calc-chinese-formatter-toolbar-and-undo) and [ragged limits](RESULTS.md#calc-bounded-ragged-writes-and-date-picker-selection-limits).
  `null` and `undefined` clear the cell (ONLYOFFICE writes `#N/A`); a boolean or other type is
  refused with a TypeError (this value path does not implement boolean writes). SetValue returns `true`.
- **Size caps.** `calc.getRange` and `calc.setRange` read the range address first (`XCellRangeAddressable`) and refuse
  more than 1,000,000 cells. (The removed generic bridge had a separate 64 MB `BridgeSession::toJson` cap; it is
  historical and irrelevant to the live shim path.)

## Historical open questions for the generic bridge (all moot: the bridge was removed 2026-12-04)

- Sequence support was in `bridge_convert.cxx` (same calls as the Basic bridge), never compiled. The build
  machine never confirmed `getDataArray` and `setDataArray` on a real sheet through this path (moot after removal).
- A null receiver in `call` meant the session root (`rootObject()` in `src/bridge_native.cxx`). Never compiled.
- Each `ApiDocument.GetElement` call would have made a loop of bridge calls. Never measured; moot after removal.
- The engine created `Asc.bridge` for each command (`installBridge` in `src/command_engine.cxx`). `Api` always ran through
  `api_shim.js`. Never compiled.
