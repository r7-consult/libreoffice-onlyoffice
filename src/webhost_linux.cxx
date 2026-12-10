#ifndef _WIN32

#include "webhost_linux.hxx"

#include "log.hxx"
#include "paths.hxx"

#include <X11/Xlib.h>
#include <gdk/gdkx.h>
#include <cmath>
#include <fstream>
#include <filesystem>
#include <cstring>
#include <sstream>
#include <string_view>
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

std::string pluginHost(std::string_view uri)
{
    constexpr std::string_view prefix = "pluginhost://";
    if (uri.substr(0, prefix.size()) != prefix)
        return {};
    uri.remove_prefix(prefix.size());
    return std::string(uri.substr(0, uri.find('/')));
}

std::filesystem::path pluginFile(const std::string& root, const std::string& relative)
{
    if (root.empty())
        return {};
    std::error_code ec;
    const auto canonicalRoot = std::filesystem::canonical(root, ec);
    if (ec)
        return {};
    const auto file = std::filesystem::canonical(canonicalRoot / relative, ec);
    if (ec || file.string().rfind((canonicalRoot / "").string(), 0) != 0 ||
        !std::filesystem::is_regular_file(file, ec))
        return {};
    return file;
}

bool isModalHtmlPath(std::string_view path)
{
    while (!path.empty())
    {
        const auto slash = path.find('/');
        const auto part = path.substr(0, slash);
        if (part.empty() || part == "." || part == ".." ||
            part.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.") !=
                std::string_view::npos)
            return false;
        if (slash == std::string_view::npos)
        {
            const auto dot = part.rfind('.');
            return dot != std::string_view::npos &&
                   (part.substr(dot) == ".html" || part.substr(dot) == ".htm");
        }
        path.remove_prefix(slash + 1);
    }
    return false;
}

// Serializes one object property to JSON text. Returns "" when the property is missing, cannot be
// serialized, or its serialized form exceeds the cap. Used to relay parent->child command payloads.
std::string jscJsonField(JSCValue* message, const char* key, gsize limit)
{
    g_autoptr(JSCValue) field = jsc_value_object_get_property(message, key);
    if (!field)
        return {};
    g_autofree char* json = jsc_value_to_json(field, 0);
    if (!json)
        return {};
    const auto size = std::strlen(json);
    if (size == 0 || size > limit || !g_utf8_validate(json, size, nullptr))
        return {};
    return std::string(json, size);
}

// Only the self-contained HTML form is loaded. Inline script and style allow its
// controls to work while the remote plugin SDK and all subresources stay blocked.
constexpr const char* kModalCsp =
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
    "frame-src 'none'; form-action 'none'; base-uri 'none'";

// First GTK response id for plugin-supplied dialog buttons; button i uses kModalButtonBase + i.
constexpr int kModalButtonBase = 100;

// Shipped with the dialog page before its own scripts. It gives the page the minimal ONLYOFFICE
// plugin surface the dialog UI uses: attachEvent, sendToPlugin (-> parent handle event), tr, init
// dispatch and a theme passthrough. No document APIs, no message handlers other than pluginModal.
constexpr const char* kModalChildShim =
    "(function(){"
    "if(!window.chrome)window.chrome={};"
    "if(!window.chrome.webview)window.chrome.webview={};"
    "var w=window.chrome.webview, ev={}, pm=window.webkit&&window.webkit.messageHandlers&&window.webkit.messageHandlers.pluginModal;"
    "function dispatch(m){if(!m||typeof m!=='object')return;if(m.type==='command'){var l=(ev[m.event]||[]).slice();for(var i=0;i<l.length;i++){try{l[i](m.data)}catch(e){}}}"
    "else if(m.type==='init'){if(Asc.plugin.init)Asc.plugin.init(m.data);fire('onWindowReady')}}"
    "function fire(n,d){var l=(ev[n]||[]).slice();for(var i=0;i<l.length;i++){try{l[i](d)}catch(e){}}}"
    "w._dispatch=dispatch;"
    "var Asc=window.Asc=window.Asc||{};var p=Asc.plugin=Asc.plugin||{};"
    "p.tr=p.tr||function(t){return t};"
    "p.attachEvent=function(n,h){(ev[n]=ev[n]||[]).push(h)};"
    "p.detachEvent=function(n,h){var l=ev[n]||[];ev[n]=l.filter(function(x){return x!==h})};"
    "p.sendToPlugin=function(n,d){if(pm)pm.postMessage(JSON.stringify({type:'event',event:String(n),data:d===undefined?null:d}))};"
    "p.onTranslate=p.onTranslate||function(){};"
    "p.theme=p.theme||undefined;"
    "})();";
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
    g_signal_connect(m_context, "download-started",
        G_CALLBACK(+[](WebKitWebContext*, WebKitDownload* download, gpointer data) {
            const auto* self = static_cast<WebHostLinux*>(data);
            if (self->m_modalView && webkit_download_get_web_view(download) == self->m_modalView)
                webkit_download_cancel(download);
        }), this);
    WebKitSecurityManager* security = webkit_web_context_get_security_manager(m_context);
    webkit_security_manager_register_uri_scheme_as_secure(security, "pluginhost");
    webkit_security_manager_register_uri_scheme_as_display_isolated(security, "pluginhost");
    m_content = webkit_user_content_manager_new();
    webkit_user_content_manager_register_script_message_handler(m_content, "pluginhost");
    g_signal_connect(m_content, "script-message-received::pluginhost", G_CALLBACK(onScriptMessage), this);
    g_signal_connect(m_content, "script-message-received::pluginModal", G_CALLBACK(onModalMessage), this);
    webkit_user_content_manager_register_script_message_handler(m_content, "pluginModal");
    WebKitUserScript* script = webkit_user_script_new(
        // Top frame only: the document bridge answers for one plugin session. A same-origin
        // subframe would otherwise inherit callCommand/executeMethod and could act as the plugin.
        bridgeScript(), WEBKIT_USER_CONTENT_INJECT_TOP_FRAME,
        WEBKIT_USER_SCRIPT_INJECT_AT_DOCUMENT_START, nullptr, nullptr);
    webkit_user_content_manager_add_script(m_content, script);
    webkit_user_script_unref(script);
    m_view = WEBKIT_WEB_VIEW(g_object_new(WEBKIT_TYPE_WEB_VIEW, "web-context", m_context,
                                          "user-content-manager", m_content, nullptr));
    g_signal_connect(m_view, "load-changed", G_CALLBACK(onLoadChanged), this);
    g_signal_connect(m_view, "load-failed", G_CALLBACK(onLoadFailed), this);
    g_signal_connect(m_view, "web-process-terminated", G_CALLBACK(onWebProcessTerminated), this);
    g_signal_connect(m_view, "notify::uri",
        G_CALLBACK(+[](GObject*, GParamSpec*, gpointer data) {
            static_cast<WebHostLinux*>(data)->finishModal(ModalResult::Silent);
        }), this);
}

bool WebHostLinux::tryPlug(Window parent)
{
    if (!parent || !m_view)
        return false;
    // On 7.5.3.2 the sidebar can expose an XID for an ordinary VCL window.
    // gtk_plug_new() already attempts the attachment: checking afterwards
    // creates and destroys a spurious GTK toplevel. Only embed in a known,
    // in-process GtkSocket; otherwise keep the detached plugin window.
    auto* window = gdk_x11_window_lookup_for_display(gdk_display_get_default(), parent);
    gpointer widget = nullptr;
    if (window)
        gdk_window_get_user_data(window, &widget);
    if (!GTK_IS_SOCKET(widget))
    {
        logEvent("webhost", "plug-rejected", "parent is not a GtkSocket");
        return false;
    }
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
    g_signal_connect(plug, "hide", G_CALLBACK(onParentHidden), this);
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
    g_signal_connect(m_window, "hide", G_CALLBACK(onParentHidden), this);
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
    finishModal(ModalResult::Silent);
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
    {
        g_signal_handlers_disconnect_by_data(m_content, this);
        g_object_unref(m_content);
    }
    m_content = nullptr;
    if (m_context)
    {
        g_signal_handlers_disconnect_by_data(m_context, this);
        g_object_unref(m_context);
    }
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
    finishModal(ModalResult::Silent);
    // start() clears readiness now, so a message posted right after this call is queued for the new
    // page. takeAttempt() runs the load (or a recovery load) when an attempt is left for this URL.
    m_load.start(url);
    m_pendingLoadError.clear();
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
            source.c_str(), WEBKIT_USER_CONTENT_INJECT_TOP_FRAME,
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
    // script-message-received lends result for the duration of this callback.
    JSCValue* value = webkit_javascript_result_get_js_value(result);
    gchar* text = jsc_value_to_string(value);
    // The injected runtime also runs on the host's fallback HTML. That page is not a plugin.
    if (!self->m_failurePage && text && self->m_onMessage)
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
}

void WebHostLinux::onModalMessage(WebKitUserContentManager*, WebKitJavascriptResult* result, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    auto* value = webkit_javascript_result_get_js_value(result);
    if (!jsc_value_is_string(value))
        return;
    g_autoptr(GBytes) bytes = jsc_value_to_string_as_bytes(value);
    gsize length = 0;
    const auto* raw = static_cast<const char*>(g_bytes_get_data(bytes, &length));
    if (!raw || length == 0 || length > 4096 || memchr(raw, '\0', length))
        return;
    g_autofree char* text = g_strndup(raw, length);
    g_autoptr(JSCValue) message = jsc_value_new_from_json(jsc_value_get_context(value), text);
    if (!message || !jsc_value_is_object(message))
        return;
    g_autoptr(JSCValue) number = jsc_value_object_get_property(message, "id");
    if (!jsc_value_is_number(number))
        return;
    const double requestedId = jsc_value_to_double(number);
    if (!(requestedId >= 1 && requestedId <= 9007199254740991.0 && std::floor(requestedId) == requestedId))
        return;
    const auto id = static_cast<std::uint64_t>(requestedId);
    try
    {
        auto stringField = [message](const char* key, gsize limit) -> std::string {
            g_autoptr(JSCValue) field = jsc_value_object_get_property(message, key);
            if (!jsc_value_is_string(field))
                return {};
            g_autoptr(GBytes) contents = jsc_value_to_string_as_bytes(field);
            gsize size = 0;
            const auto* data = static_cast<const char*>(g_bytes_get_data(contents, &size));
            if (!size || size > limit || !g_utf8_validate(data, size, nullptr))
                return {};
            return std::string(data, size);
        };
        // "command" is 7 bytes: a 5-byte cap silently dropped every parent->child command
        // (onReportPageData) while still accepting "show" and "close".
        const auto action = stringField("action", 16);
        if (action == "close" && self->m_modalId == id)
        {
            self->finishModal(ModalResult::Cancel);
            return;
        }
        if (action == "command" && self->m_modalId == id)
        {
            // Parent -> child: forward the payload to the dialog page's attachEvent handler.
            // runtime.js PluginWindow.command posts {action:"command", id, name, data}.
            auto name = stringField("name", 128);
            if (name.empty())
                name = stringField("event", 128);
            const auto inner = jscJsonField(message, "data", 1024 * 1024);
            // Upstream commands may omit `data` entirely (e.g. winReport.command(
            // "onReportWindowClosed")); deliver those as JSON null instead of dropping them.
            if (!name.empty() && self->m_modalView)
            {
                self->postModalEvent(name, inner.empty() ? std::string("null") : inner);
                return;
            }
            return;
        }
        if (action == "show")
        {
            std::vector<std::string> buttons;
            bool isModal = true;
            int width = 450;
            int height = 380;
            g_autoptr(JSCValue) buttonsValue = jsc_value_object_get_property(message, "buttons");
            if (jsc_value_is_array(buttonsValue))
            {
                g_autoptr(JSCValue) lengthValue = jsc_value_object_get_property(buttonsValue, "length");
                const auto rawCount = jsc_value_is_number(lengthValue) ? jsc_value_to_int32(lengthValue) : 0;
                const auto count = std::min<int>(rawCount, 2);
                for (int i = 0; i < count; ++i)
                {
                    // runtime.js sends [{text, primary}, ...]; a plain string element is also
                    // accepted for older callers. The array order is the button order, so the
                    // primary flag is implicit in index 0 and need not be parsed here.
                    g_autoptr(JSCValue) element = jsc_value_object_get_property_at_index(buttonsValue, i);
                    g_autoptr(JSCValue) label = nullptr;
                    if (jsc_value_is_object(element))
                        label = jsc_value_object_get_property(element, "text");
                    else if (jsc_value_is_string(element))
                        label = static_cast<JSCValue*>(g_object_ref(element));
                    if (!label || !jsc_value_is_string(label))
                    {
                        buttons.clear();
                        break;
                    }
                    g_autoptr(GBytes) contents = jsc_value_to_string_as_bytes(label);
                    gsize size = 0;
                    const auto* data = static_cast<const char*>(g_bytes_get_data(contents, &size));
                    if (!size || size > 160 || !g_utf8_validate(data, size, nullptr))
                    {
                        buttons.clear();
                        break;
                    }
                    buttons.emplace_back(data, size);
                }
            }
            g_autoptr(JSCValue) modalValue = jsc_value_object_get_property(message, "isModal");
            if (jsc_value_is_boolean(modalValue))
                isModal = jsc_value_to_boolean(modalValue);
            g_autoptr(JSCValue) sizeValue = jsc_value_object_get_property(message, "size");
            g_autoptr(JSCValue) sizeLength = jsc_value_object_get_property(sizeValue, "length");
            if (jsc_value_is_array(sizeValue) && jsc_value_is_number(sizeLength) &&
                jsc_value_to_int32(sizeLength) == 2)
            {
                const auto w = jsc_value_object_get_property_at_index(sizeValue, 0);
                const auto h = jsc_value_object_get_property_at_index(sizeValue, 1);
                if (jsc_value_is_number(w) && jsc_value_is_number(h))
                {
                    const auto wv = jsc_value_to_double(w);
                    const auto hv = jsc_value_to_double(h);
                    if (wv >= 100 && wv <= 4000 && hv >= 100 && hv <= 4000)
                    {
                        width = static_cast<int>(wv);
                        height = static_cast<int>(hv);
                    }
                }
            }
            if (self->showModal(id, stringField("url", 2048), stringField("title", 160),
                                buttons, isModal, width, height))
                return;
        }
    }
    catch (...)
    {
        logEvent("webhost", "callback_exception", "plugin modal");
    }
    self->postModalResult(id, ModalResult::Error);
}

bool WebHostLinux::showModal(std::uint64_t id, const std::string& url,
                            const std::string& title, const std::vector<std::string>& buttons,
                            bool isModal, int width, int height)
{
    auto* parent = m_plug ? m_plug : m_window;
    if (m_modalDialog || !m_load.ready() || m_failurePage || !m_view || !parent ||
        !gtk_widget_is_visible(parent) || title.empty() || buttons.empty() || buttons.size() > 2 ||
        width < 100 || height < 100)
        return false;
    const std::string host = pluginHost(url);
    const char* ownerUri = webkit_web_view_get_uri(m_view);
    if (host.empty() || !ownerUri || pluginHost(ownerUri) != host ||
        pluginHost(mappedUrl(m_load.currentUrl())) != host)
        return false;
    const auto pathOffset = std::string_view("pluginhost://").size() + host.size() + 1;
    if (url.size() <= pathOffset)
        return false;
    const std::string relative = url.substr(pathOffset);
    if (!isModalHtmlPath(relative))
        return false;
    const auto file = pluginFile(mappedRoot(host), relative);
    if (file.extension() != ".html" && file.extension() != ".htm")
        return false;

    auto* viewClass = G_OBJECT_GET_CLASS(m_view);
    if (!g_object_class_find_property(viewClass, "default-content-security-policy"))
        return false;
    // The dialog page is a full ONLYOFFICE plugin page. It needs the attachEvent/sendToPlugin/init
    // shim and the parent page's channel, but never the document bridge (that stays on the parent's
    // content manager). The shim is small, local and mirrors the SDK surface the report page uses.
    auto* content = webkit_user_content_manager_new();
    webkit_user_content_manager_register_script_message_handler(content, "pluginModal");
    g_signal_connect(content, "script-message-received::pluginModal",
        G_CALLBACK(onModalChildMessage), this);
    auto* script = webkit_user_script_new(kModalChildShim,
        WEBKIT_USER_CONTENT_INJECT_TOP_FRAME, WEBKIT_USER_SCRIPT_INJECT_AT_DOCUMENT_START, nullptr, nullptr);
    webkit_user_content_manager_add_script(content, script);
    webkit_user_script_unref(script);
    auto* settings = webkit_settings_new_with_settings("enable-html5-local-storage", TRUE,
        "enable-hyperlink-auditing", FALSE, "enable-media-stream", FALSE, "enable-webrtc", FALSE, nullptr);
    // Sharing the context keeps the plugin's origin storage. A separate content manager
    // with no message handlers prevents the form from acquiring the document bridge.
    auto* view = WEBKIT_WEB_VIEW(g_object_new(WEBKIT_TYPE_WEB_VIEW, "web-context", m_context,
        "user-content-manager", content, "settings", settings, "default-content-security-policy", kModalCsp, nullptr));
    m_modalContent = content; // strong ref; released in finishModal
    g_object_unref(settings);

    m_modalUrl = url;
    m_modalId = id;
    m_modalNavigationAccepted = false;
    m_modalIsModal = isModal;
    m_modalButtonDelivered = false;
    m_modalView = view;
    m_modalDialog = gtk_dialog_new();
    gtk_window_set_title(GTK_WINDOW(m_modalDialog), title.c_str());
    gtk_window_set_transient_for(GTK_WINDOW(m_modalDialog), GTK_WINDOW(parent));
    gtk_window_set_modal(GTK_WINDOW(m_modalDialog), isModal ? TRUE : FALSE);
    gtk_window_set_default_size(GTK_WINDOW(m_modalDialog), width, height);
    gtk_window_set_resizable(GTK_WINDOW(m_modalDialog), FALSE);
    // Buttons are added in the order the plugin listed them, so button 0 is the primary action.
    // Explicit response ids (100, 101) instead of GTK_RESPONSE_OK arithmetic, which is negative and
    // collides with GTK's own cancel/delete ids.
    for (std::size_t i = 0; i < buttons.size(); ++i)
        gtk_dialog_add_button(GTK_DIALOG(m_modalDialog), buttons[i].c_str(),
                              static_cast<gint>(kModalButtonBase) + static_cast<gint>(i));
    gtk_box_pack_start(GTK_BOX(gtk_dialog_get_content_area(GTK_DIALOG(m_modalDialog))),
                       GTK_WIDGET(view), TRUE, TRUE, 0);
    g_signal_connect(m_modalDialog, "response", G_CALLBACK(+[](GtkDialog*, gint response, gpointer data) {
        auto* self = static_cast<WebHostLinux*>(data);
        if (response >= static_cast<gint>(kModalButtonBase) &&
            response < static_cast<gint>(kModalButtonBase) + 2)
        {
            // A non-modal report window needs one more parent->child round-trip: upstream replies to
            // the button with onReportWindowClosed, applies the result and calls close(). Tear it down
            // here only if the plugin never closes it.
            if (!self->m_modalIsModal && !self->m_modalButtonDelivered)
            {
                self->m_modalButtonDelivered = true;
                self->postModalResult(self->m_modalId, ModalResult::Button,
                                      response - static_cast<gint>(kModalButtonBase));
            }
            else
                self->finishModal(ModalResult::Button, response - static_cast<gint>(kModalButtonBase));
        }
        else
            self->finishModal(ModalResult::Cancel);
    }), this);
    // The parent page's loaded event says nothing about the child form or its accessibility tree.
    g_signal_connect(view, "load-changed",
        G_CALLBACK(+[](WebKitWebView* webView, WebKitLoadEvent event, gpointer userData) {
            if (event == WEBKIT_LOAD_STARTED || event == WEBKIT_LOAD_FINISHED)
                logEvent("webhost", event == WEBKIT_LOAD_STARTED ? "modal-load-started" : "modal-load-finished");
            if (event == WEBKIT_LOAD_FINISHED)
                WebHostLinux::postModalInit(webView);
        }), this);
    g_signal_connect(view, "decide-policy", G_CALLBACK(onModalPolicy), this);
    g_signal_connect(view, "permission-request",
        G_CALLBACK(+[](WebKitWebView*, WebKitPermissionRequest* request, gpointer) -> gboolean {
            webkit_permission_request_deny(request);
            return TRUE;
        }), nullptr);
    g_signal_connect(view, "load-failed",
        G_CALLBACK(+[](WebKitWebView*, WebKitLoadEvent, gchar*, GError*, gpointer data) -> gboolean {
            static_cast<WebHostLinux*>(data)->finishModal(ModalResult::Error);
            return TRUE;
        }), this);
    g_signal_connect(view, "web-process-terminated",
        G_CALLBACK(+[](WebKitWebView*, WebKitWebProcessTerminationReason, gpointer data) {
            static_cast<WebHostLinux*>(data)->finishModal(ModalResult::Error);
        }), this);
    gtk_widget_show_all(m_modalDialog);
    gtk_widget_grab_focus(GTK_WIDGET(view));
    webkit_web_view_load_uri(view, m_modalUrl.c_str());
    return true;
}

gboolean WebHostLinux::onModalPolicy(WebKitWebView*, WebKitPolicyDecision* decision,
                                    WebKitPolicyDecisionType type, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    if (type == WEBKIT_POLICY_DECISION_TYPE_NAVIGATION_ACTION && !self->m_modalNavigationAccepted)
    {
        auto* action = webkit_navigation_policy_decision_get_navigation_action(
            WEBKIT_NAVIGATION_POLICY_DECISION(decision));
        auto* request = webkit_navigation_action_get_request(action);
        const char* method = webkit_uri_request_get_http_method(request);
        if (g_strcmp0(webkit_uri_request_get_uri(request), self->m_modalUrl.c_str()) == 0 &&
            (!method || g_strcmp0(method, "GET") == 0))
        {
            self->m_modalNavigationAccepted = true;
            webkit_policy_decision_use(decision);
            return TRUE;
        }
    }
    if (type == WEBKIT_POLICY_DECISION_TYPE_RESPONSE)
    {
        auto* response = WEBKIT_RESPONSE_POLICY_DECISION(decision);
        if (webkit_response_policy_decision_is_main_frame_main_resource(response) &&
            webkit_response_policy_decision_is_mime_type_supported(response) &&
            g_strcmp0(webkit_uri_request_get_uri(webkit_response_policy_decision_get_request(response)),
                      self->m_modalUrl.c_str()) == 0)
        {
            webkit_policy_decision_use(decision);
            return TRUE;
        }
        webkit_policy_decision_ignore(decision);
        self->finishModal(ModalResult::Error);
        return TRUE;
    }
    webkit_policy_decision_ignore(decision);
    return TRUE;
}

void WebHostLinux::finishModal(ModalResult result, int button)
{
    auto* dialog = std::exchange(m_modalDialog, nullptr);
    if (!dialog)
        return;
    const auto id = std::exchange(m_modalId, 0);
    g_signal_handlers_disconnect_by_data(m_modalView, this);
    g_signal_handlers_disconnect_by_data(dialog, this);
    if (m_modalContent)
    {
        g_signal_handlers_disconnect_by_data(m_modalContent, this);
        g_object_unref(m_modalContent);
        m_modalContent = nullptr;
    }
    gtk_widget_destroy(dialog);
    m_modalView = nullptr;
    m_modalUrl.clear();
    if (result != ModalResult::Silent)
    {
        auto* parent = m_plug ? m_plug : m_window;
        if (m_view && parent && gtk_widget_is_visible(parent))
            gtk_widget_grab_focus(GTK_WIDGET(m_view));
        postModalResult(id, result, button);
    }
}

void WebHostLinux::postModalResult(std::uint64_t id, ModalResult result, int button)
{
    if (!m_view || !m_load.ready() || m_failurePage)
        return;
    const std::string field = "\"id\":" + std::to_string(id);
    if (result == ModalResult::Error)
        emitPostMessage("{\"type\":\"modalError\"," + field + "}");
    else
        emitPostMessage("{\"type\":\"modalClosed\"," + field +
                        (result == ModalResult::Button ? ",\"button\":" + std::to_string(button) + "}"
                                                       : ",\"button\":-1}"));
}

namespace
{
std::string quoteAsciiName(const std::string& name)
{
    std::string quoted = "\"";
    for (unsigned char c : name)
    {
        if (c == '"' || c == '\\')
        {
            quoted += '\\';
            quoted += static_cast<char>(c);
        }
        else if (c < 0x20)
            quoted += ' ';
        else
            quoted += static_cast<char>(c);
    }
    quoted += '"';
    return quoted;
}
}

void WebHostLinux::postModalEvent(const std::string& name, const std::string& dataJson)
{
    // Runs in the dialog page (m_modalView): its shim exposes window.chrome.webview._dispatch.
    if (!m_modalView)
        return;
    const std::string script = "if(window.chrome&&window.chrome.webview&&window.chrome.webview._dispatch)"
        "{window.chrome.webview._dispatch({type:'command',event:" + quoteAsciiName(name) + ",data:" + dataJson + "});}";
    webkit_web_view_run_javascript(m_modalView, script.c_str(), nullptr, nullptr, nullptr);
}

void WebHostLinux::postModalInit(WebKitWebView* view)
{
    webkit_web_view_run_javascript(view, "if(window.chrome&&window.chrome.webview"
        "&&window.chrome.webview._dispatch)window.chrome.webview._dispatch"
        "({type:'init',data:{}});", nullptr, nullptr, nullptr);
}

void WebHostLinux::onModalChildMessage(WebKitUserContentManager*, WebKitJavascriptResult* result, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    auto* value = webkit_javascript_result_get_js_value(result);
    if (!jsc_value_is_string(value))
        return;
    g_autoptr(GBytes) bytes = jsc_value_to_string_as_bytes(value);
    gsize length = 0;
    const auto* raw = static_cast<const char*>(g_bytes_get_data(bytes, &length));
    if (!raw || length == 0 || length > 1024 * 1024 || memchr(raw, '\0', length))
        return;
    g_autofree char* text = g_strndup(raw, length);
    g_autoptr(JSCValue) message = jsc_value_new_from_json(jsc_value_get_context(value), text);
    if (!message || !jsc_value_is_object(message))
        return;
    try
    {
        g_autoptr(JSCValue) type = jsc_value_object_get_property(message, "type");
        g_autoptr(JSCValue) event = jsc_value_object_get_property(message, "event");
        if (!jsc_value_is_string(type) || !jsc_value_is_string(event) || self->m_modalId == 0)
            return;
        g_autofree char* typeText = jsc_value_to_string(type);
        if (g_strcmp0(typeText, "event") != 0)
            return;
        g_autofree char* eventText = jsc_value_to_string(event);
        const std::string name = eventText ? eventText : "";
        const auto inner = jscJsonField(message, "data", 1024 * 1024);
        if (name.empty() || name.size() > 128 || inner.empty() || !self->m_view)
            return;
        self->emitPostMessage("{\"type\":\"modalEvent\",\"id\":" + std::to_string(self->m_modalId) +
                              ",\"event\":" + quoteAsciiName(name) + ",\"data\":" + inner + "}");
    }
    catch (...)
    {
        logEvent("webhost", "callback_exception", "plugin modal child");
    }
}

void WebHostLinux::onLoadChanged(WebKitWebView* view, WebKitLoadEvent event, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    if (self->m_failurePage)
        return;
    if (event == WEBKIT_LOAD_STARTED)
    {
        self->finishModal(ModalResult::Silent);
        // The signal carries no attempt number: the load of the current attempt is starting.
        self->m_load.started(self->m_load.currentUrl(), self->m_load.attempt());
        // A new attempt is starting; the previous attempt's recorded error no longer applies.
        self->m_pendingLoadError.clear();
    }
    else if (event == WEBKIT_LOAD_FINISHED)
    {
        // A navigation that already failed (a missing custom-scheme resource) is not a successful
        // load, even though WebKitGTK also reports it finished. The recorded error decides: spend the
        // remaining recovery budget (the session fails when it is spent) instead of logging "loaded".
        if (!self->m_pendingLoadError.empty())
        {
            self->m_pendingLoadError.clear();
            std::string url = self->m_load.currentUrl();
            int attempt = self->m_load.attempt();
            self->applyLoadAction(self->m_load.loadFailed(url, attempt), url, FailureKind::Resource);
            return;
        }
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
    self->finishModal(ModalResult::Silent);
    std::string details = "event=" + std::to_string(static_cast<int>(event));
    if (failingUri)
        details += " uri=" + std::string(failingUri);
    if (error && error->message)
        details += " error=" + std::string(error->message);
    logEvent("webhost", "load-failed", details);
    // The GError is the resource outcome of this navigation. Record it so a LOAD_FINISHED of the same
    // navigation is not mistaken for success; onLoadChanged consumes it.
    self->m_pendingLoadError = error && error->message ? error->message : "load failed";
    // Bounded recovery: one more load, then the session fails. Previously the URL was requeued and
    // never started, so the panel stayed blank.
    std::string url = self->m_load.currentUrl();
    int attempt = self->m_load.attempt();
    // A missing/unservable resource is not a renderer crash; classify it so the log and budget say so.
    self->applyLoadAction(self->m_load.loadFailed(url, attempt), url, FailureKind::Resource);
    // The host owns recovery for this view. Propagating load-failed lets WebKit's
    // default handler navigate to its stock error page over our retry or failure HTML.
    return TRUE;
}

void WebHostLinux::onWebProcessTerminated(WebKitWebView*, WebKitWebProcessTerminationReason reason, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    self->finishModal(ModalResult::Silent);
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
    self->applyLoadAction(action, url, FailureKind::Renderer);
}

// The state reserved the load itself (attempt numbering included); this only starts that load.
void WebHostLinux::applyLoadAction(LoadState::Action action, const std::string& url, FailureKind kind)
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
            reportFailure(kind);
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
        "<p>Could not display the following plugin page:</p>"
        "<p style=\"color:#666;word-break:break-all\">" + escaped + "</p>"
        "<p>Close and reopen the Plugin Host deck to try again. Details are in the plugin log.</p>"
        "</body>";
    m_failurePage = true;
    logEvent("webhost", "failure-page", url);
    webkit_web_view_load_html(m_view, html.c_str(), "pluginhost://error");
}

void WebHostLinux::reportFailure(FailureKind kind)
{
    if (!m_onFailure)
        return;
    try
    {
        m_onFailure(kind);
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
    self->finishModal(ModalResult::Silent);
    if (widget == self->m_plug)
        self->m_plug = nullptr;
    if (widget == self->m_window)
        self->m_window = nullptr;
}

void WebHostLinux::onParentHidden(GtkWidget*, gpointer data)
{
    static_cast<WebHostLinux*>(data)->finishModal(ModalResult::Cancel);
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

std::string WebHostLinux::mappedRoot(const std::string& host) const
{
    for (const auto& mapping : m_mappings)
        if (mapping.first == host)
            return mapping.second;
    return {};
}

void WebHostLinux::onUriSchemeRequest(WebKitURISchemeRequest* request, gpointer data)
{
    auto* self = static_cast<WebHostLinux*>(data);
    auto fail = [request](GIOErrorEnum code, const char* message) {
        GError* error = g_error_new_literal(G_IO_ERROR, code, message);
        webkit_uri_scheme_request_finish_error(request, error);
        g_error_free(error);
    };
    const char* uri = webkit_uri_scheme_request_get_uri(request);
    const char* pathPart = webkit_uri_scheme_request_get_path(request);
    if (!uri || !pathPart)
    {
        fail(G_IO_ERROR_NOT_FOUND, "invalid plugin URI");
        return;
    }
    try
    {
        const bool modal = self->m_modalView && webkit_uri_scheme_request_get_web_view(request) == self->m_modalView;
        if (modal && self->m_modalUrl != uri)
        {
            fail(G_IO_ERROR_PERMISSION_DENIED, "unexpected modal resource");
            return;
        }
        const auto root = self->mappedRoot(pluginHost(uri));
        if (root.empty())
        {
            fail(G_IO_ERROR_NOT_FOUND, "unknown plugin host");
            return;
        }
        g_autofree char* unescapedPath = g_uri_unescape_segment(pathPart, nullptr, nullptr);
        if (!unescapedPath)
        {
            fail(G_IO_ERROR_INVALID_ARGUMENT, "invalid plugin URI escape");
            return;
        }
        const std::string decodedPath(unescapedPath);
        const std::string relative = !decodedPath.empty() && decodedPath[0] == '/' ? decodedPath.substr(1) : decodedPath;
        const auto candidate = pluginFile(root, relative);
        if (candidate.empty() || (modal && candidate.extension() != ".html" && candidate.extension() != ".htm"))
        {
            fail(G_IO_ERROR_NOT_FOUND, "plugin resource not found");
            return;
        }
        gchar* contents = nullptr;
        gsize length = 0;
        if (!g_file_get_contents(candidate.c_str(), &contents, &length, nullptr))
        {
            fail(G_IO_ERROR_NOT_FOUND, "plugin resource not found");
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
        fail(G_IO_ERROR_FAILED, "plugin resource lookup failed");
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
