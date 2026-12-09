#pragma once

// Platform-neutral browser host used by PluginPanel.
// Implementations: webhost_win.cxx (WebView2) and webhost_linux.cxx (WebKitGTK/X11).

#include <functional>
#include <string>

namespace pluginhost
{
// Why a session failed. A resource failure means the page itself could not be loaded (missing file,
// bad path, refused resource); a renderer failure means the web process crashed. They must stay
// distinct so the session log reports the real cause instead of blaming the renderer for a 404.
enum class FailureKind
{
    Resource,
    Renderer,
};

class WebHost
{
public:
    using MessageHandler = std::function<void(const std::string& jsonUtf8)>;
    virtual ~WebHost() = default;

    // Opens the page at fileOrHttpUrl. Safe to call before the engine is ready;
    // the navigation is queued.
    virtual bool navigate(const std::string& url) = 0;

    // Sends a JSON message to the page (JS side receives it in the message event).
    virtual void postMessage(const std::string& jsonUtf8) = 0;

    // Positions the browser inside its parent child window (client coordinates).
    virtual void setBounds(int x, int y, int width, int height) = 0;

    virtual void setVisible(bool visible) = 0;

    // Moves the browser under a new native parent handle (stage 3).
    virtual void reparent(void* newParentNativeHandle) = 0;

    virtual void setMessageHandler(MessageHandler handler) = 0;

    // Called when the page could not be loaded after recovery (stage 7 / stage 10b). kind says whether
    // the resource or the renderer was at fault. Runs on the LibreOffice main thread.
    using FailureHandler = std::function<void(FailureKind)>;
    virtual void setFailureHandler(FailureHandler handler) = 0;

    // Serves folder at https://<hostName>/ (read-only, deny cross-origin). Plugin pages are then
    // loaded from an https origin instead of file://, so plugins cannot read each other's files.
    // Must be called before navigate(). Default: no mapping (use file URLs).
    virtual void mapFolder(const std::string& hostName, const std::string& folder)
    {
        (void)hostName;
        (void)folder;
    }

    // Script run before each document's own scripts (the plugin runtime).
    virtual void addDocumentScript(const std::string& scriptPath) = 0;

    // True when the engine has finished initialising and the page is loaded.
    virtual bool isReady() const = 0;
};

// Creates the platform implementation for the given native parent handle.
// Returns nullptr if the platform is not supported or initialisation fails synchronously.
// userDataDir is the per-plugin data folder (profile isolation).
WebHost* createWebHost(void* nativeParentHandle, const std::string& userDataDir);
}
