// GetSelectedText fixture. Proves executeMethod("GetSelectedText", [props]) works on a Calc
// session (it used to throw "active document is not a text document") and honours the plugin's
// TableCellSeparator/TableRowSeparator. Upstream translation, typography and converter plugins
// split the reply on those separators, so the host must map Calc's clipboard layout to them.
//
// Three replies prove the separator mapping and the single-cell verbatim rule:
//   A1 = sep=<"\n" cell separator>   A2 = def=<SDK defaults "\t"/"\r\n">   A3 = pipe=<"|" both>
// A single-cell selection must come back byte-for-byte (no split/re-join), so all three agree.
//
// The results are written into the sheet (an observable edit), so the gate needs no test hooks.
//   Calc:   A1/A2/A3 as above for the selected range.
//   Writer: the selected paragraph is replaced with the returned text.
(function () {
  "use strict";

  function enc(value) {
    return (value === undefined) ? "<undefined>" : JSON.stringify(value);
  }

  function calcReport() {
    Asc.plugin.executeMethod("GetSelectedText",
      [{ Numbering: false, Math: false, TableCellSeparator: "\n", TableRowSeparator: "\n" }],
      function (sepReply) {
        Asc.plugin.executeMethod("GetSelectedText", [], function (defReply) {
          Asc.plugin.executeMethod("GetSelectedText",
            [{ Numbering: false, Math: false, TableCellSeparator: "|", TableRowSeparator: "|" }],
            function (pipeReply) {
              Asc.scope = { sep: enc(sepReply), def: enc(defReply), pipe: enc(pipeReply) };
              Asc.plugin.callCommand(function () {
                var sheet = Api.GetActiveSheet();
                sheet.GetRange("A1").SetValue("sep=" + Asc.scope.sep);
                sheet.GetRange("A2").SetValue("def=" + Asc.scope.def);
                sheet.GetRange("A3").SetValue("pipe=" + Asc.scope.pipe);
              });
            });
        });
      });
  }

  function writerReport() {
    Asc.plugin.executeMethod("GetSelectedText", [], function (reply) {
      Asc.scope = { text: typeof reply === "string" ? reply : "<not-a-string>" };
      Asc.plugin.callCommand(function () {
        // Writer: replace the live selection with the returned text so the gate can read it back.
        var paragraph = Api.CreateParagraph();
        paragraph.AddText("sel=" + Asc.scope.text);
        Api.GetDocument().InsertContent([paragraph]);
      });
    });
  }

  Asc.plugin.init = function () {
    // A restored panel may initialize before the test has selected its range.
    var editor = (Asc.plugin.info || {}).editorType;
    Asc.plugin.attachContextMenuClickEvent("read-selection", editor === "cell" ? calcReport : writerReport);
    Asc.plugin.executeMethod("AddContextMenuItem", [{items: [{id: "read-selection", text: "Read selection"}]}]);
  };
})();
