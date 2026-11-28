#pragma once

// Runs work on the LibreOffice main thread, the way a UI event does.
//
// Why: UNO objects of the document (cells, text, undo manager) expect the solar mutex. The web view's script messages
// arrive from the GLib loop, which VCL may iterate with that mutex released, and the TestRunner is called by a remote
// (URP) worker thread. Both would otherwise run commands unlocked and race the UI thread. The public SDK has no
// SolarMutex, so the work goes through the UNO service com.sun.star.awt.AsyncCallback (toolkit/source/awt/asynccallback.cxx,
// which uses Application::PostUserEvent): its callback runs on the main thread with the mutex held. Order is kept.
//
// The component context comes from HostService::instance().context(). If it is missing, posted work is logged and
// dropped (never run on the calling thread). Tasks run one at a time: a task posted while another one is running
// (nested event loop) is queued and runs after it.

#include <functional>

namespace pluginhost
{
// Queues fn and returns at once. fn must not let an exception escape (it is caught and logged).
void postToMainThread(std::function<void()> fn);

// Queues fn and blocks until it has run. Rethrows what fn threw. Throws std::runtime_error if fn did not start within
// startTimeoutSeconds (fn is then cancelled and never runs) or did not finish within 120 s after starting.
// If called on the main thread, runs fn inline. Callers must not hold the SolarMutex.
void runOnMainThreadAndWait(std::function<void()> fn, int startTimeoutSeconds = 10);
}
