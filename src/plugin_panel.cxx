#include "plugin_panel.hxx"

#include "context_menu.hxx"
#include "host_service.hxx"
#include "log.hxx"
#include "mainthread.hxx"
#include "paths.hxx"
#include "plugin_config.hxx"

#include <com/sun/star/awt/Toolkit.hpp>
#include <com/sun/star/awt/WindowClass.hpp>
#include <com/sun/star/awt/WindowDescriptor.hpp>
#include <com/sun/star/awt/WindowAttribute.hpp>
#include <com/sun/star/awt/XToolkit.hpp>
#include <com/sun/star/awt/XWindowPeer.hpp>
#include <com/sun/star/awt/XSystemDependentWindowPeer.hpp>
#include <com/sun/star/awt/SystemDependentXWindow.hpp>
#include <com/sun/star/awt/PosSize.hpp>
#include <com/sun/star/frame/Desktop.hpp>
#include <com/sun/star/frame/XDesktop.hpp>
#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/lang/SystemDependent.hpp>
#include <com/sun/star/lang/XComponent.hpp>
#include <com/sun/star/ui/UIElementType.hpp>
#include <rtl/process.h>

#include <com/sun/star/awt/XWindowListener.hpp>
#include <com/sun/star/document/DocumentEvent.hpp>
#include <com/sun/star/document/XDocumentEventBroadcaster.hpp>
#include <cppuhelper/implbase1.hxx>
#include <cppuhelper/weakref.hxx>
#include <cstdlib>
#if defined(__linux__)
#include "linux_ui_source.hxx"
#include <com/sun/star/awt/AsyncCallback.hpp>
#include <com/sun/star/awt/XWindow2.hpp>
#include <rtl/ref.hxx>
#endif
#include <filesystem>
#include <utility>
#include <vector>
#include <cstring>
#include <string>
#include <mutex>

#ifdef _WIN32
#include <windows.h>
#endif

namespace pluginhost
{
// Holds panel creation until the document has finished initialising. LibreOffice restores the last
// active sidebar deck while the document is still in its load/new stack; creating WebKit there makes the
// first page load abort the web process (measured, see docs/REVIEW_2026-12-01.md).
class DeferListener : public cppu::WeakImplHelper1<css::document::XDocumentEventListener>
{
public:
    DeferListener(PluginPanel* owner, const css::uno::Reference<css::document::XDocumentEventBroadcaster>& broadcaster)
        : m_owner(css::uno::Reference<css::ui::XUIElement>(owner)), m_broadcaster(broadcaster)
    {
    }
    void SAL_CALL documentEventOccured(const css::document::DocumentEvent& e) override
    {
        const std::string name(e.EventName.toUtf8().getStr());
        if (name != "OnNew" && name != "OnLoad" && name != "OnLoadFinished" && name != "OnLoadDone")
            return;
        logEvent("panel", "defer-ready", name);
        css::uno::Reference<css::ui::XUIElement> owner;
        {
            std::lock_guard<std::mutex> guard(m_mutex);
            owner = m_owner;
        }
        if (owner.is())
            static_cast<PluginPanel*>(owner.get())->finishAttachOnMainThread();
    }
    void SAL_CALL disposing(const css::lang::EventObject&) override
    {
        std::lock_guard<std::mutex> guard(m_mutex);
        m_owner.clear();
        m_broadcaster.clear();
    }
    void detach()
    {
        css::uno::Reference<css::document::XDocumentEventBroadcaster> broadcaster;
        {
            std::lock_guard<std::mutex> guard(m_mutex);
            m_owner.clear();
            broadcaster = m_broadcaster;
            m_broadcaster.clear();
        }
        if (broadcaster.is())
            broadcaster->removeDocumentEventListener(this);
    }

private:
    std::mutex m_mutex;
    css::uno::WeakReference<css::ui::XUIElement> m_owner;
    css::uno::Reference<css::document::XDocumentEventBroadcaster> m_broadcaster;
};


using css::awt::WindowDescriptor;
using css::awt::XToolkit2;
using css::awt::XWindow;
using css::awt::XWindowPeer;
using css::uno::Reference;
using css::uno::XComponentContext;
using css::uno::XInterface;
using css::ui::LayoutSize;

namespace
{
// Creates a native child window of the parent panel window.
// Service name "systemchildwindow" is handled in toolkit/source/awt/vclxtoolkit.cxx.
Reference<XWindow> createChildWindow(const Reference<XComponentContext>& ctx, const Reference<XWindow>& parent)
{
    Reference<XWindowPeer> xParentPeer(parent, css::uno::UNO_QUERY);
    if (!xParentPeer.is())
        return {};

    Reference<XToolkit2> xToolkit = css::awt::Toolkit::create(ctx);
    WindowDescriptor aDesc;
    aDesc.Type = css::awt::WindowClass_SIMPLE;
    aDesc.WindowServiceName = "systemchildwindow";
    aDesc.Parent = xParentPeer;
    aDesc.WindowAttributes = css::awt::WindowAttribute::BORDER;
    return Reference<XWindow>(xToolkit->createWindow(aDesc), css::uno::UNO_QUERY);
}

// Native handle of a systemchildwindow via XSystemDependentWindowPeer.
// getWindowHandle returns an Any. Verified in toolkit/source/awt/vclxsystemdependentwindow.cxx:
// Windows: sal_IntPtr(HWND); macOS: sal_IntPtr(NSView*); X11: css::awt::SystemDependentXWindow, its XID is used.
void* nativeWindowHandle(const Reference<XWindow>& xWindow)
{
    Reference<css::awt::XSystemDependentWindowPeer> xDep(xWindow, css::uno::UNO_QUERY);
    if (!xDep.is())
        return nullptr;
    css::uno::Sequence<sal_Int8> aProcessId(16);
    rtl_getGlobalProcessId(reinterpret_cast<sal_uInt8*>(aProcessId.getArray()));
#if defined(_WIN32)
    const sal_Int16 nType = css::lang::SystemDependent::SYSTEM_WIN32;
#elif defined(__APPLE__)
    const sal_Int16 nType = css::lang::SystemDependent::SYSTEM_MAC;
#else
    const sal_Int16 nType = css::lang::SystemDependent::SYSTEM_XWINDOW;
#endif
    const css::uno::Any aHandle = xDep->getWindowHandle(aProcessId, nType);
    sal_Int64 nHandle = 0; // sal_IntPtr is 64-bit on x64; >>= widens a 32-bit value too
    css::awt::SystemDependentXWindow aX11; // X11: {WindowHandle = XID, DisplayPointer}
    if (aHandle >>= aX11)
        nHandle = aX11.WindowHandle; // the XID is what CEF / WebKitGTK embedding needs
    else if (!(aHandle >>= nHandle))
        return nullptr;
    if (nHandle == 0)
        return nullptr;
    return reinterpret_cast<void*>(static_cast<sal_IntPtr>(nHandle));
}

// Keeps the browser the size of the panel window when the sidebar is resized.
class ResizeListener : public cppu::WeakImplHelper1<css::awt::XWindowListener>
{
public:
    explicit ResizeListener(std::string sessionKey)
        : m_sessionKey(std::move(sessionKey))
    {
    }
    void SAL_CALL windowResized(const css::awt::WindowEvent& e) override
    {
        if (WebHost* web = HostService::instance().find(m_sessionKey))
            web->setBounds(0, 0, e.Width, e.Height);
    }
    void SAL_CALL windowMoved(const css::awt::WindowEvent&) override {}
    void SAL_CALL windowShown(const css::lang::EventObject&) override {}
    void SAL_CALL windowHidden(const css::lang::EventObject&) override {}
    void SAL_CALL disposing(const css::lang::EventObject&) override {}

private:
    std::string m_sessionKey;
};

// Plugin shown by this prototype panel: PLUGINHOST_PLUGIN (folder name) if set,
// otherwise the first valid package under pluginsRoot().
bool choosePlugin(PluginConfig& out)
{
    const char* forced = std::getenv("PLUGINHOST_PLUGIN");
    const std::vector<PluginConfig> all = scanPlugins(pluginsRoot());
    for (const PluginConfig& cfg : all)
    {
        if (forced && *forced)
        {
            const std::string folder = pathBaseName(cfg.installDir);
            if (folder != forced)
                continue;
        }
        out = cfg;
        return true;
    }
    return false;
}

std::string folderName(const std::string& installDir)
{
    return pathBaseName(installDir);
}


// Attaches the context menu interceptor to the document of the frame that owns this panel.
// Each document window has its own sidebar and so its own panel: every document gets the entry.
void attachContextMenuToFrame(const Reference<css::frame::XFrame>& frame, const std::string& sessionKey)
{
    try
    {
        if (frame.is() && frame->getController().is())
            attachContextMenu(frame->getController(), sessionKey);
        else
            logEvent("panel", "error", "no frame controller; context menu not attached");
    }
    catch (...)
    {
        logEvent("panel", "error", "context menu attach failed");
    }
}
}

#if defined(__linux__)
// Unlike the shared mainthread executor, this receiver never queues its payload
// behind another task. The VCL PostUserEvent that called notify holds SolarMutex.
class LockedAttachCallback final : public cppu::WeakImplHelper1<css::awt::XCallback>
{
public:
    explicit LockedAttachCallback(PluginPanel* panel) : m_panel(panel) {}
    void SAL_CALL notify(const css::uno::Any&) override
    {
        try { m_panel->deliverLockedAttach(); }
        catch (...) { logEvent("panel", "error", "locked attach callback failed"); }
    }
private:
    rtl::Reference<PluginPanel> m_panel;
};

class DisposeAttachListener final : public cppu::WeakImplHelper1<css::lang::XEventListener>
{
public:
    explicit DisposeAttachListener(PluginPanel* panel) : m_panel(panel) {}
    // Used only on the Linux UI thread, and armed only within peer->dispose().
    bool armed = false;
    bool called = false;
    void SAL_CALL disposing(const css::lang::EventObject&) override
    {
        if (!isLinuxUiThread() || !armed || called)
            return;
        called = true;
        m_panel->finishAttach();
    }
private:
    rtl::Reference<PluginPanel> m_panel;
};

namespace
{
// The panel owns the creator's GSource reference. GLib keeps a separate strong
// panel reference through any in-flight dispatch, even if another thread cancels.
void armPanelSource(GSource* source, GSourceFunc fn, PluginPanel* panel)
{
    panel->acquire();
    g_source_set_callback(source, fn, panel, [](gpointer p) { static_cast<PluginPanel*>(p)->release(); });
    g_source_attach(source, nullptr);
}

void cancelPanelSource(GSource* source)
{
    if (source)
    {
        g_source_destroy(source);
        g_source_unref(source);
    }
}
}

int PluginPanel::onDeferFallback(void* data)
{
    auto* self = static_cast<PluginPanel*>(data);
    logEvent("panel", "defer-fallback", "no document event; posting attach after 1.5 s");
    self->postFinishAttach();
    return G_SOURCE_REMOVE;
}

void PluginPanel::deliverLockedAttach()
{
    if (isLinuxUiThread())
    {
        finishAttach();
        return;
    }
    std::lock_guard<std::mutex> guard(m_dispatchMutex);
    if (m_disposed || m_uiSource)
        return;
    // A remote UNO worker may drain VCL events inside GTK's nested clipboard
    // loop. Leave that worker immediately; never wait for the UI or repost here.
    logEvent("panel", "defer-offmain", "locked callback on worker; waiting for UI dispatch");
    m_uiSource = newLinuxUiSource();
    armPanelSource(m_uiSource, [](gpointer p) -> gboolean {
        try { static_cast<PluginPanel*>(p)->attachWithPeerLock(); }
        catch (...) { logEvent("panel", "error", "UI peer attach failed"); }
        return G_SOURCE_REMOVE;
    }, this);
}

void PluginPanel::attachWithPeerLock()
{
    {
        std::lock_guard<std::mutex> guard(m_dispatchMutex);
        if (m_disposed)
            return;
    }
    // VCLXWindow::dispose synchronously notifies its XComponent listeners
    // under SolarMutex on the caller's thread (LO Linux GTK3). A raw GSource
    // has affinity here but not that lock. Never show or execute the dialog.
    auto toolkit = css::awt::Toolkit::create(m_xContext);
    WindowDescriptor desc;
    desc.Type = css::awt::WindowClass_TOP;
    desc.WindowServiceName = "dialog";
    desc.ParentIndex = -1;
    desc.Bounds = css::awt::Rectangle(0, 0, 20, 20);
    rtl::Reference<DisposeAttachListener> listener(new DisposeAttachListener(this));
    auto peer = toolkit->createWindow(desc);
    if (!peer.is())
    {
        logEvent("panel", "error", "UI lock dialog peer unavailable");
        return;
    }
    try
    {
        Reference<css::awt::XWindow2> window(peer, css::uno::UNO_QUERY_THROW);
        if (!window->isVisible())
        {
            peer->addEventListener(listener.get());
            listener->armed = true;
        }
        peer->dispose();
        listener->armed = false;
        if (!listener->called)
            logEvent("panel", "error", "missing synchronous hidden-peer dispose callback");
    }
    catch (...)
    {
        listener->armed = false;
        try { peer->dispose(); } catch (...) {}
        throw;
    }
}
#endif

void PluginPanel::finishAttachOnMainThread()
{
#if !defined(__linux__)
    if (onMainThread())
    {
        finishAttach();
        return;
    }
    logEvent("panel", "defer-offmain", "document event arrived off the main thread; posting");
#endif
    postFinishAttach();
}

void PluginPanel::postFinishAttach()
{
#if defined(__linux__)
    {
        std::lock_guard<std::mutex> guard(m_dispatchMutex);
        if (m_disposed || m_attachRequested)
            return;
        m_attachRequested = true;
    }
    try
    {
        auto queue = css::awt::AsyncCallback::create(m_xContext);
        queue->addCallback(new LockedAttachCallback(this), css::uno::Any());
    }
    catch (...) { logEvent("panel", "error", "cannot post locked attach callback"); }
#else
    css::uno::Reference<css::uno::XInterface> self(static_cast<cppu::OWeakObject*>(this));
    PluginPanel* panel = this;
    postToMainThread([self, panel]() { panel->finishAttach(); });
#endif
}

PluginPanel::PluginPanel(const Reference<XComponentContext>& ctx,
                         const Reference<XWindow>& xParentWindow,
                         const Reference<css::frame::XFrame>& xFrame,
                         const OUString& resourceURL)
    : cppu::BaseMutex()
    , WeakComponentImplHelper3(m_aMutex)
    , m_xContext(ctx)
    , m_xFrame(xFrame)
    , m_sResourceURL(resourceURL)
{
    m_xWindow = createChildWindow(ctx, xParentWindow);
    if (!m_xWindow.is())
    {
        logEvent("panel", "error", "systemchildwindow was not created");
        return;
    }
    const css::awt::Rectangle aSize = xParentWindow->getPosSize();
    m_xWindow->setPosSize(0, 0, aSize.Width, aSize.Height, css::awt::PosSize::POSSIZE);
    m_xWindow->setVisible(true);
    logEvent("panel", "created", m_sResourceURL.toUtf8().getStr());

    m_xChild = m_xWindow;
    m_childWidth = aSize.Width;
    m_childHeight = aSize.Height;
}

void PluginPanel::startAttach()
{
    if (!m_xChild.is())
        return;
    css::uno::Reference<css::frame::XModel> model;
    if (m_xFrame.is() && m_xFrame->getController().is())
        model.set(m_xFrame->getController()->getModel(), css::uno::UNO_QUERY);
    css::uno::Reference<css::document::XDocumentEventBroadcaster> broadcaster(model, css::uno::UNO_QUERY);
    if (broadcaster.is())
    {
        // Never build the browser inside LibreOffice's document-load stack; wait for its event or the
        // bounded fallback below, whichever comes first.
        m_xDefer = new DeferListener(this, broadcaster);
        auto listener = m_xDefer;
        broadcaster->addDocumentEventListener(listener);
#if defined(__linux__)
        std::lock_guard<std::mutex> guard(m_dispatchMutex);
        if (!m_disposed && !m_attachRequested)
        {
            m_fallbackSource = g_timeout_source_new(1500);
            armPanelSource(m_fallbackSource, onDeferFallback, this);
        }
#endif
        logEvent("panel", "defer", "waiting for document load/new event");
        return;
    }
#if defined(__linux__)
    postFinishAttach();
#else
    finishAttach();
#endif
}

void PluginPanel::finishAttach()
{
#if defined(__linux__)
    if (!isLinuxUiThread())
    {
        logEvent("panel", "error", "refused attach off UI thread");
        return;
    }
    GSource* fallback;
    GSource* ui;
    {
        std::lock_guard<std::mutex> guard(m_dispatchMutex);
        if (m_disposed || m_attached || m_attaching)
            return;
        m_attaching = true;
        fallback = std::exchange(m_fallbackSource, nullptr);
        ui = std::exchange(m_uiSource, nullptr);
    }
    cancelPanelSource(fallback);
    cancelPanelSource(ui);
#else
    if (m_disposed || m_attached || m_attaching)
        return;
    m_attaching = true;
#endif
    try { attachReadyPanel(); }
    catch (...) { logEvent("panel", "error", "cannot finish attaching panel"); }
#if defined(__linux__)
    {
        std::lock_guard<std::mutex> guard(m_dispatchMutex);
        m_attaching = false;
        if (!m_disposed)
            return;
    }
    // dispose() can arrive even from a nested callback inside attach. Don't
    // wait for the UI while holding a UNO lock. The in-flight owner cleans up.
    disposePanel();
#else
    m_attaching = false;
#endif
}

void PluginPanel::attachReadyPanel()
{
    if (m_xDefer.is())
    {
        static_cast<DeferListener*>(m_xDefer.get())->detach();
        m_xDefer.clear();
    }
    if (!m_xWindow.is() || !m_xChild.is())
        return;
    attachPlugin(m_xChild, m_childWidth, m_childHeight);
    if (m_attached && !m_sessionKey.empty())
        attachContextMenuToFrame(m_xFrame, m_sessionKey);
}

void PluginPanel::attachPlugin(const Reference<XWindow>& xChild, sal_Int32 width, sal_Int32 height)
{
    PluginConfig cfg;
    if (!choosePlugin(cfg))
    {
        logEvent("panel", "error", "no plugin package under " + pluginsRoot());
        return;
    }
    m_pluginId = folderName(cfg.installDir);
    if (cfg.variationUrls.empty())
    {
        logEvent("panel", "error", "plugin package has no variations");
        return;
    }
    m_sessionKey = HostService::sessionKeyFor(m_xFrame, m_pluginId);
    const std::string sessionPrefix = m_pluginId + "|";
    const bool hasSessionPrefix = m_sessionKey.rfind(sessionPrefix, 0) == 0;
    const std::string docKey = hasSessionPrefix ? m_sessionKey.substr(sessionPrefix.size()) : std::string();
    if (!hasSessionPrefix)
    {
        logEvent("panel", "error", "invalid session key");
        return;
    }
    if (docKey.size() == 32)
    {
        css::uno::Reference<css::frame::XModel> identityModel;
        if (m_xFrame.is() && m_xFrame->getController().is())
            identityModel.set(m_xFrame->getController()->getModel(), css::uno::UNO_QUERY);
        if (identityModel.is() && !identityModel->getURL().isEmpty())
        {
            const std::string savedUrl(identityModel->getURL().toUtf8().getStr());
            if (docKey != pathToken(savedUrl))
            {
                // The document changed identity after the key was built. Falling through would attach the
                // panel to another document's data directory, so fail closed like the prefix check above.
                logEvent("panel", "error", "session key does not match saved URL");
                return;
            }
            const std::string legacyKey = legacyPathToken(savedUrl);
            const std::string oldDir = pluginDataDir(m_pluginId, legacyKey);
            const std::string newDir = pluginDataDir(m_pluginId, docKey);
            std::error_code ec;
            const bool oldExists = std::filesystem::is_directory(oldDir, ec);
            // is_directory sets no_such_file_or_directory for a missing path; that is
            // absence, not a query failure (measured live: stage 9). Only other errors block.
            const bool oldQueryFailed = ec && ec != std::errc::no_such_file_or_directory;
            if (oldQueryFailed)
            {
                logEvent("panel", "data-dir-migration-query-failed", oldDir);
            }
            else
            {
                ec.clear();
                const bool newExists = std::filesystem::is_directory(newDir, ec);
                if (ec && ec != std::errc::no_such_file_or_directory)
                {
                    logEvent("panel", "data-dir-migration-query-failed", newDir);
                }
                else if (oldExists && !newExists)
                {
                    std::filesystem::create_directories(std::filesystem::path(newDir).parent_path(), ec);
                    ec.clear();
                    std::filesystem::rename(oldDir, newDir, ec);
                    if (ec)
                        logEvent("panel", "data-dir-migration-failed", oldDir + " -> " + newDir);
                    else
                        logEvent("panel", "data-dir-migrated", oldDir + " -> " + newDir);
                }
                else if (oldExists && newExists && oldDir != newDir)
                    logEvent("panel", "data-dir-migration-collision", oldDir + " and " + newDir);
            }
        }
    }
    css::uno::Reference<css::frame::XModel> model;
    if (m_xFrame.is() && m_xFrame->getController().is())
        model.set(m_xFrame->getController()->getModel(), css::uno::UNO_QUERY);
    // Served from a virtual https host mapped to the plugin folder (see WebHost::mapFolder).
    const std::string pageUrl = "https://" + m_pluginId + ".plugin.invalid/" + cfg.variationUrls.front();

    void* hwnd = nativeWindowHandle(xChild);
    if (!hwnd)
        logEvent("panel", "fallback-floating", "no child XID; using an undocked window");
    WebHost* web = HostService::instance().acquire(m_sessionKey, m_pluginId, hwnd, pageUrl,
                                                   pluginDataDir(m_pluginId, docKey), cfg.installDir, model,
                                                   width, height, m_attachmentId);
    if (!web)
    {
        logEvent("panel", "error", "host service acquire failed");
        return;
    }
    m_attached = true;
    m_xResizeListener = new ResizeListener(m_sessionKey);
    xChild->addWindowListener(m_xResizeListener);
}

css::uno::Reference<css::frame::XFrame> SAL_CALL PluginPanel::getFrame()
{
    return m_xFrame;
}

OUString SAL_CALL PluginPanel::getResourceURL()
{
    return m_sResourceURL;
}

sal_Int16 SAL_CALL PluginPanel::getType()
{
    return css::ui::UIElementType::TOOLPANEL;
}

Reference<XInterface> SAL_CALL PluginPanel::getRealInterface()
{
    osl::MutexGuard guard(m_aMutex);
    return static_cast<css::ui::XToolPanel*>(this);
}

Reference<XWindow> SAL_CALL PluginPanel::getWindow()
{
    osl::MutexGuard guard(m_aMutex);
    return m_xWindow;
}

Reference<css::accessibility::XAccessible> SAL_CALL PluginPanel::createAccessible(
    const Reference<css::accessibility::XAccessible>&)
{
    return {};
}

LayoutSize SAL_CALL PluginPanel::getHeightForWidth(sal_Int32)
{
    // DeckLayouter requires 0 <= Minimum <= Preferred <= Maximum (sfx2/source/sidebar/DeckLayouter.cxx).
    // A large Maximum lets the deck give the plugin all spare height.
    return LayoutSize(300, 600, 100000);
}

sal_Int32 SAL_CALL PluginPanel::getMinimalWidth()
{
    return 200;
}

void SAL_CALL PluginPanel::disposing()
{
#if defined(__linux__)
    GSource* fallback;
    GSource* ui;
    {
        std::lock_guard<std::mutex> guard(m_dispatchMutex);
        m_disposed = true;
        if (m_attaching)
            return;
        fallback = std::exchange(m_fallbackSource, nullptr);
        ui = std::exchange(m_uiSource, nullptr);
    }
    cancelPanelSource(fallback);
    cancelPanelSource(ui);
#else
    m_disposed = true;
#endif
    disposePanel();
}

void PluginPanel::disposePanel()
{
    osl::MutexGuard guard(m_aMutex);
    logEvent("panel", "disposed", m_sResourceURL.toUtf8().getStr());
    // Stage 3: the session stays alive; only the view is hidden and detached.
    if (m_xDefer.is())
    {
        static_cast<DeferListener*>(m_xDefer.get())->detach();
        m_xDefer.clear();
    }
    if (m_xWindow.is() && m_xResizeListener.is())
        m_xWindow->removeWindowListener(m_xResizeListener);
    m_xResizeListener.clear();
    if (m_attached)
        HostService::instance().release(m_sessionKey, m_attachmentId);
    m_attached = false;
    Reference<css::lang::XComponent> xComp(m_xWindow, css::uno::UNO_QUERY);
    m_xWindow.clear();
    if (xComp.is())
        xComp->dispose();
}
}
