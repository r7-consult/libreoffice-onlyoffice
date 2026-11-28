// Pilot test for Api.GetDocument (word).
var TEST = {
  id: "word-Api-GetDocument",
  setup: function (api) {
    return { target: api };
  },
  run: function (ctx) {
    return { value: ctx.target.GetDocument() instanceof ApiDocument };
  }
};
