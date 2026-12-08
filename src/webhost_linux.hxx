#pragma once

#ifndef _WIN32

#include "webhost.hxx"
#include "load_state.hxx"

#include <gtk/gtkx.h>
#include <webkit2/webkit2.h>
#include <X11/Xlib.h>
#include <cstdint>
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
    // Button carries the 0-based index of the pressed dialog button; Cancel covers Escape, the
    // window close box and an explicit plugin close request. Upstream reads 0 = primary (Confirm/
    // Apply & Save) and 1 = cancel.
    enum class ModalResult { Button, Cancel, Error, Silent };

    void createView();
    bool tryPlug(Window parent);
    void showFloating();
    void attachParent(Window parent);
    void destroyView();
    void emitPostMessage(const std::string& jsonUtf8);
    void applyLoadAction(LoadState::Action action, const std::string& url, FailureKind kind);
    void showFailurePage(const std::string& url);
    void reportFailure(FailureKind kind);
    std::string mappedUrl(const std::string& url) const;
    std::string mappedRoot(const std::string& host) const;
    bool showModal(std::uint64_t id, const std::string& url,
                   const std::string& title, const std::vector<std::string>& buttons,
                   bool isModal, int width, int height);
    void finishModal(ModalResult result, int button = 0);
    void postModalResult(std::uint64_t id, ModalResult result, int button = 0);
    void postModalEvent(const std::string& name, const std::string& dataJson);
    static void postModalInit(WebKitWebView* view);
    static void onModalMessage(WebKitUserContentManager*, WebKitJavascriptResult*, gpointer);
    static void onModalChildMessage(WebKitUserContentManager*, WebKitJavascriptResult*, gpointer);
    static gboolean onModalPolicy(WebKitWebView*, WebKitPolicyDecision*, WebKitPolicyDecisionType, gpointer);
    static void onScriptMessage(WebKitUserContentManager*, WebKitJavascriptResult*, gpointer);
    static void onLoadChanged(WebKitWebView*, WebKitLoadEvent, gpointer);
    static gboolean onLoadFailed(WebKitWebView*, WebKitLoadEvent, gchar*, GError*, gpointer);
    static void onWebProcessTerminated(WebKitWebView*, WebKitWebProcessTerminationReason, gpointer);
    static void onWidgetDestroyed(GtkWidget*, gpointer);
    static void onParentHidden(GtkWidget*, gpointer);
    static gboolean showFloatingIdle(gpointer);
    static void onJavascriptFinished(GObject*, GAsyncResult*, gpointer);
    static void onUriSchemeRequest(WebKitURISchemeRequest*, gpointer);

    Window m_parent = 0;
    GtkWidget* m_plug = nullptr;
    GtkWidget* m_window = nullptr;
    WebKitWebView* m_view = nullptr;
    WebKitWebContext* m_context = nullptr;
    WebKitUserContentManager* m_content = nullptr;
    GtkWidget* m_modalDialog = nullptr;
    WebKitWebView* m_modalView = nullptr;
    WebKitUserContentManager* m_modalContent = nullptr;
    std::string m_modalUrl;
    std::uint64_t m_modalId = 0;
    bool m_modalNavigationAccepted = false;
    // Non-modal report windows stay open after a button press: the plugin replies with
    // onReportWindowClosed, applies the result and closes the dialog itself.
    bool m_modalIsModal = true;
    bool m_modalButtonDelivered = false;
    std::string m_userDataDir;
    MessageHandler m_onMessage;
    FailureHandler m_onFailure;
    std::vector<std::pair<std::string, std::string>> m_mappings;
    std::deque<std::string> m_pendingPosts;
    LoadState m_load;
    bool m_failurePage = false;
    // A main-frame resource failure recorded by onLoadFailed for the attempt being loaded.
    // LOAD_FINISHED can arrive for that same navigation (WebKitGTK commits a failed custom-scheme
    // load and still reports it finished), so the recorded error, not the finish, decides the outcome.
    // Cleared by navigate() for a new URL and consumed when a load start or finish handles it.
    std::string m_pendingLoadError;
    int m_width = 1;
    int m_height = 1;
    guint m_showIdle = 0;
};

static_assert(WebHostLinux::kMaxPendingPosts == 128, "Linux pending post cap must remain 128");
}

#endif
