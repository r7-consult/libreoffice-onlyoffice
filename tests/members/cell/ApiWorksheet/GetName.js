// Pilot test for ApiWorksheet.GetName (cell). A blank Calc document has "Sheet1" (English UI locale).
var TEST = {
  id: "cell-ApiWorksheet-GetName",
  setup: function (api) {
    return { target: api.GetActiveSheet() };
  },
  run: function (ctx) {
    return { value: ctx.target.GetName() };
  }
};
