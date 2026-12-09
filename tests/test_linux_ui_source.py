#!/usr/bin/env python3
"""Run: python3 tests/test_linux_ui_source.py (Linux, C++17 and GLib development files).

Exercise the production GSource on an otherwise empty context. No Office, GTK,
display or timing assumptions; this tests dispatch affinity, not SolarMutex.
"""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
PROBE = r"""
#include "linux_ui_source.hxx"
#include <thread>

struct Calls {
    std::thread::id ui = std::this_thread::get_id();
    int payload = 0, destroyed = 0;
};

static void trial(bool prime, bool cancel)
{
    Calls calls;
    GMainContext* ctx = g_main_context_new(); // this source is the only possible ready work
    GSource* source = nullptr;
    std::thread([&] {
        g_assert_false(pluginhost::isLinuxUiThread()); // first caller in the cold trial
        source = pluginhost::newLinuxUiSource();
        g_assert_null(g_source_get_context(source));
        g_source_set_callback(source, [](gpointer p) -> gboolean {
            auto& c = *static_cast<Calls*>(p);
            g_assert_true(std::this_thread::get_id() == c.ui); // independent affinity oracle
            ++c.payload;
            return G_SOURCE_REMOVE;
        }, &calls, [](gpointer p) { ++static_cast<Calls*>(p)->destroyed; });
        g_source_attach(source, ctx);
    }).join();

    if (prime)
        g_assert_true(g_main_context_pending(ctx)); // leaves the source marked ready
    std::thread([&] {
        if (prime)
            g_assert_true(g_main_context_iteration(ctx, FALSE)); // steals that ready turn
        for (int i = 0; i < 1000; ++i)
            g_assert_false(g_main_context_iteration(ctx, FALSE)); // rejection must not spin
    }).join();
    g_assert_false(g_source_is_destroyed(source));
    g_assert_cmpint(calls.payload, ==, 0);
    g_assert_cmpint(calls.destroyed, ==, 0);

    g_assert_true(pluginhost::isLinuxUiThread());
    if (cancel) {
        g_assert_true(g_main_context_pending(ctx)); // cancel even after re-priming
        g_source_destroy(source);
    } else {
        g_assert_true(g_main_context_iteration(ctx, FALSE));
    }
    g_assert_true(g_source_is_destroyed(source));
    g_assert_false(g_main_context_iteration(ctx, FALSE));
    g_source_unref(source);
    g_main_context_unref(ctx);
    g_assert_cmpint(calls.payload, ==, cancel ? 0 : 1);
    g_assert_cmpint(calls.destroyed, ==, 1);
}

int main()
{
    trial(false, false); // worker-first
    trial(true, false);  // worker steals readiness; UI still delivers once
    trial(true, true);   // disposal after theft, before UI delivery
}
"""


def main():
    flags = shlex.split(subprocess.check_output(
        ["pkg-config", "--cflags", "--libs", "glib-2.0"], text=True, timeout=10))
    with tempfile.TemporaryDirectory(prefix="ph-linux-ui-source-") as tmp:
        exe = Path(tmp) / "probe"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-pthread", "-I", ROOT / "src",
                        "-x", "c++", "-", *flags, "-o", exe], input=PROBE, text=True, check=True, timeout=60)
        subprocess.run([exe], check=True, timeout=10)
    print("PASS Linux UI source: worker-first, stolen readiness, cancellation; destroy notify once")


if __name__ == "__main__":
    main()
