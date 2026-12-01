#ifndef _WIN32

#include "webhost_linux.hxx"

#include "log.hxx"
#include "paths.hxx"

#include <X11/Xlib.h>
#include <gdk/gdkx.h>
#include <cstdint>
#include <fstream>
#include <filesystem>
#include <sstream>
#include <utility>
#include <type_traits>
#include <algorithm>
#include <cctype>

namespace pluginhost
{
namespace
{
static_assert(WebHostLinux::kMaxPendingPosts == 128, "Linux pending post cap must remain 128");

std::string readFile(const std::string& path)
{
    std::ifstream in(path, std::ios::binary);
    std::stringstream buf;
    buf << in.rdbuf();
    return buf.str();
}

bool ensureX11Gtk()
{
    if (!gdk_display_get_default())
    {
        gtk_disable_setlocale();
        gdk_set_allowed_backends("x11");
        if (!gtk_init_check(nullptr, nullptr))
            return false;
    }
    GdkDisplay* display = gdk_display_get_default();
    return display && GDK_IS_X11_DISPLAY(display);
}

const char* bridgeScript()
{
    return "window.chrome=window.chrome||{};window.chrome.webview=window.chrome.webview||{};"
           "(function(w){var h=[];w.chrome.webview.addEventListener=function(_,f){h.push(f)};"
           "w.chrome.webview._dispatch=function(x){h.slice().forEach(function(f){f({data:x})})};"
           "w.chrome.webview.postMessage=function(x){window.webkit.messageHandlers.pluginhost.postMessage(x)}"
           "})(window);";
}
}

WebHostLinux::WebHostLinux(Window parent, std::string userDataDir)
    : m_userDataDir(std::move(userDataDir)), m_width(960), m_height(720)
{
    if (!ensureX11Gtk())
    {
        logEvent("webhost", "error", "WebKitGTK embedding needs GTK on an X11 or XWayland display");
        return;
    }
    createView();
    attachParent(parent);
}

WebHostLinux::~WebHostLinux()
{
    destroyView();
}

void WebHostLinux::createView()
{
    std::error_code ec;
    std::filesystem::create_directories(m_userDataDir, ec);
    const std::string cacheDir = pathJoin(m_userDataDir, "cache");
    std::filesystem::create_directories(cacheDir, ec);
    WebKitWebsiteDataManager* dataManager = webkit_website_data_manager_new(
        "base-data-directory", m_userDataDir.c_str(), "base-cache-directory", cacheDir.c_str(), nullptr);
    m_context = webkit_web_context_new_with_website_data_manager(dataManager);
    g_object_unref(dataManager);
    webkit_web_context_register_uri_scheme(m_context, "pluginhost", onUriSchemeRequest, this, nullptr);
    WebKitSecurityManager* security = webkit_web_context_get_security_manager(m_context);
    webkit_security_manager_register_uri_scheme_as_secure(security, "pluginhost");
    webkit_security_manager_register_uri_scheme_as_display_isolated(security, "pluginhost");
    m_content = webkit_user_content_manager_new();
    webkit_user_content_manager_register_script_message_handler(m_content, "pluginhost");
    g_signal_connect(m_content, "script-message-received::pluginhost", G_CALLBACK(onScriptMessage), this);
    WebKitUserScript* script = webkit_user_script_new(
        bridgeScript(), WEBKIT_USER_CONTENT_INJECT_ALL_FRAMES,
        WEBKIT_USER_SCRIPT_INJECT_AT_DOCUMENT_START, nullptr, nullptr);
    webkit_user_content_manager_add_script(m_content, script);
    webkit_user_script_unref(script);
    m_view = WEBKIT_WEB_VIEW(g_object_new(WEBKIT_TYPE_WEB_VIEW, "web-context", m_context,
                                          "user-content-manager", m_content, nullptr));
    g_signal_connect(m_view, "load-changed", G_CALLBACK(onLoadChanged), this);
    g_signal_connect(m_view, "load-failed", G_CALLBACK(onLoadFailed), this);
    g_signal_connect(m_view, "web-process-terminated", G_CALLBACK(onWebProcessTerminated), this);
}

bool WebHostLinux::tryPlug(Window parent)
{
    if (!parent || !m_view)
        return false;
    GtkWidget* plug = gtk_plug_new(parent);
    gtk_widget_realize(plug);
    if (!gtk_plug_get_embedded(GTK_PLUG(plug)))
    {
        gtk_widget_destroy(plug);
        logEvent("webhost", "plug-rejected", "parent is not a GtkSocket");
        return false;
    }
    // Validate the new parent before detaching an existing floating window. A rejected
    // GtkSocket leaves the current undocked view intact.
    GtkWidget* previousWindow = m_window;
    if (previousWindow && !m_plug)
    {
        g_object_ref(m_view);
        gtk_container_remove(GTK_CONTAINER(previousWindow), GTK_WIDGET(m_view));
        gtk_widget_destroy(previousWindow);
        m_window = nullptr;
    }
    m_plug = plug;
    gtk_container_add(GTK_CONTAINER(m_plug), GTK_WIDGET(m_view));
    if (previousWindow)
        g_object_unref(m_view);
    g_signal_connect(plug, "destroy", G_CALLBACK(onWidgetDestroyed), this);
    gtk_widget_set_size_request(GTK_WIDGET(m_view), m_width, m_height);
    gtk_widget_show_all(m_plug);
    m_parent = parent;
    logEvent("webhost", "ready", "mode=plug");
    return true;
}

void WebHostLinux::showFloating()
{
    if (!m_view || m_window)
        return;
    // Startup runs inside beginToolPanel(); show only after that call returned. Showing a
    // widget during its VCL construction hit "gtk_widget_set_visible: GTK_IS_WIDGET" and
    // aborted soffice in the live run.
    m_window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(m_window), "Plugin Host");
    gtk_window_set_default_size(GTK_WINDOW(m_window), m_width, m_height);
    gtk_container_add(GTK_CONTAINER(m_window), GTK_WIDGET(m_view));
    g_signal_connect(m_window, "destroy", G_CALLBACK(onWidgetDestroyed), this);
    m_showIdle = g_idle_add_full(G_PRIORITY_DEFAULT_IDLE, showFloatingIdle, this, nullptr);
    logEvent("webhost", "ready", "mode=floating");
}

gboolean WebHostLinux::showFloatingIdle(gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    if (!self->m_window)
        return G_SOURCE_REMOVE;
    self->m_showIdle = 0;
    gtk_widget_show_all(self->m_window);
    return G_SOURCE_REMOVE;
}

void WebHostLinux::attachParent(Window parent)
{
    m_parent = parent;
    if (!m_view || tryPlug(parent))
        return;
    showFloating();
}

void WebHostLinux::destroyView()
{
    m_load.destroyed();
    if (m_showIdle)
        g_source_remove(m_showIdle);
    m_showIdle = 0;
    if (m_plug)
    {
        g_signal_handlers_disconnect_by_data(m_plug, this);
        gtk_widget_destroy(m_plug);
    }
    else if (m_window)
    {
        g_signal_handlers_disconnect_by_data(m_window, this);
        gtk_widget_destroy(m_window);
    }
    m_plug = nullptr;
    m_window = nullptr;
    m_view = nullptr;
    if (m_content)
        g_object_unref(m_content);
    m_content = nullptr;
    if (m_context)
        g_object_unref(m_context);
    m_context = nullptr;
}

std::string WebHostLinux::mappedUrl(const std::string& url) const
{
    const std::string prefix = "https://";
    if (url.rfind(prefix, 0) != 0)
        return url;
    const size_t slash = url.find('/', prefix.size());
    const std::string host = url.substr(prefix.size(), slash == std::string::npos ? std::string::npos : slash - prefix.size());
    for (const auto& mapping : m_mappings)
        if (mapping.first == host)
            return "pluginhost://" + host + (slash == std::string::npos ? "/" : url.substr(slash));
    return url;
}

bool WebHostLinux::navigate(const std::string& url)
{
    if (!m_view)
        return false;
    // start() clears readiness now, so a message posted right after this call is queued for the new
    // page. takeAttempt() runs the load (or a recovery load) when an attempt is left for this URL.
    m_load.start(url);
    m_failurePage = false;
    std::string target;
    int attempt = 0;
    if (m_load.takeAttempt(target, attempt))
    {
        webkit_web_view_load_uri(m_view, mappedUrl(target).c_str());
    }
    else
        m_load.attemptRefused();
    return true;
}

void WebHostLinux::emitPostMessage(const std::string& jsonUtf8)
{
    std::string quoted = "\"";
    static constexpr char hex[] = "0123456789abcdef";
    for (unsigned char c : jsonUtf8)
    {
        switch (c)
        {
            case '\\': quoted += "\\\\"; break;
            case '"': quoted += "\\\""; break;
            case '\n': quoted += "\\n"; break;
            case '\r': quoted += "\\r"; break;
            case '\t': quoted += "\\t"; break;
            case '\b': quoted += "\\b"; break;
            case '\f': quoted += "\\f"; break;
            default:
                if (c < 0x20)
                {
                    quoted += "\\u00";
                    quoted += hex[c >> 4];
                    quoted += hex[c & 0x0f];
                }
                else
                    quoted += static_cast<char>(c);
                break;
        }
    }
    quoted += '"';
    const std::string script = std::string("if(window.chrome&&window.chrome.webview&&window.chrome.webview._dispatch){window.chrome.webview._dispatch(JSON.parse(") + quoted + "));}";
    webkit_web_view_run_javascript(m_view, script.c_str(), nullptr, onJavascriptFinished, nullptr);
}

void WebHostLinux::postMessage(const std::string& jsonUtf8)
{
    if (!m_view)
        return;
    if (!m_load.ready())
    {
        if (m_pendingPosts.size() >= kMaxPendingPosts)
        {
            m_pendingPosts.pop_front();
            logEvent("webhost", "queue-drop", "dropped oldest pending post at queue cap");
        }
        m_pendingPosts.push_back(jsonUtf8);
        return;
    }
    emitPostMessage(jsonUtf8);
}

void WebHostLinux::setBounds(int x, int y, int width, int height)
{
    (void)x; (void)y;
    m_width = width > 0 ? width : 1;
    m_height = height > 0 ? height : 1;
    if (m_view)
        gtk_widget_set_size_request(GTK_WIDGET(m_view), m_width, m_height);
    // The undocked window deliberately keeps its size: a sidebar resize must not shrink it, and a
    // plugged view is sized by its plug. Only the view's size request above applies.
}

void WebHostLinux::setVisible(bool visible)
{
    if (m_plug)
        gtk_widget_set_visible(m_plug, visible);
    if (m_window)
        gtk_widget_set_visible(m_window, visible);
}

void WebHostLinux::reparent(void* newParentNativeHandle)
{
    if (!newParentNativeHandle)
    {
        setVisible(false);
        return;
    }
    const Window parent = static_cast<Window>(reinterpret_cast<uintptr_t>(newParentNativeHandle));
    if (m_plug && parent == m_parent)
        return;
    if (!m_view)
        return;
    // Try the new parent even when currently undocked. tryPlug validates the GtkSocket
    // before detaching the floating view, so a rejected parent keeps that window intact.
    if (m_window && !m_plug)
    {
        if (tryPlug(parent))
            return;
        setVisible(true);
        return;
    }
    g_object_ref(m_view);
    if (m_plug)
        gtk_container_remove(GTK_CONTAINER(m_plug), GTK_WIDGET(m_view));
    if (m_plug)
    {
        g_signal_handlers_disconnect_by_data(m_plug, this);
        gtk_widget_destroy(m_plug);
    }
    m_plug = nullptr;
    if (!tryPlug(parent))
        showFloating();
    g_object_unref(m_view);
}

void WebHostLinux::setMessageHandler(MessageHandler handler) { m_onMessage = std::move(handler); }
void WebHostLinux::setFailureHandler(FailureHandler handler) { m_onFailure = std::move(handler); }

void WebHostLinux::addDocumentScript(const std::string& scriptPath)
{
    if (!m_content)
        return;
    const std::string source = readFile(scriptPath);
    if (!source.empty())
    {
        WebKitUserScript* script = webkit_user_script_new(
            source.c_str(), WEBKIT_USER_CONTENT_INJECT_ALL_FRAMES,
            WEBKIT_USER_SCRIPT_INJECT_AT_DOCUMENT_START, nullptr, nullptr);
        webkit_user_content_manager_add_script(m_content, script);
        webkit_user_script_unref(script);
    }
}

void WebHostLinux::mapFolder(const std::string& hostName, const std::string& folder)
{
    for (auto& mapping : m_mappings)
    {
        if (mapping.first == hostName)
        {
            mapping.second = folder;
            return;
        }
    }
    m_mappings.emplace_back(hostName, folder);
}

void WebHostLinux::onScriptMessage(WebKitUserContentManager*, WebKitJavascriptResult* result, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    JSCValue* value = webkit_javascript_result_get_js_value(result);
    gchar* text = jsc_value_to_string(value);
    if (text && self->m_onMessage)
    {
        try
        {
            self->m_onMessage(text);
        }
        catch (...)
        {
            logEvent("webhost", "callback_exception");
        }
    }
    g_free(text);
    webkit_javascript_result_unref(result);
}

void WebHostLinux::onLoadChanged(WebKitWebView* view, WebKitLoadEvent event, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    if (self->m_failurePage)
        return;
    if (event == WEBKIT_LOAD_STARTED)
    {
        // The signal carries no attempt number: the load of the current attempt is starting.
        self->m_load.started(self->m_load.currentUrl(), self->m_load.attempt());
    }
    else if (event == WEBKIT_LOAD_FINISHED)
    {
        // A finished load is reported before the queue is flushed. A superseded navigation is stale and
        // is never logged as loaded. A resource error inside the page also ends as LOAD_FINISHED: stay ready.
        const LoadState::Action action =
            self->m_load.loaded(self->m_load.currentUrl(), self->m_load.attempt());
        if (action != LoadState::Action::Finished)
        {
            logEvent("webhost", "stale-load-finished", "ignored a load event of a superseded page");
            return;
        }
        logEvent("webhost", "loaded");
        while (!self->m_pendingPosts.empty())
        {
            const std::string message = std::move(self->m_pendingPosts.front());
            self->m_pendingPosts.pop_front();
            self->emitPostMessage(message);
        }
    }
    (void)view;
}

gboolean WebHostLinux::onLoadFailed(WebKitWebView*, WebKitLoadEvent event, gchar* failingUri, GError* error, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    std::string details = "event=" + std::to_string(static_cast<int>(event));
    if (failingUri)
        details += " uri=" + std::string(failingUri);
    if (error && error->message)
        details += " error=" + std::string(error->message);
    logEvent("webhost", "load-failed", details);
    // Bounded recovery: one more load, then the session fails. Previously the URL was requeued and
    // never started, so the panel stayed blank.
    std::string url = self->m_load.currentUrl();
    int attempt = self->m_load.attempt();
    self->applyLoadAction(self->m_load.loadFailed(url, attempt), url);
    return FALSE;
}

void WebHostLinux::onWebProcessTerminated(WebKitWebView*, WebKitWebProcessTerminationReason reason, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    logEvent("webhost", "process-terminated", "reason=" + std::to_string(static_cast<int>(reason)));
    // An API stop is not a renderer crash. A resource load failure stays in onLoadFailed.
    if (reason == WEBKIT_WEB_PROCESS_TERMINATED_BY_API)
        return;
    std::string url = self->m_load.currentUrl();
    int attempt = self->m_load.attempt();
    LoadState::Action action = LoadState::Action::Ignored;
    if (self->m_load.ready())
    {
        action = self->m_load.readyCrash(attempt);
        if (action == LoadState::Action::Load)
            url = self->m_load.currentUrl();
    }
    else if (self->m_load.navigating())
        action = self->m_load.terminated(url, attempt);
    else
        action = LoadState::Action::Failed;
    if (action == LoadState::Action::Load)
        logEvent("webhost", "renderer-reload", url + "|attempt=" + std::to_string(attempt));
    self->applyLoadAction(action, url);
}

// The state reserved the load itself (attempt numbering included); this only starts that load.
void WebHostLinux::applyLoadAction(LoadState::Action action, const std::string& url)
{
    switch (action)
    {
        case LoadState::Action::Load:
            if (m_view)
                webkit_web_view_load_uri(m_view, mappedUrl(url).c_str());
            break;
        case LoadState::Action::Failed:
            logEvent("webhost", "recovery-exhausted", url);
            showFailurePage(url);
            reportFailure();
            break;
        case LoadState::Action::Finished:
        case LoadState::Action::Stale:
        case LoadState::Action::Ignored:
            break;
    }
}

// A dead renderer used to leave a blank view: the sidebar looked attached but showed nothing. Replace
// the page with a readable state so a reload/crash is visible instead of silent.
void WebHostLinux::showFailurePage(const std::string& url)
{
    if (!m_view)
        return;
    std::string escaped;
    for (char c : url)
    {
        switch (c)
        {
            case '&': escaped += "&amp;"; break;
            case '<': escaped += "&lt;"; break;
            case '>': escaped += "&gt;"; break;
            case '"': escaped += "&quot;"; break;
            default: escaped += c; break;
        }
    }
    const std::string html =
        "<!doctype html><meta charset=\"utf-8\"><body style=\"font:14px sans-serif;margin:1.5em;color:#222\">"
        "<h2 style=\"margin:0 0 .4em\">Plugin host could not load the plugin</h2>"
        "<p>The web renderer was restarted twice and still failed.</p>"
        "<p style=\"color:#666;word-break:break-all\">" + escaped + "</p>"
        "<p>Close and reopen the PluginHost deck, or restart LibreOffice. Details are in the plugin log.</p>"
        "</body>";
    m_failurePage = true;
    logEvent("webhost", "failure-page", url);
    webkit_web_view_load_html(m_view, html.c_str(), "pluginhost://error");
}

void WebHostLinux::reportFailure()
{
    if (!m_onFailure)
        return;
    try
    {
        m_onFailure();
    }
    catch (...)
    {
        logEvent("webhost", "callback_exception");
    }
}

// The embedded GtkPlug dies with its GtkSocket parent; without this callback m_plug is a dangling
// pointer and setVisible() aborts with a GTK-CRITICAL. The view lives on and is re-plugged or floated.
void WebHostLinux::onWidgetDestroyed(GtkWidget* widget, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    if (widget == self->m_plug)
        self->m_plug = nullptr;
    if (widget == self->m_window)
        self->m_window = nullptr;
}

void WebHostLinux::onJavascriptFinished(GObject* sourceObject, GAsyncResult* result, gpointer)
{
    GError* error = nullptr;
    WebKitJavascriptResult* javascriptResult = webkit_web_view_run_javascript_finish(
        WEBKIT_WEB_VIEW(sourceObject), result, &error);
    if (javascriptResult)
        webkit_javascript_result_unref(javascriptResult);
    if (error)
    {
        logEvent("webhost", "js-failed", error->message ? error->message : "javascript execution failed");
        g_error_free(error);
    }
}

void WebHostLinux::onUriSchemeRequest(WebKitURISchemeRequest* request, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    const char* uri = webkit_uri_scheme_request_get_uri(request);
    const char* pathPart = webkit_uri_scheme_request_get_path(request);
    if (!uri || !pathPart)
    {
        webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_NOT_FOUND, "invalid plugin URI"));
        return;
    }
    try
    {
        const std::string text(uri);
        const size_t schemeEnd = text.find("://");
        const size_t hostEnd = text.find('/', schemeEnd == std::string::npos ? 0 : schemeEnd + 3);
        const std::string host = schemeEnd == std::string::npos ? std::string() : text.substr(schemeEnd + 3, hostEnd - (schemeEnd + 3));
        std::string root;
        for (const auto& mapping : self->m_mappings)
            if (mapping.first == host)
                root = mapping.second;
        if (root.empty())
        {
            webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_NOT_FOUND, "unknown plugin host"));
            return;
        }
        gchar* unescapedPath = g_uri_unescape_segment(pathPart, nullptr, nullptr);
        if (!unescapedPath)
        {
            webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_INVALID_ARGUMENT, "invalid plugin URI escape"));
            return;
        }
        const std::string decodedPath(unescapedPath);
        g_free(unescapedPath);
        const std::string relative = !decodedPath.empty() && decodedPath[0] == '/' ? decodedPath.substr(1) : decodedPath;
        std::error_code ec;
        const std::filesystem::path canonicalRoot = std::filesystem::canonical(root, ec);
        if (ec)
        {
            webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_NOT_FOUND, "invalid plugin root"));
            return;
        }
        if (canonicalRoot.empty())
        {
            webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_NOT_FOUND, "invalid plugin root"));
            return;
        }
        ec.clear();
        const std::filesystem::path candidate = std::filesystem::canonical(canonicalRoot / relative, ec);
        if (ec || candidate.empty())
        {
            webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_NOT_FOUND, "plugin resource not found"));
            return;
        }
        const auto rootText = canonicalRoot.string();
        const auto candidateText = candidate.string();
        if (candidateText != rootText && candidateText.rfind(rootText + std::filesystem::path::preferred_separator, 0) != 0)
        {
            webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_PERMISSION_DENIED, "path escapes plugin root"));
            return;
        }
        gchar* contents = nullptr;
        gsize length = 0;
        if (!g_file_get_contents(candidateText.c_str(), &contents, &length, nullptr))
        {
            webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_NOT_FOUND, "plugin resource not found"));
            return;
        }
        GInputStream* stream = G_INPUT_STREAM(g_memory_input_stream_new_from_data(contents, length, g_free));
        const char* type = "application/octet-stream";
        std::string ext = candidate.extension().string();
        std::transform(ext.begin(), ext.end(), ext.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
        if (ext == ".html" || ext == ".htm") type = "text/html";
        else if (ext == ".js") type = "text/javascript";
        else if (ext == ".css") type = "text/css";
        else if (ext == ".json") type = "application/json";
        else if (ext == ".png") type = "image/png";
        else if (ext == ".jpg" || ext == ".jpeg") type = "image/jpeg";
        else if (ext == ".gif") type = "image/gif";
        else if (ext == ".svg") type = "image/svg+xml";
        else if (ext == ".webp") type = "image/webp";
        else if (ext == ".ico") type = "image/x-icon";
        else if (ext == ".wasm") type = "application/wasm";
        else if (ext == ".woff") type = "font/woff";
        else if (ext == ".woff2") type = "font/woff2";
        else if (ext == ".ttf") type = "font/ttf";
        else if (ext == ".txt") type = "text/plain";
        else if (ext == ".xml") type = "application/xml";
        webkit_uri_scheme_request_finish(request, stream, static_cast<gint64>(length), type);
        g_object_unref(stream);
    }
    catch (...)
    {
        logEvent("webhost", "callback_exception");
        webkit_uri_scheme_request_finish_error(request, g_error_new_literal(G_IO_ERROR, G_IO_ERROR_FAILED, "plugin resource lookup failed"));
    }
}

WebHost* createWebHost(void* nativeParentHandle, const std::string& userDataDir)
{
    const Window parent = nativeParentHandle
        ? static_cast<Window>(reinterpret_cast<uintptr_t>(nativeParentHandle))
        : 0;
    auto* host = new WebHostLinux(parent, userDataDir);
    if (!host->isUsable())
    {
        delete host;
        return nullptr;
    }
    return host;
}
}

#endif
