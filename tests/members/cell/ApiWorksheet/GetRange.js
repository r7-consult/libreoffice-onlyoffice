// Pilot test for ApiWorksheet.GetRange (cell).
var TEST = {
  id: "cell-ApiWorksheet-GetRange",
  setup: function (api) {
    return { target: api.GetActiveSheet() };
  },
  run: function (ctx) {
    return { value: ctx.target.GetRange("A1:B2") instanceof ApiRange };
  }
};
