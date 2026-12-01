#include "mainthread.hxx"

#include "host_service.hxx"
#include "log.hxx"

#include <com/sun/star/awt/XCallback.hpp>
#include <com/sun/star/awt/XRequestCallback.hpp>
#include <com/sun/star/lang/XMultiComponentFactory.hpp>
#include <com/sun/star/uno/Any.hxx>
#include <com/sun/star/uno/Exception.hpp>
#include <com/sun/star/uno/Reference.hxx>
#include <cppuhelper/implbase1.hxx>

#include <chrono>
#include <condition_variable>
#include <deque>
#include <exception>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <thread>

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

// Main-thread serial executor. s_running and s_pending are touched on the main thread only.
bool s_running = false;
std::deque<std::function<void()>> s_pending;

// Main thread id, recorded when the first task runs there.
std::mutex s_idMutex;
bool s_idKnown = false;
std::thread::id s_mainId;

void noteMainThread()
{
    std::lock_guard<std::mutex> lock(s_idMutex);
    if (!s_idKnown)
    {
        s_idKnown = true;
        s_mainId = std::this_thread::get_id();
    }
}

bool onMainThread()
{
    std::lock_guard<std::mutex> lock(s_idMutex);
    return s_idKnown && s_mainId == std::this_thread::get_id();
}

// A task may spin a nested event loop (progress bar, modal dialog) that runs the next posted task inside it.
// Such tasks are queued and run in order after the current one returns.
void runSerial(std::function<void()> fn)
{
    if (s_running)
    {
        s_pending.push_back(std::move(fn));
        return;
    }
    s_running = true;
    runGuarded(fn);
    while (!s_pending.empty())
    {
        std::function<void()> next = std::move(s_pending.front());
        s_pending.pop_front();
        runGuarded(next);
    }
    s_running = false;
}

class Task : public cppu::WeakImplHelper1<css::awt::XCallback>
{
public:
    explicit Task(std::function<void()> fn)
        : m_fn(std::move(fn))
    {
    }
    void SAL_CALL notify(const css::uno::Any&) override
    {
        noteMainThread();
        runSerial(m_fn);
    }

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
    const css::uno::Reference<css::uno::XComponentContext> ctx = HostService::instance().context();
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
        // No fallback on the calling thread: that would run the task off the main thread.
        logEvent("mainthread", "dropped", "no AsyncCallback; task dropped");
        return;
    }
    try
    {
        css::uno::Reference<css::awt::XCallback> task(new Task(std::move(fn)));
        cb->addCallback(task, css::uno::Any());
    }
    catch (const css::uno::Exception&)
    {
        logEvent("mainthread", "dropped", "addCallback failed; task dropped");
    }
}

void runOnMainThreadAndWait(std::function<void()> fn, int startTimeoutSeconds)
{
    if (onMainThread())
    {
        // Waiting for ourselves would deadlock. Run inline; if a task is already running this nests.
        logEvent("mainthread", "inline", "runOnMainThreadAndWait called on the main thread");
        if (s_running)
        {
            fn();
            return;
        }
        std::exception_ptr err;
        runSerial([&fn, &err]() {
            try
            {
                fn();
            }
            catch (...)
            {
                err = std::current_exception();
            }
        });
        if (err)
            std::rethrow_exception(err);
        return;
    }

    struct State
    {
        std::mutex m;
        std::condition_variable cv;
        bool started = false;
        bool cancelled = false;
        bool done = false;
        std::exception_ptr error;
    };
    auto state = std::make_shared<State>();
    postToMainThread([state, fn = std::move(fn)]() {
        {
            std::lock_guard<std::mutex> lock(state->m);
            if (state->cancelled)
                return;
            state->started = true;
        }
        state->cv.notify_all();
        std::exception_ptr error;
        try
        {
            fn();
        }
        catch (...)
        {
            error = std::current_exception();
        }
        {
            std::lock_guard<std::mutex> lock(state->m);
            state->error = error;
            state->done = true;
        }
        state->cv.notify_all();
    });

    std::unique_lock<std::mutex> lock(state->m);
    if (!state->cv.wait_for(lock, std::chrono::seconds(startTimeoutSeconds), [&] { return state->started; }))
    {
        state->cancelled = true;
        throw std::runtime_error("main thread did not start the request in time");
    }
    // Started: the QuickJS watchdog bounds the run time; this is only a safety limit.
    if (!state->cv.wait_for(lock, std::chrono::seconds(120), [&] { return state->done; }))
        throw std::runtime_error("main thread did not finish the request in time");
    if (state->error)
        std::rethrow_exception(state->error);
}
}
