#include "host_service.hxx"

#include "command_engine.hxx"
#include "log.hxx"
#include "mainthread.hxx"
#include "paths.hxx"
#include "protocol_adapter.hxx"

#include <sstream>

namespace pluginhost
{
HostService& HostService::instance()
{
    // Intentionally leaked: the destructor must not run at process exit, after VCL/UNO are torn down.
    static HostService& s = *new HostService;
    return s;
}

std::string HostService::sessionKeyFor(const css::uno::Reference<css::frame::XFrame>& frame, const std::string& pluginId)
{
    css::uno::Reference<css::frame::XModel> model;
    try
    {
        if (frame.is() && frame->getController().is())
            model.set(frame->getController()->getModel(), css::uno::UNO_QUERY);
        if (model.is() && !model->getURL().isEmpty())
            return pluginId + "|" + pathToken(std::string(model->getURL().toUtf8().getStr()));
    }
    catch (...)
    {
        model.clear();
    }

    const void* id = model.get();
    if (!id)
        return pluginId + "|untitled";
    std::ostringstream token;
    token << "unsaved-" << id;
    return pluginId + "|" + token.str();
}

bool HostService::splitSessionKey(const std::string& sessionKey, std::string& pluginId, std::string& documentToken)
{
    const std::string::size_type separator = sessionKey.find('|');
    if (separator == std::string::npos || separator == 0 || separator + 1 >= sessionKey.size()
        || sessionKey.find('|', separator + 1) != std::string::npos)
        return false;
    pluginId = sessionKey.substr(0, separator);
    documentToken = sessionKey.substr(separator + 1);
    return true;
}

WebHost* HostService::createSession(const std::string& sessionKey, Session& s, void* parentHandle, int width, int height)
{
    // The budget already allowed this creation (acquire); a failed browser is destroyed first: two web contexts must not use the same data folder at the same time.
    s.web.reset();
    s.web.reset(createWebHost(parentHandle, s.dataDir));
    if (!s.web)
    {
        logEvent("webhost", "unavailable", sessionKey);
        return nullptr;
    }
    s.createCount++;
    logEvent("webhost", "created", sessionKey + "|count=" + std::to_string(s.createCount));

    // The web view calls this from the GLib loop. Commands touch the document and the single QuickJS
    // runtime, so they run on the LibreOffice main thread with the solar mutex held
    // (src/mainthread.hxx); the page does not wait.
    s.web->setMessageHandler([sessionKey](const std::string& json) {
        postToMainThread([sessionKey, json]() { ProtocolAdapter::instance().onPageMessage(sessionKey, json); });
    });
    // A load failure that recovery could not fix arrives here on the main thread.
    s.web->setFailureHandler([sessionKey](FailureKind kind) {
        postToMainThread([sessionKey, kind]() { HostService::instance().markFailed(sessionKey, kind); });
    });
    s.web->addDocumentScript(ProtocolAdapter::runtimeScriptPath());
    s.web->mapFolder(s.pluginId + ".plugin.invalid", s.installDir);
    s.web->navigate(s.pageUrl);
    s.web->setBounds(0, 0, width, height);
    s.web->setVisible(true);
    s.budget.created();
    return s.web.get();
}

WebHost* HostService::acquire(const std::string& sessionKey, const std::string& pluginId, void* parentHandle,
                              const std::string& pageUrl, const std::string& dataDir, const std::string& installDir,
                              const css::uno::Reference<css::frame::XModel>& model, int width, int height,
                              std::uint64_t& attachmentId)
{
    attachmentId = ++m_lastAttachmentId;
    auto it = m_sessions.find(sessionKey);
    if (it == m_sessions.end())
    {
        Session s;
        s.pageUrl = pageUrl;
        s.dataDir = dataDir;
        s.installDir = installDir;
        s.pluginId = pluginId;
        s.model = model;
        s.attachmentId = attachmentId;
        it = m_sessions.emplace(sessionKey, std::move(s)).first;
        return createSession(sessionKey, it->second, parentHandle, width, height);
    }

    Session& s = it->second;
    s.attachmentId = attachmentId;
    s.model = model;
    switch (s.budget.attach(s.web != nullptr))
    {
        case SessionBudget::Decision::Reattached:
            break;
        case SessionBudget::Decision::Recreate:
            return createSession(sessionKey, s, parentHandle, width, height);
        case SessionBudget::Decision::Closed:
            // Repeated create/load cycles did not bring the page up. Drop the session; the next
            // attach starts from scratch instead of churning another browser immediately.
            logEvent("webhost", "session-closed", sessionKey);
            // The session owns its QuickJS realm; no command can be running because this
            // acquire happens on the LibreOffice main thread between commands.
            CommandEngine::instance().dispose(sessionKey);
            m_sessions.erase(it);
            return nullptr;
    }

    // Reuse: move the existing browser under the new parent. No reload.
    s.web->reparent(parentHandle);
    s.web->setBounds(0, 0, width, height);
    s.web->setVisible(true);
    logEvent("webhost", "reattached", sessionKey);
    return s.web.get();
}

void HostService::release(const std::string& sessionKey, std::uint64_t attachmentId)
{
#if defined(__linux__)
    // UNO disposal can arrive on a remote worker. Defer Linux GTK operations to the UI thread.
    if (!onMainThread())
    {
        postToMainThread([sessionKey, attachmentId]() {
            HostService::instance().parkAttachment(sessionKey, attachmentId);
        });
        return;
    }
#endif
    parkAttachment(sessionKey, attachmentId);
}

void HostService::parkAttachment(const std::string& sessionKey, std::uint64_t attachmentId)
{
    auto it = m_sessions.find(sessionKey);
    if (it == m_sessions.end() || it->second.attachmentId != attachmentId || !it->second.web)
        return;
    it->second.web->setVisible(false);
    it->second.web->reparent(nullptr);
    logEvent("webhost", "hidden", sessionKey);
}

WebHost* HostService::find(const std::string& sessionKey)
{
    auto it = m_sessions.find(sessionKey);
    return it == m_sessions.end() ? nullptr : it->second.web.get();
}

css::uno::Reference<css::frame::XModel> HostService::modelFor(const std::string& sessionKey) const
{
    auto it = m_sessions.find(sessionKey);
    return it == m_sessions.end() ? css::uno::Reference<css::frame::XModel>() : it->second.model;
}

void HostService::markFailed(const std::string& sessionKey, FailureKind kind)
{
    auto it = m_sessions.find(sessionKey);
    if (it == m_sessions.end())
        return;
    it->second.budget.failed();
    // A missing resource and a crashed renderer are different faults. Reporting a 404 as
    // "renderer_failed" blamed the renderer for a bad path and hid the real cause in the log.
    const char* reason = kind == FailureKind::Resource ? "resource-failed" : "renderer_failed";
    logEvent("webhost", reason, sessionKey + "|failures=" + std::to_string(it->second.budget.failures()));
}

std::vector<std::string> HostService::pluginIds() const
{
    std::vector<std::string> ids;
    for (const auto& kv : m_sessions)
        ids.push_back(kv.first);
    return ids;
}
}
