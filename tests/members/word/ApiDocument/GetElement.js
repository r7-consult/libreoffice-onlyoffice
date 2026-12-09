// Pilot test for ApiDocument.GetElement (word). Seed: two paragraphs.
var TEST = {
  id: "word-ApiDocument-GetElement",
  setup: function (api) {
    return { target: api.GetDocument() };
  },
  run: function (ctx) {
    return { value: ctx.target.GetElement(1) instanceof ApiParagraph };
  }
};
