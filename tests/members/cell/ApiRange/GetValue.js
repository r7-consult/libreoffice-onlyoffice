// Pilot test for ApiRange.GetValue (cell). Seed (GetValue.seed.json): A1 = 1, B1 = "x".
// ONLYOFFICE returns typed values (number, string, "" for an empty cell) as rows for a range of more than one cell.
var TEST = {
  id: "cell-ApiRange-GetValue",
  setup: function (api) {
    return { target: api.GetActiveSheet().GetRange("A1:B2") };
  },
  run: function (ctx) {
    return { value: ctx.target.GetValue() };
  }
};
