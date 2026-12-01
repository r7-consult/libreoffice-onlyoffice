#pragma once

#ifndef _WIN32

#include "webhost.hxx"
#include "load_state.hxx"

#include <gtk/gtkx.h>
#include <webkit2/webkit2.h>
#include <X11/Xlib.h>
#include <vector>
#include <deque>
#include <utility>
#include <string>

namespace pluginhost
{
class WebHostLinux final : public WebHost
{
public:
    static constexpr std::size_t kMaxPendingPosts = 128;

    WebHostLinux(Window parent, std::string userDataDir);
    ~WebHostLinux() override;

    bool navigate(const std::string& url) override;
    void postMessage(const std::string& jsonUtf8) override;
    void setBounds(int x, int y, int width, int height) override;
    void setVisible(bool visible) override;
    void reparent(void* newParentNativeHandle) override;
    void setMessageHandler(MessageHandler handler) override;
    void setFailureHandler(FailureHandler handler) override;
    void addDocumentScript(const std::string& scriptPath) override;
    void mapFolder(const std::string& hostName, const std::string& folder) override;
    bool isReady() const override { return m_load.ready(); }
    bool isUsable() const { return m_view != nullptr && (m_plug != nullptr || m_window != nullptr); }

private:
    void createView();
    bool tryPlug(Window parent);
    void showFloating();
    void attachParent(Window parent);
    void destroyView();
    void emitPostMessage(const std::string& jsonUtf8);
    void applyLoadAction(LoadState::Action action, const std::string& url);
    void showFailurePage(const std::string& url);
    void reportFailure();
    std::string mappedUrl(const std::string& url) const;
    static void onScriptMessage(WebKitUserContentManager*, WebKitJavascriptResult*, gpointer);
    static void onLoadChanged(WebKitWebView*, WebKitLoadEvent, gpointer);
    static gboolean onLoadFailed(WebKitWebView*, WebKitLoadEvent, gchar*, GError*, gpointer);
    static void onWebProcessTerminated(WebKitWebView*, WebKitWebProcessTerminationReason, gpointer);
    static void onWidgetDestroyed(GtkWidget*, gpointer);
    static gboolean showFloatingIdle(gpointer);
    static void onJavascriptFinished(GObject*, GAsyncResult*, gpointer);
    static void onUriSchemeRequest(WebKitURISchemeRequest*, gpointer);

    Window m_parent = 0;
    GtkWidget* m_plug = nullptr;
    GtkWidget* m_window = nullptr;
    WebKitWebView* m_view = nullptr;
    WebKitWebContext* m_context = nullptr;
    WebKitUserContentManager* m_content = nullptr;
    std::string m_userDataDir;
    MessageHandler m_onMessage;
    FailureHandler m_onFailure;
    std::vector<std::pair<std::string, std::string>> m_mappings;
    std::deque<std::string> m_pendingPosts;
    LoadState m_load;
    bool m_failurePage = false;
    int m_width = 1;
    int m_height = 1;
    guint m_showIdle = 0;
};

static_assert(WebHostLinux::kMaxPendingPosts == 128, "Linux pending post cap must remain 128");
}

#endif
