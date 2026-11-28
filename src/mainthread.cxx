#include "mainthread.hxx"

#include "host_service.hxx"
#include "log.hxx"

#include <com/sun/star/awt/XCallback.hpp>
#include <com/sun/star/awt/XRequestCallback.hpp>
#include <com/sun/star/lang/XMultiComponentFactory.hpp>
#include <com/sun/star/uno/Any.hxx>
#include <com/sun/star/uno/Exception.hpp>
#include <com/sun/star/uno/Reference.hxx>
#include <cppuhelper/implbase.hxx>

#include <chrono>
#include <condition_variable>
#include <exception>
#include <memory>
#include <mutex>
#include <stdexcept>

namespace pluginhost
{
namespace
{
// Runs fn; nothing may escape (the caller is VCL's event loop, a boundary we do not control).
void runGuarded(const std::function<void()>& fn)
{
    try
    {
        fn();
    }
    catch (const std::exception& e)
    {
        logEvent("mainthread", "error", e.what());
    }
    catch (const css::uno::Exception&)
    {
        logEvent("mainthread", "error", "UNO exception in a main-thread task");
    }
    catch (...)
    {
        logEvent("mainthread", "error", "unknown exception in a main-thread task");
    }
}

class Task : public cppu::WeakImplHelper<css::awt::XCallback>
{
public:
    explicit Task(std::function<void()> fn)
        : m_fn(std::move(fn))
    {
    }
    void SAL_CALL notify(const css::uno::Any&) override { runGuarded(m_fn); }

private:
    std::function<void()> m_fn;
};

css::uno::Reference<css::awt::XRequestCallback> requestCallback()
{
    static std::mutex m;
    // Deliberately never destroyed: a static Reference would release UNO objects during library unload, when UNO may
    // already be shut down. The service lives as long as the process.
    static css::uno::Reference<css::awt::XRequestCallback>& cached
        = *new css::uno::Reference<css::awt::XRequestCallback>();
    std::lock_guard<std::mutex> lock(m);
    if (cached.is())
        return cached;
    const css::uno::Reference<css::uno::XComponentContext>& ctx = HostService::instance().context();
    if (!ctx.is())
        return css::uno::Reference<css::awt::XRequestCallback>();
    try
    {
        css::uno::Reference<css::uno::XInterface> service
            = ctx->getServiceManager()->createInstanceWithContext(::rtl::OUString("com.sun.star.awt.AsyncCallback"), ctx);
        cached.set(service, css::uno::UNO_QUERY);
    }
    catch (const css::uno::Exception&)
    {
        logEvent("mainthread", "error", "AsyncCallback service not available");
    }
    return cached;
}
}

void postToMainThread(std::function<void()> fn)
{
    css::uno::Reference<css::awt::XRequestCallback> cb = requestCallback();
    if (!cb.is())
    {
        logEvent("mainthread", "fallback", "no AsyncCallback; running on the calling thread");
        runGuarded(fn);
        return;
    }
    css::uno::Reference<css::awt::XCallback> task(new Task(std::move(fn)));
    cb->addCallback(task, css::uno::Any());
}

void runOnMainThreadAndWait(std::function<void()> fn, int timeoutSeconds)
{
    struct State
    {
        std::mutex m;
        std::condition_variable cv;
        bool done = false;
        std::exception_ptr error;
    };
    auto state = std::make_shared<State>();
    postToMainThread([state, fn = std::move(fn)]() {
        try
        {
            fn();
        }
        catch (...)
        {
            state->error = std::current_exception();
        }
        {
            std::lock_guard<std::mutex> lock(state->m);
            state->done = true;
        }
        state->cv.notify_all();
    });
    std::unique_lock<std::mutex> lock(state->m);
    if (!state->cv.wait_for(lock, std::chrono::seconds(timeoutSeconds), [&] { return state->done; }))
        throw std::runtime_error("main thread did not run the request in time");
    if (state->error)
        std::rethrow_exception(state->error);
}
}
