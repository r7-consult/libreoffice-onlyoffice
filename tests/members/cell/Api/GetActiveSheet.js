// Pilot test for Api.GetActiveSheet (cell). Expectation: tests/expected/cell-Api-GetActiveSheet.json
var TEST = {
  id: "cell-Api-GetActiveSheet",
  setup: function (api) {
    return { target: api };
  },
  run: function (ctx) {
    return { value: ctx.target.GetActiveSheet() instanceof ApiWorksheet };
  }
};
