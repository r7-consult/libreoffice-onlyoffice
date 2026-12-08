#include "command_engine.hxx"

#include "log.hxx"
#include "paths.hxx"

#include <quickjs.h>

#include <chrono>
#include <fstream>
#include <map>
#include <sstream>
#include <stdexcept>

// Native dispatcher, defined in api_bridge.cxx.
namespace pluginhost
{
std::string nativeCall(const std::string& sessionKey, const std::string& name, const std::string& argsJson);
bool beginUndoContext();
bool endUndoContext(bool rollback);
void lockActiveDocument(bool lock);
void recalculateActiveDocument();

// Set by CommandEngine::run before a command starts. api_bridge reads it.
extern std::string g_sessionKey;
}

namespace pluginhost
{
// Set by CommandEngine::run before the script starts. api_bridge reads the same object.
std::string g_sessionKey;


namespace
{
struct Engine
{
    JSRuntime* rt = nullptr;
    JSContext* ctx = nullptr;
    // api_shim.js returns a private function that invalidates every Writer paragraph handle
    // resolved before the call. run() calls it once per command, so a handle saved from an
    // earlier callCommand fails closed instead of addressing whatever paragraph now sits at the
    // old ordinal. JS_UNDEFINED means the shim did not provide it.
    JSValue rotateWriterEpoch = JS_UNDEFINED;
    // max() disables the watchdog while the shim loads; run() sets the real deadline and resets it after.
    std::chrono::steady_clock::time_point deadline = std::chrono::steady_clock::time_point::max();
    bool watchdogFired = false;
    unsigned iterationDepth = 0;
    std::string commandError;
};

std::map<std::string, Engine>& engines()
{
    static std::map<std::string, Engine> m;
    return m;
}

int interruptCallback(JSContext* /*ctx*/, void* opaque) // JSInterruptHandler in quickjs-ng 0.18
{
    auto* e = static_cast<Engine*>(opaque);
    if (std::chrono::steady_clock::now() > e->deadline)
    {
        e->watchdogFired = true;
        return 1; // non-zero aborts the running script
    }
    return 0;
}

// __ph_call(name, argsJson) -> resultJson (string). Errors become JS exceptions.
JSValue jsPhCall(JSContext* ctx, JSValueConst /*thisVal*/, int argc, JSValueConst* argv)
{
    if (argc < 2)
        return JS_ThrowTypeError(ctx, "__ph_call expects (name, argsJson)");
    const char* name = JS_ToCString(ctx, argv[0]);
    const char* args = JS_ToCString(ctx, argv[1]);
    if (!name || !args)
    {
        if (name) JS_FreeCString(ctx, name);
        if (args) JS_FreeCString(ctx, args);
        return JS_ThrowTypeError(ctx, "__ph_call: bad arguments");
    }
    Engine& engine = *static_cast<Engine*>(JS_GetContextOpaque(ctx));
    // JS can catch a native error. Keep failures of these multi-write operations until
    // the enclosing command rolls back, even if the script returns normally.
    const std::string operation(name);
    if (operation == "calc.iterationBounds")
        ++engine.iterationDepth;
    std::string result;
    std::string error = engine.commandError;
    try
    {
        if (error.empty())
        {
            if (operation == "calc.abortIteration")
                throw std::runtime_error("range iteration callback failed");
            if (operation == "calc.endIteration" && engine.iterationDepth)
            {
                --engine.iterationDepth;
                result = "null";
            }
            else
                result = nativeCall(g_sessionKey, operation, args);
        }
    }
    catch (const std::exception& e)
    {
        error = e.what();
        if (engine.iterationDepth || operation == "writer.replaceTextSmart")
            engine.commandError = error;
    }
    JS_FreeCString(ctx, name);
    JS_FreeCString(ctx, args);
    if (!error.empty())
        return JS_ThrowTypeError(ctx, "%s", error.c_str());
    return JS_NewStringLen(ctx, result.data(), result.size());
}

std::string readShim()
{
    const std::string dir = moduleDirectory();
    if (dir.empty())
        return std::string();
    std::ifstream in(pathJoin(dir, "js/api_shim.js"), std::ios::binary);
    std::stringstream buf;
    buf << in.rdbuf();
    return buf.str();
}

Engine& engineFor(const std::string& sessionKey)
{
    auto it = engines().find(sessionKey);
    if (it != engines().end())
        return it->second;

    // std::map nodes do not move, so the pointer given to the interrupt handler stays valid.
    auto& stored = engines()[sessionKey];
    stored.rt = JS_NewRuntime();
    // The engine runs on the LibreOffice main thread: a runaway plugin must get a JS exception,
    // never exhaust the process stack or heap.
    JS_SetMaxStackSize(stored.rt, 256 * 1024);
    JS_SetMemoryLimit(stored.rt, 256 * 1024 * 1024);
    stored.ctx = JS_NewContext(stored.rt);
    JS_SetContextOpaque(stored.ctx, &stored);
    JS_SetInterruptHandler(stored.rt, interruptCallback, &stored);

    JSValue global = JS_GetGlobalObject(stored.ctx);
    JSValue fn = JS_NewCFunction(stored.ctx, jsPhCall, "__ph_call", 2);
    JS_SetPropertyStr(stored.ctx, global, "__ph_call", fn);
    JS_FreeValue(stored.ctx, global);

    const std::string shim = readShim();
    if (!shim.empty())
    {
        JSValue r = JS_Eval(stored.ctx, shim.data(), shim.size(), "api_shim.js", JS_EVAL_TYPE_GLOBAL);
        if (JS_IsException(r))
            logEvent("engine", "error", "api_shim.js failed for " + sessionKey);
        else if (JS_IsFunction(stored.ctx, r))
            stored.rotateWriterEpoch = r; // retained until dispose(); not a plugin-visible global
        else
        {
            logEvent("engine", "error", "api_shim.js returned no handle rotator for " + sessionKey);
            JS_FreeValue(stored.ctx, r);
        }
    }
    else
        logEvent("engine", "error", "api_shim.js not found; Api is unavailable");
    return stored;
}

// RAII: controllers stay locked and the undo context stays open for the whole command.
class CommandScope
{
public:
    CommandScope()
    {
        lockActiveDocument(true);
    }
    ~CommandScope()
    {
        lockActiveDocument(false);
    }
};
}

CommandEngine& CommandEngine::instance()
{
    static CommandEngine s;
    return s;
}

CommandOutcome CommandEngine::run(const std::string& pluginId, const std::string& sessionKey, const std::string& source,
                                  const std::string& scopeJson, bool recalc, bool statement)
{
    CommandOutcome out;
    g_sessionKey = sessionKey;
    Engine& e = engineFor(sessionKey);
    e.deadline = std::chrono::steady_clock::time_point::max(); // stale deadline from the last run must not fire here

    // Invalidate Writer paragraph handles from every earlier command before any plugin code runs.
    // This is conservative: a command boundary (or an Undo/Redo or another plugin's edit between
    // commands) may have moved the paragraphs. A shim that cannot rotate its epoch must not run a
    // command at all, or a stale handle could silently edit the wrong paragraph.
    if (!JS_IsFunction(e.ctx, e.rotateWriterEpoch))
    {
        out.error = "CommandRejected: the Writer handle epoch could not be advanced; reload the plugin panel";
        logEvent("command", "rejected", pluginId + "|" + out.error);
        return out;
    }
    {
        JSValue reset = JS_Call(e.ctx, e.rotateWriterEpoch, JS_UNDEFINED, 0, nullptr);
        const bool threw = JS_IsException(reset);
        if (threw)
            JS_FreeValue(e.ctx, JS_GetException(e.ctx));
        JS_FreeValue(e.ctx, reset);
        if (threw)
        {
            out.error = "CommandRejected: the Writer handle epoch could not be advanced; reload the plugin panel";
            logEvent("command", "rejected", pluginId + "|" + out.error);
            return out;
        }
    }

    // Asc.scope: parsed as JSON by the engine itself (no string splicing into code).
    {
        const std::string text = scopeJson.empty() ? std::string("{}") : scopeJson;
        JSValue scope = JS_ParseJSON(e.ctx, text.data(), text.size(), "scope.json");
        if (JS_IsException(scope))
        {
            JS_FreeValue(e.ctx, JS_GetException(e.ctx));
            scope = JS_NewObject(e.ctx);
        }
        JSValue global = JS_GetGlobalObject(e.ctx);
        JSValue asc = JS_NewObject(e.ctx);
        JS_SetPropertyStr(e.ctx, asc, "scope", scope); // takes ownership of scope
        JS_SetPropertyStr(e.ctx, global, "Asc", asc);  // takes ownership of asc
        JS_FreeValue(e.ctx, global);
    }

    e.watchdogFired = false;
    e.iterationDepth = 0;
    e.commandError.clear();
    e.deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(m_timeoutMs);

    // The page sends a function expression; JSON.stringify keeps the result transferable.
    // executeCommand("command", script) instead sends a raw statement list that must run in the same
    // Api-bearing global scope; wrap it in an implicit function body returning undefined so both shapes
    // share one evaluation path. (A raw script would otherwise be parsed as a single expression and fail
    // on its first `var ...;`.)
    const std::string wrapped = statement ? ("JSON.stringify((function(){\n" + source + "\n})())")
                                          : ("JSON.stringify((" + source + "))");

    {
        CommandScope scope;
        // A command is an edit: it runs inside one grouped Undo context so a failure can be rolled
        // back. If no context can be opened (the document's undo manager is locked or absent), the
        // command must not run at all. Running it would let a failing script leave its edits behind
        // with nothing to undo while the page reports an error.
        if (!beginUndoContext())
        {
            out.error = "CommandRejected: the document's undo history is busy; retry once the running "
                        "command finishes";
            logEvent("command", "rejected", pluginId + "|" + out.error);
            return out;
        }
        JSValue v = JS_Eval(e.ctx, wrapped.data(), wrapped.size(), "command.js", JS_EVAL_TYPE_GLOBAL);
        if (JS_IsException(v) || !e.commandError.empty() || e.watchdogFired)
        {
            JSValue exc = JS_IsException(v) ? JS_GetException(e.ctx) : JS_UNDEFINED;
            const char* msg = JS_IsException(v) ? JS_ToCString(e.ctx, exc) : nullptr;
            out.error = e.watchdogFired ? std::string("TimeoutError: command exceeded ") + std::to_string(m_timeoutMs) + " ms"
                                        : !e.commandError.empty() ? e.commandError : std::string(msg ? msg : "script error");
            if (msg)
                JS_FreeCString(e.ctx, msg);
            JS_FreeValue(e.ctx, exc);
            JS_FreeValue(e.ctx, v);
            // The whole command is one Undo step: roll it back if it changed anything. A failed
            // rollback means the edits may still be in the document, and the error has to say so.
            if (!endUndoContext(true))
                out.error = "RollbackError: " + out.error
                    + " (undo rollback failed; the document may contain this command's edits)";
            logEvent("command", e.watchdogFired ? "timeout" : "error", pluginId + "|" + out.error);
            return out;
        }
        // JSON.stringify(undefined) is undefined (not a string): a command that returns nothing
        // must still produce valid JSON, or the reply message to the page is malformed.
        if (JS_IsString(v))
        {
            const char* text = JS_ToCString(e.ctx, v);
            out.resultJson = text ? text : "null";
            if (text)
                JS_FreeCString(e.ctx, text);
        }
        else
            out.resultJson = "null";
        JS_FreeValue(e.ctx, v);
        if (!endUndoContext(false))
        {
            out.error = "CommitError: command edits were written but the undo context could not be closed";
            logEvent("command", "error", pluginId + "|" + out.error);
            return out;
        }
        if (recalc)
            recalculateActiveDocument();
    }
    out.ok = true;
    logEvent("command", "ok", pluginId);
    return out;
}

void CommandEngine::dispose(const std::string& sessionKey)
{
    auto it = engines().find(sessionKey);
    if (it == engines().end())
        return;
    JS_FreeValue(it->second.ctx, it->second.rotateWriterEpoch);
    it->second.rotateWriterEpoch = JS_UNDEFINED;
    JS_FreeContext(it->second.ctx);
    JS_FreeRuntime(it->second.rt);
    engines().erase(it);
}
}
