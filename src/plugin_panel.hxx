#pragma once

#include <com/sun/star/awt/XWindow.hpp>
#include <com/sun/star/awt/XWindowPeer.hpp>
#include <com/sun/star/awt/XWindowListener.hpp>
#include <com/sun/star/frame/XFrame.hpp>
#include <com/sun/star/ui/XSidebarPanel.hpp>
#include <com/sun/star/ui/XToolPanel.hpp>
#include <com/sun/star/ui/XUIElement.hpp>
#include <com/sun/star/document/XDocumentEventListener.hpp>
#include <com/sun/star/uno/XComponentContext.hpp>
#include <cppuhelper/basemutex.hxx>
#include <cppuhelper/compbase3.hxx>
#include <osl/mutex.hxx>
#include <rtl/ustring.hxx>

#include <cstdint>
#include <string>
#if defined(__linux__)
#include <mutex>
struct _GSource;
#endif

namespace pluginhost
{
class DeferListener;

// SDK builds (no LIBO_INTERNAL_ONLY) have no global OUString: only rtl::OUString exists (rtl/ustring.hxx).
using ::rtl::OUString;

// A sidebar panel with one native child window (systemchildwindow).
// The window hosts the plugin browser owned by HostService (stage 2-3).
class PluginPanel : private cppu::BaseMutex,
                     public cppu::WeakComponentImplHelper3<css::ui::XUIElement, css::ui::XToolPanel, css::ui::XSidebarPanel>
{
public:
    PluginPanel(const css::uno::Reference<css::uno::XComponentContext>& ctx,
                const css::uno::Reference<css::awt::XWindow>& xParentWindow,
                const css::uno::Reference<css::frame::XFrame>& xFrame,
                const OUString& resourceURL);
    // Called once by the factory, with a strong UNO reference already held.
    void startAttach();

    // XUIElement
    css::uno::Reference<css::frame::XFrame> SAL_CALL getFrame() override;
    OUString SAL_CALL getResourceURL() override;
    sal_Int16 SAL_CALL getType() override;
    css::uno::Reference<css::uno::XInterface> SAL_CALL getRealInterface() override;

    // XToolPanel
    css::uno::Reference<css::awt::XWindow> SAL_CALL getWindow() override;
    css::uno::Reference<css::accessibility::XAccessible> SAL_CALL createAccessible(
        const css::uno::Reference<css::accessibility::XAccessible>& rParentAccessible) override;

    // XSidebarPanel
    css::ui::LayoutSize SAL_CALL getHeightForWidth(sal_Int32 nWidth) override;
    sal_Int32 SAL_CALL getMinimalWidth() override;

protected:
    void SAL_CALL disposing() override;

private:
    void attachPlugin(const css::uno::Reference<css::awt::XWindow>& xChild, sal_Int32 width, sal_Int32 height);
    // Creation is deferred until the document has finished initialising: the first WebKit page load
    // inside LibreOffice's document-load stack aborts the web process (see docs/REVIEW_2026-12-01.md).
    void finishAttach();
    void attachReadyPanel();
    void disposePanel();
    // On Linux all three attach triggers request a locked VCL callback.
    void finishAttachOnMainThread();
    void postFinishAttach();

    css::uno::Reference<css::uno::XComponentContext> m_xContext;
    css::uno::Reference<css::awt::XWindow> m_xWindow;
    css::uno::Reference<css::frame::XFrame> m_xFrame;
    OUString m_sResourceURL;
    css::uno::Reference<css::awt::XWindowListener> m_xResizeListener;
    std::string m_pluginId;
    std::string m_sessionKey;
    std::uint64_t m_attachmentId = 0;
    css::uno::Reference<css::awt::XWindow> m_xChild;
    css::uno::Reference<css::document::XDocumentEventListener> m_xDefer;
    sal_Int32 m_childWidth = 0;
    sal_Int32 m_childHeight = 0;
    bool m_attached = false;
    bool m_attaching = false;
    bool m_disposed = false;
    friend class DeferListener;
#if defined(__linux__)
    friend class LockedAttachCallback;
    friend class DisposeAttachListener;
    void deliverLockedAttach();
    void attachWithPeerLock();
    // Protect scheduling and the attach/dispose handoff; never call UNO while holding this.
    std::mutex m_dispatchMutex;
    bool m_attachRequested = false;
    _GSource* m_fallbackSource = nullptr;
    _GSource* m_uiSource = nullptr;
    static int onDeferFallback(void* data);
#endif
};
}
