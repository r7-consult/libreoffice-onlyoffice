# UNO mapping for the Api shim (first ten methods)

Nothing in this table has been executed.

Each row maps one public `Api` method of `extension/js/api_shim.js` to the UNO calls the generic bridge makes.
Interface names are the **declaring** interface of the method, because `bridge_native.cxx` matches methods by
declaring class. The file `extension/js/bridge_allowlist.json` is built from this table. `tests/test_allowlist.js`
checks every entry against the IDL files in the LibreOffice tree (`LO_SRC`, default `C:\Oracle\lo`).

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
  the shim leaves them alone); `null` and `undefined` clear the cell (ONLYOFFICE writes `#N/A`); a boolean or other type is
  refused with a TypeError (ONLYOFFICE writes a TRUE/FALSE cell; `setDataArray` cannot). SetValue returns `true`.
- **Size caps.** `calc.getRange` and `calc.setRange` read the range address first (`XCellRangeAddressable`) and refuse
  more than 1,000,000 cells. In the bridge path `BridgeSession::toJson` throws when a result passes 64 MB of JSON.

## What is still missing

- Sequence support is in `bridge_convert.cxx` (same calls as the Basic bridge), but it is not compiled. The build
  machine must confirm `getDataArray` and `setDataArray` on a real sheet.
- A null receiver in `call` means the session root (`rootObject()` in `src/bridge_native.cxx`). Not compiled.
- Each `ApiDocument.GetElement` call makes a loop of bridge calls. Measure this before it is accepted (budget in
  `PLAN_FULL_API.md` section 2.3).
- The engine creates `Asc.bridge` for each command (`installBridge` in `src/command_engine.cxx`). `Api` still runs through `api_shim.js`. Not compiled.
