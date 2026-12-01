#include "plugin_panel.hxx"

#include "context_menu.hxx"
#include "host_service.hxx"
#include "log.hxx"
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
#include <cstdlib>
#if defined(__linux__)
#include <glib.h>
#endif
#include <filesystem>
#include <utility>
#include <vector>
#include <cstring>
#include <string>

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
        : m_owner(owner), m_broadcaster(broadcaster)
    {
    }
    void SAL_CALL documentEventOccured(const css::document::DocumentEvent& e) override
    {
        const std::string name(e.EventName.toUtf8().getStr());
        if (name != "OnNew" && name != "OnLoad" && name != "OnLoadFinished" && name != "OnLoadDone")
            return;
        logEvent("panel", "defer-ready", name);
        if (m_owner)
            m_owner->finishAttach();
    }
    void SAL_CALL disposing(const css::lang::EventObject&) override
    {
        m_owner = nullptr;
        m_broadcaster.clear();
    }
    void detach()
    {
        if (m_broadcaster.is())
            m_broadcaster->removeDocumentEventListener(this);
        m_owner = nullptr;
        m_broadcaster.clear();
    }

private:
    PluginPanel* m_owner;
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

int PluginPanel::onDeferFallback(void* data)
{
    auto* self = static_cast<PluginPanel*>(data);
    self->m_fallbackId = 0;
    logEvent("panel", "defer-fallback", "no document event; attaching after 1.5 s");
    self->finishAttach();
    return 0;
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
    css::uno::Reference<css::frame::XModel> model;
    if (m_xFrame.is() && m_xFrame->getController().is())
        model.set(m_xFrame->getController()->getModel(), css::uno::UNO_QUERY);
    css::uno::Reference<css::document::XDocumentEventBroadcaster> broadcaster(model, css::uno::UNO_QUERY);
    if (broadcaster.is())
    {
        // Never build the browser inside LibreOffice's document-load stack; wait for its event or the
        // bounded fallback below, whichever comes first.
        m_deferRaw = new pluginhost::DeferListener(this, broadcaster);
        m_xDefer = m_deferRaw;
        broadcaster->addDocumentEventListener(m_xDefer);
#if defined(__linux__)
        m_fallbackId = g_timeout_add(1500, onDeferFallback, this);
#endif
        logEvent("panel", "defer", "waiting for document load/new event");
        return;
    }
    finishAttach();
}

void PluginPanel::finishAttach()
{
    if (m_attached || m_attaching)
        return;
#if defined(__linux__)
    if (m_fallbackId)
    {
        g_source_remove(static_cast<guint>(m_fallbackId));
        m_fallbackId = 0;
    }
#endif
    if (m_deferRaw)
    {
        m_deferRaw->detach();
        m_deferRaw = nullptr;
    }
    m_xDefer.clear();
    if (!m_xWindow.is() || !m_xChild.is())
        return;
    m_attaching = true;
    attachPlugin(m_xChild, m_childWidth, m_childHeight);
    m_attaching = false;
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
                                                   width, height);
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
    osl::MutexGuard guard(m_aMutex);
    logEvent("panel", "disposed", m_sResourceURL.toUtf8().getStr());
    // Stage 3: the session stays alive; only the view is hidden and detached.
#if defined(__linux__)
    if (m_fallbackId)
    {
        g_source_remove(static_cast<guint>(m_fallbackId));
        m_fallbackId = 0;
    }
#endif
    if (m_deferRaw)
    {
        m_deferRaw->detach();
        m_deferRaw = nullptr;
    }
    m_xDefer.clear();
    if (m_xWindow.is() && m_xResizeListener.is())
        m_xWindow->removeWindowListener(m_xResizeListener);
    m_xResizeListener.clear();
    if (m_attached)
        HostService::instance().release(m_sessionKey); // parks this document's browser before the window dies
    m_attached = false;
    Reference<css::lang::XComponent> xComp(m_xWindow, css::uno::UNO_QUERY);
    m_xWindow.clear();
    if (xComp.is())
        xComp->dispose();
}
}
