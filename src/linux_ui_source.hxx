#pragma once

#include <glib.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace pluginhost
{
// The supported Linux desktop starts VCL/GTK on the process's initial thread.
// GLib context ownership (and the first UNO callback's thread) is not its identity.
inline bool isLinuxUiThread()
{
    return syscall(SYS_gettid) == getpid();
}

// Caller owns the unattached source. A worker in a nested GTK clipboard loop
// must be able to sleep. An idle source that merely returns CONTINUE cannot.
inline GSource* newLinuxUiSource()
{
    static GSourceFuncs funcs = {
        [](GSource*, gint* timeout) -> gboolean { *timeout = -1; return isLinuxUiThread(); },
        [](GSource*) -> gboolean { return isLinuxUiThread(); },
        [](GSource*, GSourceFunc fn, gpointer data) -> gboolean {
            // Readiness can survive a handoff between prepare/check and dispatch.
            return isLinuxUiThread() ? fn(data) : G_SOURCE_CONTINUE;
        },
        nullptr, nullptr, nullptr
    };
    return g_source_new(&funcs, sizeof(GSource));
}
}
