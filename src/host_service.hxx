#pragma once

// Owns plugin browser sessions for the life of the process.
//
// A session is kept while the panel is hidden (detach) and shown again on the same page on reattach.
// A browser whose page cannot be shown fails its session; the next acquire rebuilds it while the
// SessionBudget allows, then drops the session so the next attach starts a fresh one.

#include "session_budget.hxx"
#include "webhost.hxx"

#include <com/sun/star/frame/XFrame.hpp>
#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/uno/XComponentContext.hpp>

#include <cstdint>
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

    // pluginId|document. A saved model uses its URL. An unsaved model keeps one pointer token for its life.
    static std::string sessionKeyFor(const css::uno::Reference<css::frame::XFrame>& frame, const std::string& pluginId);
    static bool splitSessionKey(const std::string& sessionKey, std::string& pluginId, std::string& documentToken);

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

    // Returns the session browser for sessionKey, creating it on first use. Null when the browser could
    // not be created or the session is closed after repeated load failures.
    // parentHandle is the native handle of the panel's child window (HWND on Windows).
    // pluginId is the package id used for config and the virtual host. model is the document
    // that later commands must edit, including when another document is active.
    WebHost* acquire(const std::string& sessionKey, const std::string& pluginId, void* parentHandle,
                     const std::string& pageUrl, const std::string& dataDir, const std::string& installDir,
                     const css::uno::Reference<css::frame::XModel>& model, int width, int height,
                     std::uint64_t& attachmentId);

    // Parks the browser if this attachment is still current. The page keeps running.
    void release(const std::string& sessionKey, std::uint64_t attachmentId);

    WebHost* find(const std::string& sessionKey);

    // Document bound when the session was created. Empty when the session or model is gone.
    css::uno::Reference<css::frame::XModel> modelFor(const std::string& sessionKey) const;

    // Called by the browser when its page could not be loaded after recovery (stage 7 / stage 10b).
    // kind says whether a resource or the renderer was at fault; both spend the same budget.
    void markFailed(const std::string& sessionKey, FailureKind kind);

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
        std::string pluginId; // package id; the map key also contains the document token
        css::uno::Reference<css::frame::XModel> model;
        SessionBudget budget;
        std::uint64_t attachmentId = 0;
        int createCount = 0; // for logs
    };

    WebHost* createSession(const std::string& sessionKey, Session& s, void* parentHandle, int width, int height);
    void parkAttachment(const std::string& sessionKey, std::uint64_t attachmentId);

    mutable std::mutex m_ctxMutex;
    css::uno::Reference<css::uno::XComponentContext> m_ctx;
    std::map<std::string, Session> m_sessions;
    std::uint64_t m_lastAttachmentId = 0; // advanced on the serialized acquire path, even across session erasure
};
}
