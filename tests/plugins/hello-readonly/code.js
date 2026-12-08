// Stage 12: report the actual Promise replies, after Writer has selected the sentinel.
Asc.plugin.init = async function () {
  const method = Asc.plugin.executeMethod;
  const result = {};
  for (let tries = 0; tries < 40; ++tries) {
    result.GetSelectedText = await method("GetSelectedText", []);
    if (result.GetSelectedText === "abc") break;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  for (const name of ["PasteText", "ReplaceCurrentWord"]) {
    try {
      result[name] = await method(name, ["changed"]);
    } catch (error) {
      result[name] = error.message;
    }
  }
  await method("LogTest", ["readonly_replies", JSON.stringify(result)]);
};
