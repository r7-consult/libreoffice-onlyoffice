// Pilot test for ApiDocument.GetElementsCount (word). Seed: two paragraphs.
var TEST = {
  id: "word-ApiDocument-GetElementsCount",
  setup: function (api) {
    return { target: api.GetDocument() };
  },
  run: function (ctx) {
    return { value: ctx.target.GetElementsCount() };
  }
};
