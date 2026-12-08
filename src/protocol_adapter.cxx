#include "protocol_adapter.hxx"

#include "command_engine.hxx"
#include "context_menu.hxx"
#include "document_bridge.hxx"
#include "host_service.hxx"
#include "json_mini.hxx"
#include "log.hxx"
#include "paths.hxx"
#include "plugin_config.hxx"
#include "selection_listener.hxx"

#include <cstdlib>
#include <map>
#include <stdexcept>
#include <utility>
#include <vector>

#include <com/sun/star/sheet/XSpreadsheetDocument.hpp>

namespace pluginhost
{
namespace
{
// Upstream plugins read window.Asc.plugin.info.editorType to choose the document-specific path
// (the Chinese Formatter splits Calc text on tabs but Writer text only on newlines). ONLYOFFICE
// uses "cell" for spreadsheets; everything else here is a text document.
std::string editorTypeFor(const css::uno::Reference<css::frame::XModel>& model)
{
    if (model.is() && css::uno::Reference<css::sheet::XSpreadsheetDocument>(model, css::uno::UNO_QUERY).is())
        return "cell";
    return "word";
}
}

ProtocolAdapter& ProtocolAdapter::instance()
{
    static ProtocolAdapter s;
    return s;
}

std::string ProtocolAdapter::runtimeScriptPath()
{
    const std::string dir = moduleDirectory();
    return dir.empty() ? std::string() : pathJoin(dir, "content/runtime.js");
}

namespace
{
// config.json is read once per plugin per process (it was read from disk on every message).
// A changed package needs a LibreOffice restart; fine for the prototype.
const PluginConfig* configOf(const std::string& pluginId)
{
    static std::map<std::string, std::pair<bool, PluginConfig>> cache;
    auto it = cache.find(pluginId);
    if (it == cache.end())
    {
        PluginConfig cfg;
        std::string err;
        const bool ok = loadPluginConfig(pathJoin(pluginsRoot(), pluginId), cfg, err);
        if (!ok)
            logEvent("protocol", "config_error", pluginId + "|" + err);
        it = cache.emplace(pluginId, std::make_pair(ok, cfg)).first;
    }
    return it->second.first ? &it->second.second : nullptr;
}

bool hasPermission(const std::string& pluginId, const std::string& permission)
{
    if (permission != "document.read" && permission != "document.edit" && permission != "menu")
        return false;
    const PluginConfig* cfg = configOf(pluginId);
    if (!cfg)
        return false;
    if (!cfg->permissionsDeclared)
        return permission == "document.read" || permission == "document.edit" || permission == "menu";
    for (const std::string& p : cfg->permissions)
        if (p == permission)
            return true;
    return false;
}

// Only reviewed NON-MUTATING document methods may run under a read-only grant: pure reads (Get*,
// CanUndo/CanRedo). Anything that can change the document - PasteText, ReplaceCurrentWord, Undo/Redo,
// and every method not listed here (default-deny) - needs document.edit.
//
// SelectContentControl / MoveCursorToContentControl are deliberately NOT here: they move the live view
// cursor, and in Writer that is not provably side-effect free. Moving the caret out of a table cell with
// pending number recognition can apply the cell format/value, append an Undo action and set the modified
// flag with no user input (LO 25.8.7.3: crsrsh EndAction -> trvltbl -> ndtbl). The measured content-control
// fixture shows zero Undo only because it does not exercise that state, so navigation stays edit-gated.
bool isReadOnlyMethod(const std::string& name)
{
#ifdef PH_TEST_HOOKS
    if (name == "LogTest")
        return true;
#endif
    // CanUndo/CanRedo only poll the stack (read); Undo/Redo mutate the document and are deliberately
    // NOT here, so they require document.edit like any other editing method.
    return name == "GetSelectedText" || name == "GetSelectedContent" || name == "GetCurrentWord"
        || name == "GetImageDataFromSelection" || name == "GetVersion" || name == "GetSelectionType"
        || name == "CanUndo" || name == "CanRedo" || name == "GetDocumentLang"
        || name == "GetAllContentControls" || name == "GetCurrentContentControl";
}
}

void ProtocolAdapter::onPageMessage(const std::string& sessionKey, const std::string& json)
{
    std::string pluginId;
    std::string documentToken;
    if (!HostService::splitSessionKey(sessionKey, pluginId, documentToken))
    {
        logEvent("protocol", "malformed_session_key", sessionKey);
        return;
    }
    JsonValue msg;
    if (!parseJson(json, msg) || !msg.isObject())
    {
        logEvent("protocol", "error", "malformed message from " + pluginId);
        return;
    }
    const std::string type = msg.getString("type");
    const JsonValue* idValue = msg.get("id");
    const long long id = (idValue && idValue->kind == JsonValue::Kind::Number) ? static_cast<long long>(idValue->number) : 0;

    const std::string methodName = msg.getString("name");
    const char* missing = nullptr;
    if (type == "executeMethod" && !hasPermission(pluginId, "document.read"))
        missing = "document.read";
    else if ((type == "callCommand" || type == "command" || (type == "executeMethod" && !isReadOnlyMethod(methodName)))
             && !hasPermission(pluginId, "document.edit"))
        missing = "document.edit";
    else if (type == "contextMenu" && !hasPermission(pluginId, "menu"))
        missing = "menu";
    if (missing)
    {
        // Append the method name (executeMethod) so a denial is auditable per method, and the request
        // arguments so the denial records exactly what the caller tried to do. A raw command/callCommand
        // has no single method name; its line keeps the older shape and omits arguments.
        std::string deniedWhat = type;
        if (!methodName.empty())
        {
            deniedWhat += "|" + methodName;
            const JsonValue* deniedArgs = msg.get("args");
            if (deniedArgs)
                deniedWhat += "|" + encodeJson(*deniedArgs);
        }
        logEvent("protocol", "denied", pluginId + "|" + deniedWhat + "|needs " + missing);
        // Every request that expects a reply must get one, or the page's pending promise never settles and a
        // deferred executeCommand("close", script) never closes the panel. A raw "command" (a Document Builder
        // script) shares the command_result channel with callCommand.
        if (type == "executeMethod" || type == "callCommand" || type == "command")
            sendResult(sessionKey, type == "executeMethod" ? "method_result" : "command_result", id, "null",
                       std::string("PermissionDenied: plugin lacks ") + missing);
        return;
    }

    if (type == "ready")
        handleReady(sessionKey);
    else if (type == "executeMethod")
        handleExecuteMethod(sessionKey, id, methodName, [&]() {
            const JsonValue* args = msg.get("args");
            if (!args)
                return std::string("[]");
            // The message has just been parsed; forward the args verbatim instead of a lossy
            // re-serialisation that turned nested objects and arrays into null.
            return encodeJson(*args);
        }());
    else if (type == "callCommand")
    {
        bool recalc = true;
        if (const JsonValue* value = msg.get("recalc"))
            recalc = value->kind != JsonValue::Kind::Bool || value->boolean;
        handleCallCommand(sessionKey, id, msg.getString("source"), msg.getString("scope"), recalc);
    }
    else if (type == "command")
    {
        // Asc.plugin.executeCommand("command", script, callback): run a RAW script (ONLYOFFICE "command" =
        // execute and leave the window open). Same engine path as callCommand, statement mode, one Undo.
        bool recalc = true;
        if (const JsonValue* value = msg.get("recalc"))
            recalc = value->kind != JsonValue::Kind::Bool || value->boolean;
        handleCommandScript(sessionKey, id, msg.getString("script"), msg.getString("scope"), recalc);
    }
    else if (type == "contextMenu")
    {
        std::vector<std::pair<std::string, std::string>> items;
        if (const JsonValue* list = msg.get("items"))
            for (const JsonValue& it : list->array)
                items.emplace_back(it.getString("id"), it.getString("text"));
        logEvent("protocol", "contextMenu", pluginId + "|items=" + std::to_string(items.size()));
        setContextMenuItems(sessionKey, std::move(items));
    }
    else if (type == "resize")
        logEvent("protocol", "resize", sessionKey);
    else if (type == "attachEditorEvent")
    {
        const std::string eventName = msg.getString("name");
        logEvent("protocol", "attachEditorEvent", sessionKey + "|" + eventName);
        if (isSelectionEvent(eventName))
            installSelectionListener(sessionKey);
        else
            logEvent("protocol", "attachEditorEvent-unsupported", eventName);
    }
    else if (type == "close")
    {
        // ONLYOFFICE executeCommand("close"): hide the plugin; the session stays (no reload on reopen).
        logEvent("protocol", "close", sessionKey);
        if (WebHost* web = HostService::instance().find(sessionKey))
            web->setVisible(false);
    }
    else
        logEvent("protocol", "unknown", type);
}

void ProtocolAdapter::handleReady(const std::string& sessionKey)
{
    std::string pluginId;
    std::string documentToken;
    if (!HostService::splitSessionKey(sessionKey, pluginId, documentToken))
    {
        logEvent("protocol", "malformed_session_key", sessionKey);
        return;
    }
    // Handshake order (plan, stage 4): initialize -> plugin_init -> init.
    std::string guid = pluginId;
    std::string name;
    std::string version;
    std::string initDataType;
    if (const PluginConfig* cfg = configOf(pluginId))
    {
        guid = cfg->guid;
        name = cfg->name;
        version = cfg->version;
        initDataType = cfg->initDataType;
    }
    // testMode lets the test plugin run its scripted checks (set by PLUGINHOST_TEST_MODE=1).
    const char* testMode = std::getenv("PLUGINHOST_TEST_MODE");
    const bool isTest = testMode && std::string(testMode) == "1";
    const std::string editorType = editorTypeFor(HostService::instance().modelFor(sessionKey));
    sendRaw(sessionKey, "{\"type\":\"initialize\",\"guid\":\"" + jsonEscape(guid) + "\",\"name\":\"" +
                          jsonEscape(name) + "\",\"version\":\"" + jsonEscape(version) +
                          "\",\"testMode\":" + (isTest ? "true" : "false") +
                          ",\"editorType\":\"" + editorType + "\"}");
    sendRaw(sessionKey, "{\"type\":\"plugin_init\",\"data\":{}}");
    // ONLYOFFICE init(text): the payload is the variation's initDataType (common/plugins.js:1298):
    // "text" carries the current selection, "none"/"" carries an empty string. The selection reader
    // (GetSelectedText, MLR-19) is the single owner; a plugin without document.read never sees text.
    // Any failure falls back to "" so a handshake can never be lost to this payload.
    std::string initData = "\"\"";
    if (initDataType == "text" && hasPermission(pluginId, "document.read"))
    {
        try
        {
            initData = callDocumentMethod(sessionKey, "GetSelectedText", "[]");
        }
        catch (const std::exception& e)
        {
            logEvent("protocol", "init-data-failed", pluginId + "|" + e.what());
            initData = "\"\"";
        }
    }
    sendRaw(sessionKey, "{\"type\":\"init\",\"data\":" + initData + "}");
    logEvent("protocol", "handshake", sessionKey);
}

void ProtocolAdapter::handleExecuteMethod(const std::string& sessionKey, long long id, const std::string& name,
                                          const std::string& argsJson)
{
    try
    {
        const std::string result = callDocumentMethod(sessionKey, name, argsJson);
        sendResult(sessionKey, "method_result", id, result, std::string());
    }
    catch (const std::exception& e)
    {
        logEvent("protocol", "method-error", name + "|" + e.what());
        sendResult(sessionKey, "method_result", id, "null", e.what());
    }
}

void ProtocolAdapter::handleCallCommand(const std::string& sessionKey, long long id, const std::string& source,
                                         const std::string& scopeJson, bool recalc)
{
    std::string pluginId;
    std::string documentToken;
    if (!HostService::splitSessionKey(sessionKey, pluginId, documentToken))
    {
        sendResult(sessionKey, "command_result", id, "null", "Malformed session key");
        return;
    }
    const CommandOutcome outcome = CommandEngine::instance().run(pluginId, sessionKey, source, scopeJson, recalc);
    if (outcome.ok)
        sendResult(sessionKey, "command_result", id, outcome.resultJson, std::string());
    else
        sendResult(sessionKey, "command_result", id, "null", outcome.error);
}

void ProtocolAdapter::handleCommandScript(const std::string& sessionKey, long long id, const std::string& script,
                                          const std::string& scopeJson, bool recalc)
{
    std::string pluginId;
    std::string documentToken;
    if (!HostService::splitSessionKey(sessionKey, pluginId, documentToken))
    {
        sendResult(sessionKey, "command_result", id, "null", "Malformed session key");
        return;
    }
    // statement=true: the payload is a raw script, not a function expression.
    const CommandOutcome outcome = CommandEngine::instance().run(pluginId, sessionKey, script, scopeJson, recalc, true);
    if (outcome.ok)
        sendResult(sessionKey, "command_result", id, outcome.resultJson, std::string());
    else
        sendResult(sessionKey, "command_result", id, "null", outcome.error);
}

void ProtocolAdapter::sendResult(const std::string& sessionKey, const char* type, long long id,
                                 const std::string& resultJson, const std::string& error)
{
    std::string out = std::string("{\"type\":\"") + type + "\",\"id\":" + std::to_string(id);
    if (!error.empty())
        out += ",\"error\":\"" + jsonEscape(error) + "\"";
    else
        out += ",\"result\":" + resultJson;
    out += "}";
    sendRaw(sessionKey, out);
}

void ProtocolAdapter::sendEvent(const std::string& sessionKey, const std::string& name, const std::string& dataJson)
{
    sendRaw(sessionKey, "{\"type\":\"event\",\"name\":\"" + jsonEscape(name) + "\",\"data\":" + dataJson + "}");
}

void ProtocolAdapter::sendRaw(const std::string& sessionKey, const std::string& json)
{
    if (WebHost* web = HostService::instance().find(sessionKey))
        web->postMessage(json);
    else
        logEvent("protocol", "no_host", sessionKey);
}
}
