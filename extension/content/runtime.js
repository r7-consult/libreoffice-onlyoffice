/*
 * Plugin Host runtime. Injected into every plugin page before its own scripts.
 * Provides the ONLYOFFICE-compatible Asc.plugin surface on top of the host message protocol.
 *
 * ONLYOFFICE-compatible surface (what existing plugins call):
 *   Asc.plugin.init(data)                                  -- called once with the init data
 *   Asc.plugin.executeMethod(name, params, callback)       -- callback(result); also returns a Promise
 *   Asc.plugin.callCommand(func, isClose, isCalc, callback)-- func runs in the host engine; Asc.scope is copied
 *   Asc.scope                                              -- plain data passed to callCommand
 *   Asc.plugin.attachEvent(name, fn) / Asc.plugin.event_<name> = fn
 *   Asc.plugin.attachEditorEvent(name, fn)                 -- editor-side event (selection, etc.)
 *   Asc.plugin.executeMethod("AddContextMenuItem", [{items:[{id, text, items?}]}])
 *   Asc.plugin.attachContextMenuClickEvent(id, fn)
 *   Asc.plugin.executeMethod("AddToolbarMenuItem" / "UpdateToolbarMenuItem", [{guid, tabs}])
 *   Asc.plugin.attachToolbarMenuClickEvent(id, fn)
 *   Asc.plugin.executeCommand("close"|"command", ...) / Asc.plugin.button(id)
 *
 * Host -> page: initialize, plugin_init, init, method_result, command_result, event
 * Page -> host: ready, executeMethod, callCommand {source, scope}, command {script, scope}, contextMenu
 *               {items}, close, resize, attachEditorEvent {name}
 *
 * Limitation: context menu items are a static cache in the host (the menu must open within 300 ms,
 * no round trip to the page). onContextMenuShow is raised once after init so plugins that add items
 * "on show" fill the cache; per-selection dynamic items are not supported.
 *
 * Plain JavaScript, no dependencies. Written from the public description of the ONLYOFFICE plugin API;
 * no code copied from AGPL-licensed sources.
 */
(function () {
  "use strict";

  var pending = {};
  var nextId = 1;
  var listeners = {};
  var menuClickHandlers = {};
  var toolbarHandlers = new WeakMap();
  var activePlugin;
  var activeGuid;
  var toolbar;
  var toolbarOpener;
  var activeModal;
  var defaultLang = "en-US";

  function send(message) {
    try {
      // Defense in depth: the host injects this shim into the top frame only. A subframe that
      // still receives a bridge must not answer for the plugin session.
      if (window.top && window.top !== window) return;
      if (window.chrome && window.chrome.webview) {
        window.chrome.webview.postMessage(JSON.stringify(message));
      }
    } catch (e) {
      /* host unavailable; nothing to do */
    }
  }

  function request(kind, payload, callback) {
    var promise = new Promise(function (resolve, reject) {
      var id = nextId++;
      // `name` is kept per request: legacy plugins read Asc.plugin.info.methodName inside
      // onMethodReturn, and with more than one request in flight a single global field would
      // report whichever request was sent last.
      pending[id] = { resolve: resolve, reject: reject, name: payload && payload.name, legacy: typeof callback !== "function" };
      var msg = Object.assign({ type: kind, id: id }, payload);
      send(msg);
    });
    if (typeof callback === "function") {
      // ONLYOFFICE style: callback(result); errors give undefined and must not reject unhandled.
      promise.then(function (r) { callback(r); }, function () { callback(undefined); });
    }
    return promise;
  }

  function fireEvent(name, data) {
    var plugin = Asc.plugin;
    var direct = plugin["event_" + name];
    if (plugin !== hostPlugin) {
      // SDK-attached listeners and direct event handlers use separate entry points.
      if (typeof plugin.onEvent === "function") {
        try { plugin.onEvent(name, data); } catch (e) { /* plugin error */ }
      }
      if (typeof direct === "function") {
        try {
          if (name !== "onContextMenuClick") direct.call(plugin, data);
          else if (data && data.id !== undefined) direct.call(plugin, String(data.id));
        } catch (e) { /* plugin error */ }
      }
      return;
    }
    var list = (listeners[name] || []).slice();
    if (typeof direct === "function") list.push(direct);
    for (var i = 0; i < list.length; i++) {
      try {
        list[i](data);
      } catch (e) {
        /* one failing listener must not stop the others */
      }
    }
  }

  function menuLabel(item, lang) {
    var label = item.text;
    if (label && typeof label === "object") {
      var locales = [lang, lang.split("-")[0], defaultLang, "en"];
      for (var i = 0; i < locales.length; i++) {
        var text = label[locales[i]];
        if (typeof text === "string" && text) return text;
      }
      return String(item.id);
    }
    return String(label || item.id);
  }

  // Flattens ONLYOFFICE menu items (with nested items) into the host's [{id, text}].
  function flattenMenu(items, out, lang) {
    for (var i = 0; i < (items || []).length; i++) {
      var it = items[i];
      if (!it) continue;
      if (it.items && it.items.length) flattenMenu(it.items, out, lang);
      else if (it.id !== undefined) out.push({ id: String(it.id), text: menuLabel(it, lang) });
    }
    return out;
  }

  function toolbarTabs(params) {
    if (!Array.isArray(params) || params.length !== 1) return;
    var config = params[0];
    if (!config || !activeGuid || config.guid !== activeGuid || !Array.isArray(config.tabs)) return;
    var ids = new Set();
    var buttonFields = ["id", "type", "text", "hint", "lockInViewMode", "icons", "separator"];
    // slim: render flat action buttons with text and hints. Icons and separators
    // are presentation only. Other control types need their own behavior first.
    for (var tab of config.tabs) {
      if (!tab || typeof tab.text !== "string" || !tab.text.trim() || !Array.isArray(tab.items)) return;
      for (var item of tab.items) {
        if (!item || item.type !== "button" || typeof item.id !== "string" || !item.id ||
            typeof item.text !== "string" || !item.text.trim() || ids.has(item.id) ||
            Object.keys(item).some(function (key) {
              return buttonFields.indexOf(key) < 0;
            }) ||
            (item.hint !== undefined && typeof item.hint !== "string") ||
            (item.lockInViewMode !== undefined && typeof item.lockInViewMode !== "boolean")) return;
        ids.add(item.id);
      }
    }
    return config.tabs;
  }

  function wireToolbarKeys(bar, buttons) {
    var enabled = buttons.filter(function (button) { return !button.disabled; });
    enabled.forEach(function (button, index) { button.tabIndex = index ? -1 : 0; });
    bar.addEventListener("focusin", function (event) {
      if (enabled.indexOf(event.target) < 0) return;
      enabled.forEach(function (button) { button.tabIndex = button === event.target ? 0 : -1; });
    });
    bar.addEventListener("keydown", function (event) {
      var index = enabled.indexOf(event.target);
      if (index < 0) return;
      var last = enabled.length - 1;
      if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
        var rtl = window.getComputedStyle(bar).direction === "rtl";
        var step = (event.key === "ArrowRight") !== rtl ? 1 : -1;
        index = (index + step + enabled.length) % enabled.length;
      } else if (event.key === "Home") index = 0;
      else if (event.key === "End") index = last;
      else return;
      event.preventDefault();
      enabled[index].focus();
    });
  }

  function isCurrentOpener(opener) {
    return opener && window === window.top && opener.plugin === activePlugin &&
      window.Asc === Asc && opener.plugin === Asc.plugin && opener.guid === activeGuid &&
      toolbar === opener.root && opener.root.isConnected && opener.root.contains(opener.button);
  }

  function modalHandler() {
    var handler = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.pluginModal;
    return window === window.top && handler && typeof handler.postMessage === "function" ? handler : null;
  }

  function modalTarget(options) {
    var optionFields = ["url", "description", "isModal", "isVisual", "size", "EditorsSupport", "buttons"];
    if (!options || typeof options.isModal !== "boolean" || options.isVisual !== true ||
        Object.keys(options).some(function (key) { return !optionFields.includes(key); }) ||
        !Array.isArray(options.buttons) || options.buttons.length < 1 || options.buttons.length > 2) {
      throw new Error("Unsupported modal options");
    }
    var title = options.description;
    var encoder = new TextEncoder();
    if (typeof title !== "string" || !title.trim() || /\u0000/.test(title) ||
        encoder.encode(title).length > 160) {
      throw new Error("Unsupported modal title or button");
    }
    // Upstream sends [{text, primary}, ...]; ONLYOFFICE delivers button id 0 for the primary
    // (Confirm/Apply) and 1 for Cancel. Keep a single button as id 0, and map the second
    // button to id 1 so upstream `id === 0` / `id === 1` handlers can tell them apart.
    var buttons = options.buttons.map(function (button, index) {
      var label = button && button.text;
      if (typeof label !== "string" || !label.trim() || /\u0000/.test(label) ||
          encoder.encode(label).length > 160 ||
          Object.keys(button).some(function (key) { return key !== "text" && key !== "primary"; }) ||
          (button.primary !== undefined && typeof button.primary !== "boolean")) {
        throw new Error("Unsupported modal title or button");
      }
      return { text: label, primary: button.primary === true && index === 0 };
    });
    var size;
    if (options.size !== undefined) {
      if (!Array.isArray(options.size) || options.size.length !== 2 ||
          options.size.some(function (n) { return !Number.isInteger(n) || n < 100 || n > 4000; })) {
        throw new Error("Unsupported modal size");
      }
      size = [options.size[0], options.size[1]];
    }
    var address = options.url;
    if (typeof address !== "string" || !address || /[%\\?#\s\u0000-\u001f]/.test(address) ||
        /(?:^|\/)\.{1,2}(?:\/|$)/.test(address)) {
      throw new Error("Unsupported modal URL");
    }
    var parent = new URL(window.location.href);
    var target = new URL(address, parent);
    if (parent.protocol !== "pluginhost:" || !parent.hostname || target.protocol !== parent.protocol ||
        target.hostname !== parent.hostname || target.username || target.password || target.port || target.href.length > 2048 ||
        !/^\/[A-Za-z0-9_./-]+\.html$/i.test(target.pathname)) {
      throw new Error("Unsupported modal URL");
    }
    return { url: target.href, title: title, buttons: buttons, isModal: options.isModal, size: size };
  }

  // One-shot handles for one native local HTML dialog. The dialog can be modal (the Settings form)
  // or non-modal (the Smart Convert report). Parent->child commands ride the modal message channel;
  // child->parent events arrive as "event" messages whose name is the upstream attachEvent name.
  function PluginWindow() {
    var instance = this;
    var id = nextId++;
    var shown = false;
    var events = {};
    Object.defineProperty(instance, "id", { value: id });
    instance.show = function (options) {
      var opener = toolbarOpener;
      var handler = modalHandler();
      if (!handler || shown || activeModal || !isCurrentOpener(opener) || opener.button.disabled) {
        throw new Error("Modal requires a current toolbar action and no open dialog");
      }
      var target = modalTarget(options);
      if (shown || activeModal || toolbarOpener !== opener || !isCurrentOpener(opener) || opener.button.disabled) {
        throw new Error("Toolbar action changed");
      }
      // isModal records whether this dialog is a modal form (one-shot) or a non-modal report window
      // that keeps its handle through the button round-trip. buttonDelivered/closed drive teardown.
      activeModal = { instance: instance, opener: opener, isModal: options.isModal === true,
                      buttonDelivered: false, closed: false };
      try {
        handler.postMessage(JSON.stringify(Object.assign({ action: "show", id: id }, target)));
        shown = true;
      } catch (e) {
        activeModal = undefined;
        throw e;
      }
    };
    instance.attachEvent = function (name, handler) {
      if (typeof name !== "string" || !name || typeof handler !== "function") {
        throw new TypeError("attachEvent: expected (name, handler)");
      }
      (events[name] = events[name] || []).push(handler);
    };
    // Parent -> child: the host forwards this to the dialog page as a plugin_init-style event.
    instance.command = function (name, data) {
      var modal = activeModal;
      if (!modal || modal.instance !== instance || shown !== true) return;
      var handler = modalHandler();
      if (!handler) throw new Error("Modal host unavailable");
      handler.postMessage(JSON.stringify({ action: "command", id: id, name: String(name), data: data }));
    };
    instance._event = function (name, data) {
      var list = (events[name] || []).slice();
      for (var i = 0; i < list.length; i++) {
        try {
          list[i](data);
        } catch (e) {
          /* one failing listener must not stop the others */
        }
      }
    };
    instance.close = function () {
      var modal = activeModal;
      if (!modal || modal.instance !== instance || modal.closing) return;
      var handler = modalHandler();
      if (!handler) throw new Error("Modal host unavailable");
      modal.closing = true;
      try {
        handler.postMessage(JSON.stringify({ action: "close", id: id }));
      } catch (e) {
        modal.closing = false;
        throw e;
      }
    };
  }

  function finishModal(message) {
    var modal = activeModal;
    var failed = message.type === "modalError";
    if (!modal || message.id !== modal.instance.id) {
      return;
    }
    if (!failed && message.button !== 0 && message.button !== 1 && message.button !== -1) {
      return;
    }
    // A non-modal report window survives its button press: upstream answers with
    // command("onReportWindowClosed"), applies the result and then close()s the dialog. That command
    // and the child message it produces must still reach this handle, so keep the slot until the
    // host reports the dialog gone (-1: Cancel, Escape, close box). Modal dialogs keep the old
    // tear-down-on-button behaviour.
    if (!failed && !modal.isModal && message.button !== -1) {
      var openerRef = modal.opener;
      var pluginRef = openerRef.plugin;
      modal.buttonDelivered = true;
      try {
        if (pluginRef === activePlugin && window.Asc === Asc && pluginRef === Asc.plugin &&
            openerRef.guid === activeGuid && typeof pluginRef.button === "function") {
          pluginRef.button(message.button, message.id);
        }
      } finally {
        if (isCurrentOpener(openerRef) && !openerRef.button.disabled) openerRef.button.focus();
      }
      return;
    }
    activeModal = undefined; // The plugin button callback can call close() on this handle again.
    var opener = modal.opener;
    var plugin = opener.plugin;
    try {
      if (failed) {
        if (isCurrentOpener(opener)) opener.status.textContent = opener.label + " could not complete.";
      } else if (plugin === activePlugin && window.Asc === Asc && plugin === Asc.plugin &&
                 opener.guid === activeGuid && typeof plugin.button === "function") {
        // -1 is the host's Cancel/Escape; upstream only ever sees 0 (primary) or 1 (cancel).
        message.button = message.button === -1 ? 1 : message.button;
        plugin.button(message.button, message.id);
      }
    } finally {
      if (isCurrentOpener(opener) && !opener.button.disabled) opener.button.focus();
    }
  }

  // Child page -> parent handle. The dialog page's shim posts {type:"event", name, data}; only the
  // active dialog may deliver it, and an unknown name is dropped, matching ONLYOFFICE's no-op.
  function dispatchModalEvent(message) {
    var modal = activeModal;
    if (!modal || message.id !== modal.instance.id) return;
    modal.instance._event(String(message.event), message.data);
  }

  function renderToolbar(plugin, tabs) {
    var doc = window.document;
    if (window !== window.top || !doc || !doc.body) return false;
    var root = doc.createElement("div");
    var status = doc.createElement("div");
    status.setAttribute("role", "status");
    var focusedId = toolbar && toolbar.contains(doc.activeElement) && doc.activeElement.dataset.toolbarItem;
    var nextFocus;
    for (var tab of tabs) {
      if (!tab.items.length) continue;
      var bar = doc.createElement("div");
      bar.setAttribute("role", "toolbar");
      bar.setAttribute("aria-label", tab.text);
      bar.style.display = "flex";
      bar.style.flexWrap = "wrap";
      bar.style.gap = "0.5rem";
      var buttons = tab.items.map(function (item) {
        var id = item.id;
        var label = item.text;
        var button = doc.createElement("button");
        button.type = "button";
        button.style.minHeight = "24px";
        button.style.minWidth = "24px";
        button.dataset.toolbarItem = id;
        button.textContent = label;
        if (item.hint) button.title = item.hint;
        var locked = item.lockInViewMode;
        function disabledInView() {
          var info = plugin.info || {};
          return !!locked && (info.isViewMode === true || info.readOnly === true);
        }
        button.disabled = disabledInView();
        if (!button.disabled && id === focusedId) nextFocus = button;
        button.addEventListener("click", function (event) {
          if (!event.isTrusted || toolbar !== root || !root.isConnected || !root.contains(button) ||
              plugin !== Asc.plugin || button.disabled || disabledInView()) return;
          status.textContent = "";
          var handlers = toolbarHandlers.get(plugin);
          var handler = handlers && handlers.get(id);
          if (handler) {
            var previousOpener = toolbarOpener;
            toolbarOpener = { plugin: plugin, guid: activeGuid, root: root, button: button, status: status, label: label };
            try {
              handler.call(plugin);
            } catch (e) {
              // A synchronously failing action must not leave a usable opener behind.
              toolbarOpener = previousOpener;
              if (toolbar === root && root.isConnected && plugin === Asc.plugin) {
                status.textContent = label + " could not complete.";
              }
            }
          }
        });
        bar.appendChild(button);
        return button;
      });
      wireToolbarKeys(bar, buttons);
      root.appendChild(bar);
    }
    // Keep an empty live region mounted so assistive technology can announce changes.
    root.appendChild(status);
    if (toolbar) toolbar.remove();
    toolbar = root;
    doc.body.appendChild(root);
    if (nextFocus) nextFocus.focus();
    return true;
  }

  function dispatch(message) {
    if (!message || typeof message !== "object") {
      return;
    }
    switch (message.type) {
      case "initialize":
        if (modalHandler()) Asc = window.Asc;
        if (typeof message.lang !== "string" || !message.lang) message.lang = defaultLang;
        if (toolbar && (activePlugin !== Asc.plugin || activeGuid !== message.guid)) {
          toolbar.remove();
          toolbar = undefined;
        }
        activePlugin = Asc.plugin;
        activeGuid = message.guid;
        if (Asc.plugin !== hostPlugin) {
          Asc.plugin.executeMethod = hostPlugin.executeMethod;
          Asc.plugin.callCommand = hostPlugin.callCommand;
          Asc.plugin.executeCommand = hostPlugin.executeCommand;
          Asc.plugin.setContextMenuItems = hostPlugin.setContextMenuItems;
          Asc.plugin.attachToolbarMenuClickEvent = hostPlugin.attachToolbarMenuClickEvent;
        }
        Asc.plugin.info = message;
        Asc.plugin.guid = message.guid;
        if (activeGuid && modalHandler()) window.Asc.PluginWindow = PluginWindow;
        break;
      case "modalClosed":
      case "modalError":
        finishModal(message);
        break;
      case "modalEvent":
        dispatchModalEvent(message);
        break;
      case "plugin_init":
        Asc.plugin.onPluginInit && Asc.plugin.onPluginInit(message.data);
        break;
      case "init":
        Asc.plugin.init && Asc.plugin.init(message.data);
        Asc.plugin.onInit && Asc.plugin.onInit(message.data);
        fireEvent("onContextMenuShow", { type: "Selection" });
        break;
      case "method_result":
      case "command_result": {
        var p = pending[message.id];
        if (!p) {
          return;
        }
        delete pending[message.id];
        if (message.error) {
          p.reject(new Error(message.error));
        } else {
          p.resolve(message.result);
        }
        // ONLYOFFICE executeMethod without a callback reports through
        // Asc.plugin.onMethodReturn, with info.methodName naming THIS call. Several pinned
        // plugins (content-control tags/navigation) render only from that hook.
        if (message.type === "method_result" && p.legacy && p.name
            && typeof Asc.plugin.onMethodReturn === "function") {
          try {
            Asc.plugin.info = Asc.plugin.info || {};
            Asc.plugin.info.methodName = p.name;
            Asc.plugin.onMethodReturn(message.error ? undefined : message.result);
          } catch (e) { /* plugin error */ }
        }
        break;
      }
      case "event":
        if (message.name === "onToolbarMenuClick") break; // Toolbar clicks are page-local.
        if (Asc.plugin === hostPlugin && message.name === "onContextMenuClick" && message.data) {
          var h = menuClickHandlers[message.data.id];
          if (h) {
            try { h(message.data); } catch (e) { /* plugin error */ }
          }
        }
        fireEvent(message.name, message.data);
        break;
      default:
        break;
    }
  }

  var Asc = (window.Asc = window.Asc || {});
  var hostPlugin = (Asc.plugin = Asc.plugin || {});
  Asc.scope = Asc.scope || {};
  Asc.plugin.tr = Asc.plugin.tr || function (text) { return text; };

  Asc.plugin.executeMethod = function (name, params, callback) {
    if (name === "AddToolbarMenuItem" || name === "UpdateToolbarMenuItem") {
      var tabs = Asc.plugin === activePlugin && toolbarTabs(params);
      if (tabs && renderToolbar(activePlugin, tabs)) {
        var registered = Promise.resolve(true);
        if (typeof callback === "function") registered.then(callback);
        return registered;
      }
      var error = Promise.reject(new Error("Unsupported toolbar payload or inactive plugin page"));
      error.catch(function () { if (typeof callback === "function") callback(undefined); });
      return error;
    }
    if (name === "AddContextMenuItem" || name === "UpdateContextMenuItem") {
      // Both methods send the full replacement list to the host cache.
      var arg = (params || [])[0] || {};
      var lang = (Asc.plugin.info || {}).lang || defaultLang;
      Asc.plugin.setContextMenuItems(flattenMenu(arg.items, [], lang));
      var done = Promise.resolve(true);
      if (typeof callback === "function") done.then(callback);
      return done;
    }
    if (name === "CloseWindow") {
      Asc.plugin.executeCommand("close");
      var closed = Promise.resolve(true);
      if (typeof callback === "function") closed.then(callback);
      return closed;
    }
    return request("executeMethod", { name: name, args: params || [] }, callback);
  };

  Asc.plugin.callCommand = function (fn, isClose, isCalc, callback) {
    var plugin = this || Asc.plugin;
    var legacyCallback = typeof callback === "function" ? null : plugin.onCommandCallback;
    // The command is sent as source text and evaluated by the host's CommandEngine.
    var source = typeof fn === "function" ? "(" + fn.toString() + ")()" : String(fn);
    var scope;
    try {
      scope = JSON.stringify(Asc.scope || {});
    } catch (e) {
      scope = "{}"; // non-serialisable scope: same as ONLYOFFICE, functions are dropped
    }
    var p = request("callCommand", { source: source, scope: scope, recalc: isCalc !== false }, callback);
    if (typeof legacyCallback === "function") {
      p.then(function (result) { return legacyCallback.call(plugin, result); }).catch(function () {});
    }
    if (isClose) {
      p.then(function () { Asc.plugin.executeCommand("close", ""); }, function () {});
    }
    return p;
  };

  // Host-level API (also used by AddContextMenuItem). items: [{id, text}].
  Asc.plugin.setContextMenuItems = function (items) {
    send({ type: "contextMenu", items: items || [] });
  };

  Asc.plugin.attachContextMenuClickEvent = function (id, handler) {
    menuClickHandlers[String(id)] = handler;
  };

  Asc.plugin.attachToolbarMenuClickEvent = function (id, handler) {
    var handlers = toolbarHandlers.get(this);
    if (!handlers) toolbarHandlers.set(this, (handlers = new Map()));
    if (typeof handler === "function") handlers.set(String(id), handler);
    else handlers.delete(String(id));
  };

  Asc.plugin.executeCommand = function (command, data, callback) {
    if (command === "close") {
      // ONLYOFFICE sends info.type="close" AND info.data=script; the editor runs the script, then closes
      // (plugin_base_api.js:402-421). num2word/fixer/symboltable build their entire edit into a close script.
      // With no script, close immediately as before. With a script, run it first on the SAME command channel
      // (CommandEngine, statement mode, one Undo) and close only after it settles, so the edit is committed.
      var script = data == null ? "" : String(data);
      if (script === "") {
        send({ type: "close" });
        if (typeof callback === "function") callback();
        return;
      }
      var closeScope;
      try { closeScope = JSON.stringify(Asc.scope || {}); }
      catch (e) { closeScope = "{}"; }
      var legacyClose = Asc.plugin.onCallCommandCallback;
      var p = request("command", { script: script, scope: closeScope }, callback);
      if (typeof callback !== "function" && typeof legacyClose === "function") {
        p.then(function (result) { return legacyClose.call(Asc.plugin, result); }).catch(function () {});
      }
      p.then(function () { send({ type: "close" }); }, function () { send({ type: "close" }); });
      return p;
    }
    // ONLYOFFICE "command": execute a Document Builder script and keep the window open
    // (plugin_base_api.js:402-421). easybib/pixabay build a raw script string and send it here. It runs in
    // the host's Api-bearing engine as one Undo command; the result is delivered to the callback (or
    // onCallCommandCallback). Any unsupported type is a no-op rather than a silent hang.
    if (command === "command") {
      var scope;
      try { scope = JSON.stringify(Asc.scope || {}); }
      catch (e) { scope = "{}"; }
      var p = request("command", { script: String(data == null ? "" : data), scope: scope }, callback);
      var legacy = Asc.plugin.onCallCommandCallback;
      if (typeof callback !== "function" && typeof legacy === "function") {
        p.then(function (result) { return legacy.call(Asc.plugin, result); }).catch(function () {});
      }
      return p;
    }
  };

  Asc.plugin.attachEvent = function (name, handler) {
    (listeners[name] = listeners[name] || []).push(handler);
  };

  // Editor-side events (onTargetPositionChanged, onSelectionChanged, ...) are requested from the host,
  // which owns the LibreOffice selection. Register through the same `listeners` table attachEvent uses so
  // there is ONE dispatch source; fireEvent() must not also deliver Asc.plugin["event_"+name], or a
  // handler set both ways (as the SDK does) would run twice per event.
  Asc.plugin.attachEditorEvent = function (name, handler) {
    if (typeof name !== "string" || !name) throw new TypeError("attachEditorEvent: expected (name, handler)");
    if (typeof handler === "function") {
      (listeners[name] = listeners[name] || []).push(handler);
    }
    // Tell the host to start delivering this event (it wires the matching UNO listener on first use).
    send({ type: "attachEditorEvent", name: name });
  };

  Asc.plugin.detachEvent = function (name, handler) {
    var list = listeners[name] || [];
    listeners[name] = list.filter(function (h) {
      return h !== handler;
    });
    // The SDK also exposes the handler as event_<name>; clearing it keeps detach honest.
    if (Asc.plugin["event_" + name] === handler) delete Asc.plugin["event_" + name];
  };

  if (window.chrome && window.chrome.webview) {
    window.chrome.webview.addEventListener("message", function (ev) {
      try {
        dispatch(typeof ev.data === "string" ? JSON.parse(ev.data) : ev.data);
      } catch (e) {
        /* malformed host message: ignore */
      }
    });
  }

  send({ type: "ready" });
})();
