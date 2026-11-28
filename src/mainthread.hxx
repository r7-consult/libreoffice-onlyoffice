#pragma once

// Runs work on the LibreOffice main thread, the way a UI event does.
//
// Why: UNO objects of the document (cells, text, undo manager) expect the solar mutex. The web view's script messages
// arrive from the GLib loop, which VCL may iterate with that mutex released, and the TestRunner is called by a remote
// (URP) worker thread. Both would otherwise run commands unlocked and race the UI thread. The public SDK has no
// SolarMutex, so the work goes through the UNO service com.sun.star.awt.AsyncCallback (toolkit/source/awt/asynccallback.cxx,
// which uses Application::PostUserEvent): its callback runs on the main thread with the mutex held. Order is kept.
//
// The component context comes from HostService::instance().context(). If the service is not available (no context
// yet) the work runs directly on the calling thread and the event is logged.

#include <functional>

namespace pluginhost
{
// Queues fn and returns at once. fn must not let an exception escape (it is caught and logged).
void postToMainThread(std::function<void()> fn);

// Queues fn and blocks the calling thread until it has run. Only for threads that are NOT the main thread (the main
// thread would wait for itself). Rethrows what fn threw. Throws std::runtime_error after timeoutSeconds without
// running fn; fn may still run later, so it must own everything it uses (capture by value or shared_ptr).
void runOnMainThreadAndWait(std::function<void()> fn, int timeoutSeconds = 300);
}
