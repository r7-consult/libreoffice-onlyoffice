// Pilot test for ApiParagraph.GetText (word). Seed: two paragraphs.
var TEST = {
  id: "word-ApiParagraph-GetText",
  setup: function (api) {
    return { target: api.GetDocument().GetElement(1) };
  },
  run: function (ctx) {
    return { value: ctx.target.GetText() };
  }
};
