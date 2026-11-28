// Pilot test for ApiRange.SetValue (cell). A scalar fills the whole range; ONLYOFFICE returns true.
var TEST = {
  id: "cell-ApiRange-SetValue",
  setup: function (api) {
    return { target: api.GetActiveSheet().GetRange("C3:D4") };
  },
  run: function (ctx) {
    var ok = ctx.target.SetValue(7);
    return { value: [ok, ctx.target.GetValue()] };
  }
};
