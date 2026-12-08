#include "selection_listener.hxx"

#include "host_service.hxx"
#include "log.hxx"
#include "mainthread.hxx"
#include "protocol_adapter.hxx"

#include <com/sun/star/frame/XModel.hpp>
#include <com/sun/star/view/XSelectionChangeListener.hpp>
#include <com/sun/star/view/XSelectionSupplier.hpp>
#include <cppuhelper/implbase1.hxx>

#include <iterator>
#include <map>
#include <string>

namespace pluginhost
{
namespace
{
class SelectionListener : public cppu::WeakImplHelper1<css::view::XSelectionChangeListener>
{
public:
    explicit SelectionListener(std::string sessionKey) : m_sessionKey(std::move(sessionKey)) {}

    void attach(const css::uno::Reference<css::view::XSelectionSupplier>& supplier)
    {
        m_supplier = supplier;
        css::uno::Reference<css::view::XSelectionSupplier> live(m_supplier.get(), css::uno::UNO_QUERY);
        if (live.is())
            live->addSelectionChangeListener(this);
    }

    void SAL_CALL selectionChanged(const css::lang::EventObject&) override
    {
        // Arrives on the main thread, but marshal anyway so a re-entrant source can never run the
        // protocol write on the wrong thread (same contract the command path already relies on).
        const std::string key = m_sessionKey;
        postToMainThread([key]() {
            logEvent("selection", "event", key);
            ProtocolAdapter::instance().sendEvent(key, "onTargetPositionChanged", "{}");
        });
    }

    void SAL_CALL disposing(const css::lang::EventObject&) override
    {
        detach();
    }

    void detach()
    {
        // Weak on purpose: a closed document must not be kept alive by this listener.
        css::uno::Reference<css::view::XSelectionSupplier> live(m_supplier.get(), css::uno::UNO_QUERY);
        if (live.is())
            live->removeSelectionChangeListener(this);
        m_supplier.clear();
    }

private:
    std::string m_sessionKey;
    css::uno::WeakReference<css::view::XSelectionSupplier> m_supplier;
};

// Bound to the model it was wired for: the same session key comes back when a saved document is
// reopened, and the old listener must not make the next attach a silent no-op.
struct Entry
{
    SelectionListener* raw = nullptr;
    css::uno::WeakReference<css::frame::XModel> model;
    css::uno::Reference<css::view::XSelectionChangeListener> listener; // keeps `raw` alive
};

std::map<std::string, Entry>& registry()
{
    static std::map<std::string, Entry> s;
    return s;
}
}

bool isSelectionEvent(const std::string& name)
{
    return name == "onTargetPositionChanged" || name == "onSelectionChanged";
}

bool installSelectionListener(const std::string& sessionKey)
{
    // Drop entries whose document is gone. disposing() already removed them from their supplier; this
    // only frees the listener object, so the map does not grow with every closed document.
    for (auto it = registry().begin(); it != registry().end();)
        it = it->second.model.get().is() ? std::next(it) : registry().erase(it);

    css::uno::Reference<css::frame::XModel> model = HostService::instance().modelFor(sessionKey);
    if (!model.is() || !model->getCurrentController().is())
    {
        logEvent("selection", "no-controller", sessionKey);
        return false;
    }

    auto it = registry().find(sessionKey);
    if (it != registry().end())
    {
        if (it->second.model.get().get() == model.get())
            return true; // already wired to this document
        it->second.raw->detach();
        registry().erase(it);
    }

    css::uno::Reference<css::view::XSelectionSupplier> supplier(
        model->getCurrentController(), css::uno::UNO_QUERY);
    if (!supplier.is())
    {
        logEvent("selection", "no-supplier", sessionKey);
        return false;
    }
    SelectionListener* rawListener = new SelectionListener(sessionKey);
    css::uno::Reference<css::view::XSelectionChangeListener> listener = rawListener;
    rawListener->attach(supplier);
    registry().emplace(sessionKey, Entry{rawListener, model, listener});
    logEvent("selection", "attached", sessionKey);
    return true;
}
}
