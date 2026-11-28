#pragma once

// Owns plugin browser sessions. A session outlives the sidebar panel that shows it:
// PluginPanel attaches the session to its native window and detaches it when the
// panel is destroyed. The page is not reloaded on detach or reattach (stage 3).

#include "webhost.hxx"

#include <com/sun/star/uno/XComponentContext.hpp>

#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

namespace pluginhost
{
class HostService
{
public:
    static HostService& instance();

    // Must be called once from the component factory with the component context.
    // Thread-safe: context() is read from remote and main threads. It returns a copy.
    void setContext(const css::uno::Reference<css::uno::XComponentContext>& ctx)
    {
        std::lock_guard<std::mutex> lock(m_ctxMutex);
        m_ctx = ctx;
    }
    // Sets the context only if none is set yet (the test service must not replace the panel's context).
    void setContextIfEmpty(const css::uno::Reference<css::uno::XComponentContext>& ctx)
    {
        std::lock_guard<std::mutex> lock(m_ctxMutex);
        if (!m_ctx.is())
            m_ctx = ctx;
    }
    css::uno::Reference<css::uno::XComponentContext> context() const
    {
        std::lock_guard<std::mutex> lock(m_ctxMutex);
        return m_ctx;
    }

    // Returns the session browser for pluginId, creating it on first use.
    // parentHandle is the native handle of the panel's child window (HWND on Windows).
    WebHost* acquire(const std::string& pluginId, void* parentHandle, const std::string& pageUrl,
                     const std::string& dataDir, const std::string& installDir, int width, int height);

    // Hides the browser and parks it in a hidden window. The page keeps running.
    void release(const std::string& pluginId);

    WebHost* find(const std::string& pluginId);

    // Called by the browser when its renderer process failed (stage 7).
    void markFailed(const std::string& pluginId);

    // Plugin ids of sessions created so far (for logs and tests).
    std::vector<std::string> pluginIds() const;

private:
    HostService() = default;

    struct Session
    {
        std::unique_ptr<WebHost> web;
        std::string pageUrl;
        std::string dataDir;
        std::string installDir; // served at https://<id>.plugin.invalid/ when the host supports it
        bool failed = false;
        int createCount = 0;
    };

    WebHost* createSession(const std::string& pluginId, Session& s, void* parentHandle, int width, int height);

    mutable std::mutex m_ctxMutex;
    css::uno::Reference<css::uno::XComponentContext> m_ctx;
    std::map<std::string, Session> m_sessions;
};
}
