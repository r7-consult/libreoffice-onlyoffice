// Node-based check of extension/content/runtime.js (stage 4, protocol part).
// Run: node tests/test_runtime.js   (exit code 0 = pass)
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

function addToolbarDocument(windowStub) {
  const document = { activeElement: null };
  class Element {
    constructor(tagName) {
      this.tagName = tagName;
      this.children = [];
      this.parentNode = null;
      this.attributes = {};
      this.dataset = {};
      this.events = {};
      this.style = {};
      this.textContent = "";
    }
    setAttribute(name, value) { this.attributes[name] = value; }
    appendChild(child) {
      this.children.push(child);
      child.parentNode = this;
    }
    remove() {
      const parent = this.parentNode;
      if (!parent) return;
      parent.children.splice(parent.children.indexOf(this), 1);
      this.parentNode = null;
    }
    contains(child) {
      return this === child || this.children.some((element) => element.contains(child));
    }
    get isConnected() { return document.body.contains(this); }
    addEventListener(name, fn) { this.events[name] = fn; }
    focus() {
      document.activeElement = this;
      this.parentNode.events.focusin?.({ target: this });
    }
    click(isTrusted = true) { this.events.click({ isTrusted }); }
  }
  document.createElement = (tagName) => new Element(tagName);
  document.body = document.createElement("body");
  windowStub.top = windowStub;
  windowStub.document = document;
  windowStub.getComputedStyle = () => ({ direction: "ltr" });
  return document;
}

const sent = [];
let listener = null;
const windowStub = {
  chrome: {
    webview: {
      postMessage: function (s) { sent.push(JSON.parse(s)); },
      addEventListener: function (name, fn) { if (name === "message") listener = fn; },
    },
  },
};

const src = fs.readFileSync(path.join(__dirname, "..", "extension", "content", "runtime.js"), "utf8");
vm.runInNewContext(src, { window: windowStub, Promise, Error, JSON, Object, String, console });

const Asc = windowStub.Asc;
assert.ok(Asc && Asc.plugin, "Asc.plugin must exist");
assert.strictEqual(sent[0].type, "ready", "runtime announces ready first");

function deliver(obj) { listener({ data: JSON.stringify(obj) }); }

function toolbarParams(guid, items) {
  return [{ guid, tabs: [{ text: "Chinese Formatter", items }] }];
}

async function checkPluginModal() {
  const native = [];
  let dispatchModal;
  let postError;
  const modalWindow = {
    location: { href: "pluginhost://formatter/index.html" },
    webkit: { messageHandlers: { pluginModal: { postMessage(s) {
      if (postError) throw postError;
      native.push(JSON.parse(s));
    } } } },
    chrome: { webview: {
      postMessage() {},
      addEventListener(name, fn) { if (name === "message") dispatchModal = fn; },
    } },
  };
  const doc = addToolbarDocument(modalWindow);
  vm.runInNewContext(src, { window: modalWindow, URL, TextEncoder });
  assert.strictEqual(modalWindow.Asc.PluginWindow, undefined);
  const sdk = {};
  modalWindow.Asc = { plugin: sdk, PluginWindow() { assert.fail("SDK constructor should be rebound"); } };
  const deliverModal = (msg) => dispatchModal({ data: JSON.stringify(msg) });
  deliverModal({ type: "initialize", guid: "formatter" });

  const item = { id: "setting", type: "button", text: "Settings" };
  const toolbar = toolbarParams("formatter", [item]);
  await sdk.executeMethod("AddToolbarMenuItem", toolbar);
  const [bar, status] = doc.body.children[0].children;
  const opener = bar.children[0];
  const options = {
    url: "panels/setting.html",
    description: "<Settings>",
    isModal: true,
    isVisual: true,
    size: [450, 380],
    EditorsSupport: ["word", "cell"],
    buttons: [{ text: "<Save>", primary: false }],
  };
  const makeWindow = () => new modalWindow.Asc.PluginWindow();
  let handle = makeWindow();
  assert.throws(() => handle.show(options), /current toolbar action/);
  sdk.attachToolbarMenuClickEvent(item.id, () => handle.show(options));
  opener.click(false);
  assert.deepStrictEqual(native, []);
  assert.strictEqual(doc.activeElement, null, "pointer click need not focus the opener");
  opener.click();
  const first = handle;
  assert.deepStrictEqual(native, [{
    action: "show", id: first.id, url: "pluginhost://formatter/panels/setting.html",
    title: "<Settings>", isModal: true, size: [450, 380],
    buttons: [{ text: "<Save>", primary: false }],
  }]);

  const callbacks = [];
  sdk.button = function (button, id) {
    callbacks.push([this, button, id]);
    handle.close(); // Upstream calls close() again on the completed handle.
  };
  const firstReply = { type: "modalClosed", id: first.id, button: 0 };
  deliverModal({ ...firstReply, button: 2 }); // out-of-range id is ignored
  assert.deepStrictEqual(callbacks, []);
  deliverModal(firstReply);
  deliverModal(firstReply);
  assert.deepStrictEqual(callbacks, [[sdk, 0, first.id]]);
  assert.strictEqual(doc.activeElement, opener);
  assert.strictEqual(native.length, 1);

  handle = makeWindow();
  assert.notStrictEqual(first.id, handle.id);
  opener.click();
  first.close();
  handle.close();
  handle.close();
  assert.deepStrictEqual(native.slice(1).map(({ action, id }) => [action, id]),
    [["show", handle.id], ["close", handle.id]]);
  const second = handle;
  handle = makeWindow();
  opener.click();
  assert.strictEqual(status.textContent, "Settings could not complete.");
  assert.strictEqual(native.length, 3, "close request waits for the host to dismiss the dialog");
  handle = second;
  deliverModal({ type: "modalClosed", id: handle.id, button: -1 });
  assert.deepStrictEqual(callbacks[1], [sdk, 1, handle.id]); // host Cancel (-1) surfaces as upstream 1

  handle = makeWindow();
  opener.click();
  doc.activeElement = null;
  deliverModal({ type: "modalError", id: first.id });
  assert.strictEqual(status.textContent, "");
  deliverModal({ type: "modalError", id: handle.id });
  assert.strictEqual(status.textContent, "Settings could not complete.");
  assert.strictEqual(doc.activeElement, opener);
  assert.strictEqual(callbacks.length, 2);

  const beforeInvalid = native.length;
  for (const invalid of [
    { url: "https://formatter/setting.html" }, { url: "pluginhost://another/setting.html" },
    { url: "pluginhost://user@formatter/setting.html" }, { url: "setting.html?x=1" },
    { url: "settings.js" }, { isVisual: false }, { isModal: "yes" },
    { buttons: [] }, { buttons: [{ text: "a" }, { text: "b" }, { text: "c" }] },
    { buttons: [{ text: "Save", action() {} }] }, { size: [450] }, { size: [10, 10] },
    { events: { ready() {} } },
  ]) {
    sdk.attachToolbarMenuClickEvent(item.id, () => makeWindow().show({ ...options, ...invalid }));
    opener.click();
    assert.strictEqual(status.textContent, "Settings could not complete.", JSON.stringify(invalid));
  }
  sdk.attachToolbarMenuClickEvent(item.id, () => handle.show(options));
  handle = makeWindow();
  postError = new Error("native dispatch failed");
  opener.click();
  assert.strictEqual(status.textContent, "Settings could not complete.");
  assert.strictEqual(native.length, beforeInvalid);
  postError = undefined;
  opener.click();
  assert.strictEqual(native.at(-1).id, handle.id, "synchronous bridge failure releases the slot");
  await sdk.executeMethod("UpdateToolbarMenuItem", toolbar);
  const replacement = doc.body.children[0].children[0].children[0];
  const replacementStatus = doc.body.children[0].children[1];
  doc.activeElement = null;
  deliverModal({ type: "modalError", id: handle.id });
  assert.strictEqual(doc.activeElement, null, "do not focus a stale or replacement toolbar button");
  assert.strictEqual(replacementStatus.textContent, "");
  assert.strictEqual(status.textContent, "");
  deliverModal({ type: "initialize", guid: "formatter" });
  handle = makeWindow();
  replacement.click();
  const last = handle;
  deliverModal({ type: "initialize", guid: "another" });
  deliverModal({ type: "modalClosed", id: last.id, button: -1 });
  assert.strictEqual(callbacks.length, 2, "plugin context changed before the old dialog completed");

  // Two-button non-modal report window: attachEvent/command (parent->child), child->parent
  // modalEvent, and button id 1 delivered for the Cancel button (upstream reads 0/1, never -1).
  const evented = [];
  let reportHandle;
  sdk.attachToolbarMenuClickEvent(item.id, () => {
    reportHandle = new modalWindow.Asc.PluginWindow();
    reportHandle.attachEvent("onWindowReportReady", (data) => evented.push(["ready", data]));
    reportHandle.attachEvent("onWindowReportMessage", (data) => evented.push(["msg", data]));
    reportHandle.show({
      url: "panels/report.html",
      description: "Formatting report",
      isModal: false,
      isVisual: true,
      size: [720, 480],
      EditorsSupport: ["word", "cell"],
      buttons: [{ text: "Apply & Save", primary: true }, { text: "Cancel", primary: false }],
    });
  });
  deliverModal({ type: "initialize", guid: "formatter" });
  await sdk.executeMethod("AddToolbarMenuItem", toolbar); // fresh toolbar after the earlier removal
  const reportOpener = doc.body.children[0].children[0].children[0];
  reportOpener.click();
  const show = native.at(-1);
  assert.strictEqual(show.isModal, false, "report window must be non-modal: " + JSON.stringify(show));
  assert.deepStrictEqual(show.size, [720, 480]);
  assert.deepStrictEqual(show.buttons, [
    { text: "Apply & Save", primary: true },
    { text: "Cancel", primary: false },
  ]);
  // Child reports ready; the parent answers with a command that must reach the dialog.
  deliverModal({ type: "modalEvent", id: reportHandle.id, event: "onWindowReportReady", data: {} });
  assert.deepStrictEqual(JSON.parse(JSON.stringify(evented)), [["ready", {}]]);
  reportHandle.command("onReportPageData", { report: 1 });
  const command = native.at(-1);
  assert.deepStrictEqual([command.action, command.id, command.name],
    ["command", reportHandle.id, "onReportPageData"]);
  assert.deepStrictEqual(command.data, { report: 1 });
  // Child sends the applied result; it reaches the matching attachEvent listener.
  deliverModal({ type: "modalEvent", id: reportHandle.id, event: "onWindowReportMessage", data: "[x]" });
  assert.deepStrictEqual(evented.at(-1), ["msg", "[x]"]);
  // A foreign modalEvent id is ignored.
  deliverModal({ type: "modalEvent", id: 999999, event: "onWindowReportMessage", data: "[]" });
  assert.strictEqual(evented.length, 2);
  // A button press on the non-modal report window must NOT tear the handle down: upstream answers it
  // by issuing command("onReportWindowClosed"), whose result arrives as another modalEvent.
  sdk.button = function (button, id) { callbacks.push([button, id]); };
  deliverModal({ type: "modalClosed", id: reportHandle.id, button: 0 });
  assert.deepStrictEqual(callbacks.at(-1), [0, reportHandle.id]);
  reportHandle.command("onReportWindowClosed");
  assert.deepStrictEqual(native.at(-1).name, "onReportWindowClosed", "handle still live after button press");
  deliverModal({ type: "modalEvent", id: reportHandle.id, event: "onWindowReportMessage", data: "[]" });
  assert.deepStrictEqual(evented.at(-1), ["msg", "[]"], "child result still reaches the live handle");
  // The plugin closes the window itself; the host confirms with a Cancel-style teardown (-1).
  reportHandle.close();
  assert.deepStrictEqual(native.at(-1).action, "close");
  deliverModal({ type: "modalClosed", id: reportHandle.id, button: -1 });
  assert.deepStrictEqual(callbacks.at(-1), [1, reportHandle.id]);
}

(async function () {
  // A subframe must not answer for the plugin session. The host injects the shim into the top
  // frame only; if a subframe still receives it, send() drops every message, so no ready and no
  // callCommand/executeMethod can reach the document bridge. This guards the iframe-spoofing hole
  // without a live LibreOffice.
  {
    const subSent = [];
    const subWindow = {
      chrome: { webview: {
        postMessage: function (s) { subSent.push(JSON.parse(s)); },
        addEventListener: function () {},
      } },
    };
    subWindow.top = {}; // a non-top frame: window.top !== window
    vm.runInNewContext(src, { window: subWindow, Promise, Error, JSON, Object, String });
    const subAsc = subWindow.Asc;
    assert.ok(subAsc && subAsc.plugin, "subframe still gets the shim; it must be silent, not absent");
    assert.strictEqual(subSent.length, 0, "subframe must not send ready");
    let subResult;
    subAsc.plugin.executeMethod("PasteText", ["x"], function (value) { subResult = value; });
    subAsc.plugin.callCommand(function () { return 1; });
    assert.deepStrictEqual(subSent, [], "subframe must not send executeMethod or callCommand");
    void subResult;
  }

  // executeMethod round trip
  const p1 = Asc.plugin.executeMethod("GetSelectedText", []);
  const req1 = sent[sent.length - 1];
  assert.strictEqual(req1.type, "executeMethod");
  assert.strictEqual(req1.name, "GetSelectedText");
  deliver({ type: "method_result", id: req1.id, result: "abc" });
  assert.strictEqual(await p1, "abc");

  // error path rejects
  const p2 = Asc.plugin.executeMethod("PasteText", ["x"]);
  const req2 = sent[sent.length - 1];
  deliver({ type: "method_result", id: req2.id, error: "denied" });
  await assert.rejects(p2, /denied/);

  // callCommand sends source text and preserves an explicit recalculation opt-out.
  Asc.plugin.callCommand(function () { return 1; }, false, false);
  const req3 = sent[sent.length - 1];
  assert.strictEqual(req3.type, "callCommand");
  assert.ok(req3.source.indexOf("return 1") >= 0);
  assert.strictEqual(req3.recalc, false, "explicit false disables recalculation");

  // events reach listeners; a throwing listener does not stop the next one
  let hits = 0;
  Asc.plugin.attachEvent("onX", function () { throw new Error("boom"); });
  Asc.plugin.attachEvent("onX", function () { hits++; });
  deliver({ type: "event", name: "onX", data: {} });
  assert.strictEqual(hits, 1);

  // attachEditorEvent registers ONE handler: the host event must fire it exactly once, not twice.
  // (Regression: the handler used to be pushed into `listeners` AND set as Asc.plugin["event_"+name],
  // and fireEvent appended the direct property to the listener list.)
  let editorHits = 0;
  Asc.plugin.attachEditorEvent("onTargetPositionChanged", function () { editorHits++; });
  const attachMsg = sent[sent.length - 1];
  assert.strictEqual(attachMsg.type, "attachEditorEvent");
  assert.strictEqual(attachMsg.name, "onTargetPositionChanged");
  deliver({ type: "event", name: "onTargetPositionChanged", data: {} });
  assert.strictEqual(editorHits, 1, "attachEditorEvent handler must fire exactly once per event");

  // detachEvent stops delivery for an attached editor event, even though event_<name> was set.
  function detached() { editorHits += 100; }
  Asc.plugin.attachEditorEvent("onTargetPositionChanged", detached);
  Asc.plugin.detachEvent("onTargetPositionChanged", detached);
  const beforeDetach = editorHits;
  deliver({ type: "event", name: "onTargetPositionChanged", data: {} });
  assert.strictEqual(editorHits, beforeDetach + 1, "detached handler must not run; the other stays once");

  // handshake: initialize only stores info; ONLYOFFICE init(data) runs once, on "init", with the data
  const order = [];
  Asc.plugin.init = function (data) { order.push("init:" + data); };
  Asc.plugin.onPluginInit = function () { order.push("plugin_init"); };
  deliver({ type: "initialize", guid: "g" });
  assert.strictEqual(Asc.plugin.info.guid, "g");
  deliver({ type: "plugin_init", data: {} });
  deliver({ type: "init", data: "selected" });
  assert.deepStrictEqual(order, ["plugin_init", "init:selected"]);

  // ONLYOFFICE callback style for executeMethod (callback gets the result; errors give undefined)
  let cbResult = "unset";
  Asc.plugin.executeMethod("GetSelectedText", [], function (r) { cbResult = r; });
  deliver({ type: "method_result", id: sent[sent.length - 1].id, result: "xyz" });
  await new Promise((r) => setTimeout(r, 0));
  assert.strictEqual(cbResult, "xyz");
  Asc.plugin.executeMethod("Nope", [], function (r) { cbResult = r; });
  deliver({ type: "method_result", id: sent[sent.length - 1].id, error: "unknown" });
  await new Promise((r) => setTimeout(r, 0));
  assert.strictEqual(cbResult, undefined);

  // LEGACY dispatch: executeMethod WITHOUT a callback calls onMethodReturn, and
  // Asc.plugin.info.methodName names the request that just completed. Two requests are
  // in flight at once, so a single global method name would report the wrong one.
  const legacyReplies = [];
  Asc.plugin.onMethodReturn = function (value) {
    legacyReplies.push([Asc.plugin.info.methodName, value]);
  };
  Asc.plugin.executeMethod("GetAllContentControls", []);
  const legacyFirst = sent[sent.length - 1].id;
  Asc.plugin.executeMethod("GetCurrentContentControl", []);
  const legacySecond = sent[sent.length - 1].id;
  deliver({ type: "method_result", id: legacySecond, result: "cc2" });
  deliver({ type: "method_result", id: legacyFirst, result: [1, 2, 3] });
  await new Promise((r) => setTimeout(r, 0));
  assert.deepStrictEqual(legacyReplies, [
    ["GetCurrentContentControl", "cc2"],
    ["GetAllContentControls", [1, 2, 3]],
  ], "legacy onMethodReturn must report each request's own method name and result");
  delete Asc.plugin.onMethodReturn;
  // An explicit callback must NOT also fire onMethodReturn (upstream precedence: callback wins).
  let callbackWins = null;
  Asc.plugin.onMethodReturn = function (value) { legacyReplies.push(["unexpected", value]); };
  Asc.plugin.executeMethod("GetVersion", [], function (r) { callbackWins = r; });
  deliver({ type: "method_result", id: sent[sent.length - 1].id, result: "1.0.0" });
  await new Promise((r) => setTimeout(r, 0));
  assert.strictEqual(callbackWins, "1.0.0");
  assert.strictEqual(legacyReplies.length, 2, "an explicit callback must not also call onMethodReturn");
  delete Asc.plugin.onMethodReturn;

  // callCommand(func, isClose, isCalc, callback) carries Asc.scope and closes when asked
  Asc.scope.n = 42;
  let cmdResult = null;
  Asc.plugin.callCommand(function () { return Asc.scope.n; }, true, true, function (r) { cmdResult = r; });
  const req4 = sent[sent.length - 1];
  assert.strictEqual(req4.type, "callCommand");
  assert.strictEqual(req4.recalc, true, "explicit true enables recalculation");
  assert.deepStrictEqual(JSON.parse(req4.scope), { n: 42 });
  deliver({ type: "command_result", id: req4.id, result: 42 });
  await new Promise((r) => setTimeout(r, 0));
  assert.strictEqual(cmdResult, 42);
  assert.strictEqual(sent[sent.length - 1].type, "close", "isClose sends close after the command");

  // A plugin can initialize and populate the host cache before the menu opens.
  const items = [
    { id: "a", text: "A" },
    { id: "group", text: { en: "Group" }, items: [
      { id: "b", text: { "fr-CA": "Locale", fr: "French", en: "English" } },
      { id: "language", text: { fr: "French", en: "English" } },
      { id: "fallback", text: { "en-US": "English fallback" } },
      { id: "bare", text: { de: "Deutsch" } },
    ] },
  ];
  let clicked = null;
  let shown = 0;
  let registration;
  Asc.plugin.event_onContextMenuShow = function () { shown++; };
  function hostMenuListener(data) {
    assert.strictEqual(data.type, "Selection");
    registration = Asc.plugin.executeMethod("AddContextMenuItem", [{ guid: Asc.plugin.guid, items }]);
  }
  Asc.plugin.init = function () {
    assert.strictEqual(Asc.plugin.info.lang, "en-US");
    assert.strictEqual(Asc.plugin.guid, "g");
    assert.strictEqual(Asc.plugin.tr("Group"), "Group");
    Asc.plugin.attachContextMenuClickEvent("b", function (d) { clicked = d.id; });
    Asc.plugin.attachEvent("onContextMenuShow", hostMenuListener);
  };
  const menuStart = sent.length;
  deliver({ type: "init", data: "" });
  assert.strictEqual(shown, 1);
  assert.deepStrictEqual(sent.slice(menuStart), [{ type: "contextMenu", items: [
    { id: "a", text: "A" },
    { id: "b", text: "English" },
    { id: "language", text: "English" },
    { id: "fallback", text: "English fallback" },
    { id: "bare", text: "bare" },
  ] }]);
  assert.strictEqual(await registration, true);
  deliver({ type: "event", name: "onContextMenuClick", data: { id: "b" } });
  assert.strictEqual(clicked, "b");

  deliver({ type: "initialize", guid: "g", lang: "fr-CA" });
  assert.strictEqual(Asc.plugin.info.lang, "fr-CA");
  const updateStart = sent.length;
  let updateResult;
  assert.strictEqual(await Asc.plugin.executeMethod("UpdateContextMenuItem", [{ items }], function (r) {
    updateResult = r;
  }), true);
  assert.strictEqual(updateResult, true);
  assert.deepStrictEqual(sent.slice(updateStart), [{ type: "contextMenu", items: [
    { id: "a", text: "A" },
    { id: "b", text: "Locale" },
    { id: "language", text: "French" },
    { id: "fallback", text: "English fallback" },
    { id: "bare", text: "bare" },
  ] }]);

  const doc = addToolbarDocument(windowStub);
  const pluginContent = doc.createElement("main");
  doc.body.appendChild(pluginContent);
  const smart = { type: "button", id: "zhineng", text: "<Smart Convert>",
    hint: "Validate Chinese typography automatically", lockInViewMode: true,
    icons: "resources/buttons/icon_zhineng.png" };
  const half = { type: "button", id: "banjiao", text: "Force Half-width", separator: true };
  const toolbarStart = sent.length;
  const toolbarClicks = [];
  let toolbarRegistration;
  Asc.plugin.init = function () {
    this.attachToolbarMenuClickEvent(smart.id, () => toolbarClicks.push("old"));
    this.attachToolbarMenuClickEvent(half.id, () => toolbarClicks.push("half"));
    toolbarRegistration = this.executeMethod("AddToolbarMenuItem", toolbarParams(this.guid, [smart, half]));
  };
  Asc.plugin.detachEvent("onContextMenuShow", hostMenuListener);
  deliver({ type: "init", data: "" });
  assert.strictEqual(await toolbarRegistration, true);
  const toolbarRoot = doc.body.children[1];
  const [toolbar, status] = toolbarRoot.children;
  const [button, secondButton] = toolbar.children;
  assert.deepStrictEqual(toolbar.attributes, { role: "toolbar", "aria-label": "Chinese Formatter" });
  assert.strictEqual(button.tagName, "button");
  assert.strictEqual(button.type, "button");
  assert.strictEqual(button.textContent, "<Smart Convert>");
  assert.strictEqual(button.title, smart.hint);
  assert.deepStrictEqual(toolbar.children.map((entry) => entry.tabIndex), [0, -1]);
  button.click(false);
  deliver({ type: "event", name: "onToolbarMenuClick", data: { id: smart.id } });
  assert.deepStrictEqual(toolbarClicks, [], "registration and synthetic clicks do not invoke the action");
  button.click();
  assert.deepStrictEqual(toolbarClicks, ["old"]);
  button.focus();
  let moved = false;
  toolbar.events.keydown({ target: button, key: "ArrowRight", preventDefault() { moved = true; } });
  assert.ok(moved);
  assert.strictEqual(doc.activeElement, secondButton);
  assert.deepStrictEqual(toolbar.children.map((entry) => entry.tabIndex), [-1, 0]);

  Asc.plugin.attachToolbarMenuClickEvent(smart.id, () => { throw new Error("private plugin error"); });
  button.focus();
  button.click(false);
  deliver({ type: "event", name: "onToolbarMenuClick", data: { id: smart.id } });
  assert.ok(!status?.textContent, "synthetic clicks and host events show no error");
  button.click();
  assert.strictEqual(status?.textContent, "<Smart Convert> could not complete.");
  assert.strictEqual(status.attributes.role, "status");
  assert.strictEqual(status.innerHTML, undefined, "the notice is set as plain text");
  assert.strictEqual(doc.activeElement, button);
  assert.strictEqual(doc.body.children[0], pluginContent, "notices preserve plugin DOM");
  button.click();
  assert.deepStrictEqual(toolbarRoot.children, [toolbar, status], "repeated failures reuse one notice");
  secondButton.click(false);
  assert.strictEqual(status.textContent, "<Smart Convert> could not complete.");
  secondButton.click();
  assert.strictEqual(status.textContent, "", "the next accepted action clears the notice");
  assert.deepStrictEqual(toolbarClicks, ["old", "half"]);
  secondButton.focus();

  Asc.plugin.attachToolbarMenuClickEvent(half.id, () => toolbarClicks.push("latest"));
  const localUpdate = toolbarParams("g", [{ ...half, text: "Updated" }]);
  let toolbarUpdate;
  assert.strictEqual(await Asc.plugin.executeMethod("UpdateToolbarMenuItem", localUpdate, (value) => {
    toolbarUpdate = value;
  }), true);
  assert.strictEqual(toolbarUpdate, true);
  assert.strictEqual(doc.body.children.length, 2);
  assert.strictEqual(doc.body.children[0], pluginContent, "toolbar updates preserve plugin DOM");
  const [updatedButton] = doc.body.children[1].children[0].children;
  assert.strictEqual(updatedButton.textContent, "Updated");
  assert.strictEqual(doc.activeElement, updatedButton);
  button.click();
  secondButton.click();
  updatedButton.click();
  assert.deepStrictEqual(toolbarClicks, ["old", "half", "latest"], "only current controls invoke current handlers");
  assert.strictEqual(status.textContent, "", "stale buttons show no error");
  for (const payload of [toolbarParams("different-guid", [half]),
    toolbarParams("g", [half, half]), toolbarParams("g", [half, { ...smart, type: "toggle" }]),
    toolbarParams("g", [{ ...half, items: [smart] }])]) {
    await assert.rejects(Asc.plugin.executeMethod("UpdateToolbarMenuItem", payload), /Unsupported toolbar/);
    assert.strictEqual(doc.body.children[1].children[0].children[0], updatedButton);
  }
  deliver({ type: "initialize", guid: "g", isViewMode: true });
  await Asc.plugin.executeMethod("UpdateToolbarMenuItem", toolbarParams("g", [smart, half]));
  const [lockedButton, unlockedButton] = doc.body.children[1].children[0].children;
  assert.strictEqual(lockedButton.disabled, true);
  assert.strictEqual(unlockedButton.disabled, false);
  lockedButton.click();
  assert.deepStrictEqual(toolbarClicks, ["old", "half", "latest"]);
  assert.strictEqual(doc.body.children[1].children[1].textContent, "", "disabled buttons show no error");
  windowStub.top = {};
  await assert.rejects(Asc.plugin.executeMethod("AddToolbarMenuItem", toolbarParams("g", [smart])),
    /inactive plugin page/);
  windowStub.top = windowStub;
  assert.strictEqual(sent.length, toolbarStart, "toolbar calls never cross the document protocol");

  // An external SDK can replace the object before the host handshake.
  const foreignSent = [];
  let dispatchForeign;
  const foreignWindow = { chrome: { webview: {
    postMessage(s) { foreignSent.push(JSON.parse(s)); },
    addEventListener(name, fn) { if (name === "message") dispatchForeign = fn; },
  } } };
  const foreignDoc = addToolbarDocument(foreignWindow);
  vm.runInNewContext(src, { window: foreignWindow });
  const hostPlugin = foreignWindow.Asc.plugin;
  const handlers = new Map();
  const clicks = new Map();
  const events = [];
  const commandResults = [];
  let nextCommand;
  const foreignAsc = foreignWindow.Asc;
  let sdkToolbar;
  let sdkClicks = 0;
  let toolbarDocumentMethod;
  const sdk = {
    tr(text) { return "Translated " + text; },
    attachEvent(name, fn) { handlers.set(name, fn); },
    onEvent(name, data) { handlers.get(name)?.(data); },
    attachContextMenuClickEvent(id, fn) { clicks.set(id, fn); },
    event_onContextMenuClick(id) { clicks.get(id)?.(id); },
    event_onContextMenuShow(info) { events.push(["direct show", info.type]); },
    onPluginInit(data) { events.push(["plugin init", data]); },
    init(data) {
      events.push(["init", data, this.guid, this.info.lang, this.tr("Leaf")]);
      this.attachToolbarMenuClickEvent(smart.id, function () {
        assert.strictEqual(this, sdk);
        sdkClicks++;
        toolbarDocumentMethod = this.executeMethod("PasteText", ["changed"]);
      });
      sdkToolbar = this.executeMethod("AddToolbarMenuItem", toolbarParams(this.guid, [smart]));
    },
    attachToolbarMenuClickEvent() { assert.fail("runtime must install local registration before init"); },
    event_onToolbarMenuClick() { sdkClicks++; },
    onCommandCallback(result) {
      commandResults.push([this, result]);
      if (result === "first match") {
        foreignAsc.scope.query = "next";
        nextCommand = this.callCommand(function () { return Asc.scope.query; }, true, false, null);
      }
      if (result === "handler throws") throw new Error("plugin handler failed");
    },
  };
  foreignWindow.Asc.plugin = sdk;
  sdk.attachEvent("onContextMenuShow", function (info) {
    events.push(["attached show", info.type]);
    sdk.executeMethod("AddContextMenuItem", [{ items: [{ id: "leaf", text: sdk.tr("Leaf") }] }]);
  });
  sdk.attachEvent("onContextMenuClick", function (info) { events.push(["attached click", info.id]); });
  sdk.attachContextMenuClickEvent("leaf", function (id) { events.push(["direct click", id]); });
  function deliverForeign(obj) { dispatchForeign({ data: JSON.stringify(obj) }); }

  deliverForeign({ type: "initialize", guid: "sdk-guid" });
  assert.strictEqual(foreignWindow.Asc.plugin, sdk);
  assert.strictEqual(foreignWindow.Asc.PluginWindow, undefined);
  for (const method of ["executeMethod", "callCommand", "executeCommand", "setContextMenuItems", "attachToolbarMenuClickEvent"]) {
    assert.strictEqual(sdk[method], hostPlugin[method], method);
  }
  deliverForeign({ type: "plugin_init", data: "setup" });
  deliverForeign({ type: "init", data: "ready" });
  deliverForeign({ type: "event", name: "onContextMenuClick", data: { id: "leaf" } });
  assert.deepStrictEqual(events, [
    ["plugin init", "setup"],
    ["init", "ready", "sdk-guid", "en-US", "Translated Leaf"],
    ["attached show", "Selection"],
    ["direct show", "Selection"],
    ["attached click", "leaf"],
    ["direct click", "leaf"],
  ]);
  assert.deepStrictEqual(foreignSent, [
    { type: "ready" },
    { type: "contextMenu", items: [{ id: "leaf", text: "Translated Leaf" }] },
  ]);
  assert.strictEqual(await sdkToolbar, true);
  deliverForeign({ type: "event", name: "onToolbarMenuClick", data: { id: smart.id } });
  assert.strictEqual(sdkClicks, 0);
  const foreignResult = sdk.executeMethod("GetSelectedText", []);
  const foreignRequest = foreignSent[foreignSent.length - 1];
  assert.deepStrictEqual(foreignRequest, { type: "executeMethod", name: "GetSelectedText", id: 1, args: [] });
  deliverForeign({ type: "method_result", id: foreignRequest.id, result: "selected" });
  assert.strictEqual(await foreignResult, "selected");
  assert.deepStrictEqual(commandResults, [], "method replies do not reach onCommandCallback");
  foreignDoc.body.children[0].children[0].children[0].click();
  assert.strictEqual(sdkClicks, 1);
  const toolbarRequest = foreignSent[foreignSent.length - 1];
  assert.deepStrictEqual(toolbarRequest, { type: "executeMethod", name: "PasteText", id: 2, args: ["changed"] });
  deliverForeign({ type: "method_result", id: toolbarRequest.id, error: "PermissionDenied" });
  await assert.rejects(toolbarDocumentMethod, /PermissionDenied/);

  foreignAsc.scope = { query: "first" };
  const firstCommand = sdk.callCommand(function () { return Asc.scope.query; }, false, false);
  const firstRequest = foreignSent[foreignSent.length - 1];
  assert.deepStrictEqual(JSON.parse(firstRequest.scope), { query: "first" });
  const firstReply = { type: "command_result", id: firstRequest.id, result: "first match" };
  deliverForeign(firstReply);
  deliverForeign(firstReply);
  assert.strictEqual(await firstCommand, "first match");
  assert.deepStrictEqual(commandResults, [[sdk, "first match"]]);
  const nextRequest = foreignSent[foreignSent.length - 1];
  assert.notStrictEqual(nextRequest.id, firstRequest.id);
  assert.deepStrictEqual(JSON.parse(nextRequest.scope), { query: "next" });
  deliverForeign({ type: "command_result", id: nextRequest.id, result: "next match" });
  assert.strictEqual(await nextCommand, "next match");
  assert.strictEqual(foreignSent[foreignSent.length - 1].type, "close");

  const rejectedCommand = sdk.callCommand("denied", true);
  const rejectedRequest = foreignSent[foreignSent.length - 1];
  assert.strictEqual(rejectedRequest.recalc, true, "omitting isCalc enables recalculation");
  deliverForeign({ type: "command_result", id: rejectedRequest.id, error: "denied" });
  await assert.rejects(rejectedCommand, /denied/);
  assert.strictEqual(foreignSent[foreignSent.length - 1], rejectedRequest, "rejected command does not close");

  let explicitResult;
  const explicitCommand = sdk.callCommand("explicit", false, false, function (result) { explicitResult = result; });
  deliverForeign({ type: "command_result", id: foreignSent[foreignSent.length - 1].id, result: 3 });
  assert.strictEqual(await explicitCommand, 3);
  assert.strictEqual(explicitResult, 3);

  const throwingHandlerCommand = sdk.callCommand("throwing handler", false);
  foreignAsc.plugin = { onCommandCallback(result) { commandResults.push([this, result]); } };
  deliverForeign({ type: "command_result", id: foreignSent[foreignSent.length - 1].id, result: "handler throws" });
  assert.strictEqual(await throwingHandlerCommand, "handler throws");
  await new Promise((r) => setTimeout(r, 0));
  assert.deepStrictEqual(commandResults, [[sdk, "first match"], [sdk, "next match"], [sdk, "handler throws"]]);

  await checkPluginModal();

  // Asc.plugin.executeCommand("command", script): the ONLYOFFICE "command" channel (easybib/pixabay).
  // The page must send {type:"command", script, scope} and deliver the result to the callback; "close"
  // must still send {type:"close"} and NOT emit a command message.
  {
    const cmdSent = [];
    let dispatchCmd;
    const cmdWindow = { chrome: { webview: {
      postMessage(s) { cmdSent.push(JSON.parse(s)); },
      addEventListener(name, fn) { if (name === "message") dispatchCmd = fn; },
    } } };
    vm.runInNewContext(src, { window: cmdWindow });
    const plugin = cmdWindow.Asc.plugin;
    plugin.onCallCommandCallback = null;
    plugin.info = {};
    const before = cmdSent.length;
    let cbResult;
    const promise = plugin.executeCommand("command", "var oDocument = Api.GetDocument();", function (r) { cbResult = r; });
    const req = cmdSent[cmdSent.length - 1];
    assert.strictEqual(cmdSent.length, before + 1, "one command message per executeCommand('command')");
    assert.strictEqual(req.type, "command", "message type is 'command'");
    assert.strictEqual(req.script, "var oDocument = Api.GetDocument();", "script is forwarded verbatim");
    assert.deepStrictEqual(JSON.parse(req.scope), {}, "scope defaults to {}");
    dispatchCmd({ data: JSON.stringify({ type: "command_result", id: req.id, result: "ok" }) });
    assert.strictEqual(await promise, "ok", "executeCommand('command') resolves with the result");
    assert.strictEqual(cbResult, "ok", "the callback receives the result");

    // onCallCommandCallback is the legacy sink when no callback is given.
    let legacyResult;
    plugin.onCallCommandCallback = function (r) { legacyResult = r; };
    const legacyPromise = plugin.executeCommand("command", "1+1");
    const legacyReq = cmdSent[cmdSent.length - 1];
    dispatchCmd({ data: JSON.stringify({ type: "command_result", id: legacyReq.id, result: 2 }) });
    await legacyPromise;
    assert.strictEqual(legacyResult, 2, "onCallCommandCallback receives the result");

    // "close" still emits a close message, never a command message.
    const closeBefore = cmdSent.length;
    plugin.executeCommand("close", "");
    assert.strictEqual(cmdSent[cmdSent.length - 1].type, "close", "close still sends {type:'close'}");
    assert.strictEqual(cmdSent.length, closeBefore + 1, "close emits exactly one message");
    assert.ok(!cmdSent.slice(closeBefore).some((m) => m.type === "command"), "close never sends a command");

    // "close" with a script runs it first (ONLYOFFICE sends type="close" AND data=script), then
    // closes. num2word/fixer/symboltable build their entire edit into this script.
    const scriptBefore = cmdSent.length;
    let closeResult;
    const closeWithScript = plugin.executeCommand("close", "oSheet.GetRangeByNumber(1, 2).SetValue('x');",
      function (r) { closeResult = r; });
    assert.strictEqual(cmdSent.length, scriptBefore + 1, "close with a script sends the command first");
    const scriptReq = cmdSent[cmdSent.length - 1];
    assert.strictEqual(scriptReq.type, "command", "close script uses the command channel");
    assert.strictEqual(scriptReq.script, "oSheet.GetRangeByNumber(1, 2).SetValue('x');",
      "close script is forwarded verbatim");
    assert.deepStrictEqual(JSON.parse(scriptReq.scope), {}, "close script scope defaults to {}");
    assert.ok(!cmdSent.slice(scriptBefore).some((m) => m.type === "close"),
      "the panel must stay open until the edit settles");
    dispatchCmd({ data: JSON.stringify({ type: "command_result", id: scriptReq.id, result: "done" }) });
    assert.strictEqual(await closeWithScript, "done", "close resolves with the edit result");
    await new Promise((r) => setTimeout(r, 0));
    assert.strictEqual(closeResult, "done", "the close callback receives the result");
    assert.strictEqual(cmdSent[cmdSent.length - 1].type, "close",
      "close is sent after the script settles");

    // A FAILED close script still closes the panel (upstream behaviour) and must not reject
    // unhandled: the rejection is observed here so a missing failure handler fails the gate.
    const failedBefore = cmdSent.length;
    let failureCallback;
    const failedClose = plugin.executeCommand("close", "notAFunction();", function (r) { failureCallback = r; });
    const failedReq = cmdSent[cmdSent.length - 1];
    assert.strictEqual(failedReq.type, "command", "a failing close script still uses the command channel");
    dispatchCmd({ data: JSON.stringify({ type: "command_result", id: failedReq.id, error: "script failed" }) });
    await assert.rejects(failedClose, /script failed/, "the close promise surfaces the script error");
    await new Promise((r) => setTimeout(r, 0));
    assert.strictEqual(cmdSent.length, failedBefore + 2,
      "a failed close script still produces exactly one command and one close");
    assert.strictEqual(cmdSent[cmdSent.length - 1].type, "close", "the panel closes after a failed script");
    assert.strictEqual(failureCallback, undefined, "a failed close script calls the callback with undefined");
  }

  console.log("test_runtime: PASS");
})().catch(function (e) {
  console.error("test_runtime: FAIL", e && e.message);
  process.exit(1);
});
