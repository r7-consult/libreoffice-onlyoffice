// Linux item 102: drive the actual private AsyncCallback receiver without
// starting Office. The test binary does not link the plugin shared object.
#include "../src/mainthread.cxx"

#include <iostream>

namespace
{
void deliver(std::function<void()> fn)
{
    css::uno::Reference<css::awt::XCallback> task(new pluginhost::Task(std::move(fn)));
    task->notify(css::uno::Any());
}
}

int main(int argc, char** argv)
{
    if (argc != 2 || (std::string(argv[1]) != "worker-first" && std::string(argv[1]) != "ui-first"))
        return 2;
    const auto ui = std::this_thread::get_id();
    int uiCallbacks = 0;
    auto uiCallback = [&] { deliver([&] { ++uiCallbacks; }); };
    const bool warm = std::string(argv[1]) == "ui-first";
    if (warm)
        uiCallback();

    int workerRuns = 0, uiRuns = 0;
    bool workerClassifiedAsUI = false;
    css::uno::Reference<css::awt::XCallback> payload(new pluginhost::Task([&] {
        if (std::this_thread::get_id() == ui)
            ++uiRuns;
        else
            ++workerRuns;
    }));
    std::thread worker([&] {
        payload->notify(css::uno::Any());
        workerClassifiedAsUI = pluginhost::onMainThread();
    });
    worker.join();

    // Give a deferred payload a subsequent real Task callback on the designated
    // UI thread. Do not redeliver the payload: one delivery must suffice.
    uiCallback();
    const bool uiRecognized = pluginhost::onMainThread();
    const bool ok = !workerClassifiedAsUI && uiRecognized && workerRuns == 0 && uiRuns == 1
                    && uiCallbacks == (warm ? 2 : 1);
    std::cout << (ok ? "PASS " : "FAIL ") << argv[1] << ": worker_recognized_as_ui=" << workerClassifiedAsUI
              << " ui_recognized=" << uiRecognized << " payload_worker=" << workerRuns << " payload_ui=" << uiRuns
              << " ui_control_callbacks=" << uiCallbacks << '\n';
    return ok ? 0 : 1;
}
