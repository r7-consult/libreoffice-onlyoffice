#include "protocol_adapter.hxx"

#include "command_engine.hxx"
#include "context_menu.hxx"
#include "document_bridge.hxx"
#include "host_service.hxx"
#include "json_mini.hxx"
#include "log.hxx"
#include "paths.hxx"
#include "plugin_config.hxx"

#include <cstdlib>
#include <map>
#include <stdexcept>
#include <utility>
#include <vector>

namespace pluginhost
{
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

    const char* needed = type == "executeMethod" ? "document.read"
                         : type == "callCommand" ? "document.edit"
                         : type == "contextMenu" ? "menu"
                                                 : nullptr;
    if (needed && !hasPermission(pluginId, needed))
    {
        logEvent("protocol", "denied", pluginId + "|" + type + "|needs " + needed);
        if (type == "executeMethod" || type == "callCommand")
            sendResult(sessionKey, type == "executeMethod" ? "method_result" : "command_result", id, "null",
                       std::string("PermissionDenied: plugin lacks ") + needed);
        return;
    }

    if (type == "ready")
        handleReady(sessionKey);
    else if (type == "executeMethod")
        handleExecuteMethod(sessionKey, id, msg.getString("name"), [&]() {
            const JsonValue* args = msg.get("args");
            if (!args)
                return std::string("[]");
            // Re-serialise the args array: only scalars and arrays are used by the prototype.
            std::string out = "[";
            for (size_t i = 0; i < args->array.size(); ++i)
            {
                const JsonValue& a = args->array[i];
                if (i)
                    out += ",";
                if (a.isString())
                    out += "\"" + jsonEscape(a.str) + "\"";
                else if (a.kind == JsonValue::Kind::Number)
                    out += std::to_string(a.number);
                else if (a.kind == JsonValue::Kind::Bool)
                    out += a.boolean ? "true" : "false";
                else
                    out += "null";
            }
            return out + "]";
        }());
    else if (type == "callCommand")
    {
        bool recalc = true;
        if (const JsonValue* value = msg.get("recalc"))
            recalc = value->kind != JsonValue::Kind::Bool || value->boolean;
        handleCallCommand(sessionKey, id, msg.getString("source"), msg.getString("scope"), recalc);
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
    if (const PluginConfig* cfg = configOf(pluginId))
    {
        guid = cfg->guid;
        name = cfg->name;
        version = cfg->version;
    }
    // testMode lets the test plugin run its scripted checks (set by PLUGINHOST_TEST_MODE=1).
    const char* testMode = std::getenv("PLUGINHOST_TEST_MODE");
    const bool isTest = testMode && std::string(testMode) == "1";
    sendRaw(sessionKey, "{\"type\":\"initialize\",\"guid\":\"" + jsonEscape(guid) + "\",\"name\":\"" +
                          jsonEscape(name) + "\",\"version\":\"" + jsonEscape(version) +
                          "\",\"testMode\":" + (isTest ? "true" : "false") + "}");
    sendRaw(sessionKey, "{\"type\":\"plugin_init\",\"data\":{}}");
    sendRaw(sessionKey, "{\"type\":\"init\",\"data\":\"\"}"); // ONLYOFFICE init(text): empty text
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
