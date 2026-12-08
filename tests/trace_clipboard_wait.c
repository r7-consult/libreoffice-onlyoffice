/* Manual Linux GTK3 probe. Build and run instructions: docs/RESULTS.md. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <gtk/gtk.h>
#include <stdio.h>
#include <unistd.h>

gboolean gtk_clipboard_wait_for_targets(GtkClipboard *clipboard, GdkAtom **targets, gint *n) {
    typedef gboolean (*Wait)(GtkClipboard *, GdkAtom **, gint *);
    Wait next = (Wait)dlsym(RTLD_NEXT, "gtk_clipboard_wait_for_targets");
    fprintf(stderr, "CLIPTRACE program=%s pid=%ld tid=%ld\n",
            program_invocation_short_name, (long)getpid(), (long)gettid());
    return next(clipboard, targets, n);
}
