#pragma once

// Posts work through com.sun.star.awt.AsyncCallback for VCL dispatch under the SolarMutex.
// On Linux GTK3 a remote UNO worker can dispatch that event in a nested clipboard
// loop. Holding the mutex does not establish UI-thread affinity (plan item 102).
//
// The component context comes from HostService::instance().context(). If it is missing, posted work is logged and
// dropped (never run on the calling thread). Tasks run one at a time: a task posted while another one is running
// (nested event loop) is queued and runs after it.

#include <functional>

namespace pluginhost
{
// True on the thread that delivered the first callback; not an independent UI-thread check.
bool onMainThread();

// Queues fn and returns at once. fn must not let an exception escape (it is caught and logged).
void postToMainThread(std::function<void()> fn);

// Queues fn and blocks until it has run. Rethrows what fn threw. Throws std::runtime_error if fn did not start within
// startTimeoutSeconds (fn is then cancelled and never runs) or did not finish within 120 s after starting.
// If onMainThread() is true, runs fn inline. Callers must not hold the SolarMutex.
void runOnMainThreadAndWait(std::function<void()> fn, int startTimeoutSeconds = 10);
}
