// Pilot test for ApiParagraph.AddText (word). Seed: two paragraphs. ONLYOFFICE appends at the END of the paragraph.
var TEST = {
  id: "word-ApiParagraph-AddText",
  setup: function (api) {
    return { doc: api.GetDocument(), target: api.GetDocument().GetElement(1) };
  },
  run: function (ctx) {
    ctx.target.AddText("!");
    return { value: [ctx.doc.GetElementsCount(), ctx.doc.GetElement(0).GetText(), ctx.doc.GetElement(1).GetText()] };
  }
};
