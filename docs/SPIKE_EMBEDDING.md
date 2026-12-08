# Spike: embedding the web view on Linux

Status: **partially measured** on 2026-11-29 with LibreOffice 25.2.3.2 under Xvfb and Weston/XWayland.
It answers one question: can WebKitGTK be shown inside a LibreOffice sidebar panel, and by which route?

Background (verified in the LibreOffice source, see `docs/REVIEW_2026-11-28.md`): on Linux the UNO API returns only an
X11 window id (`SystemDependentXWindow`). Under the gtk3 front end that id belongs to a GDK window of the soffice process
itself, so a `GtkPlug` inside soffice cannot reparent into it. Native Wayland returns no usable id. Only the Qt/KDE front
ends on X11 give a plain foreign child window. The spike measures what this host actually does.

## Run

```
sudo apt install python3-uno python3-gi gir1.2-webkit2-4.1 gir1.2-gtk-3.0 x11-utils
cd spikes/embed
# one run per front end that is installed (gtk3, gen, kf5, qt5); always on X11, not native Wayland
SAL_USE_VCLPLUGIN=gtk3 GDK_BACKEND=x11 soffice --norestore --accept="socket,host=localhost,port=2002;urp;" &
python3 probe_uno.py --plug
```

`probe_uno.py` opens an empty Writer window, creates a `systemchildwindow` in it (the same call the panel code makes),
asks for its X11 id and then starts `plug_webkit.py`, which puts a WebKitGTK view into that id from a **separate process**.
Look at the Writer window for 20 seconds: a light-blue "SPIKE OK" page should appear in the child area.

## Record the results

Copy the `RESULT` lines and the visual answers here (one row per front end).

| Front end | XID obtained | xwininfo sees it | Plug embedded | Page visible | Notes (resize, focus, typing) |
|---|---|---|---|---|---|
| gtk3 / X11 | | | | | |
| kf5 or qt5 / X11 | | | | | |
| gen / X11 | | | | | |
| gtk3 / native Wayland | | | | | |

Measured result from the available Linux environment:

| Front end | XID obtained | xwininfo sees it | Plug embedded | Page visible | Notes |
|---|---|---|---|---|---|
| gtk3 / X11 via Xvfb | no | not applicable | not run | not run | `libvclplug_gtk3lo.so`; relocated LibreOffice 25.2.3.2 returned `child XID none`. |
| gtk3 / X11 via Xvfb | no | not applicable | not run | not run | `libvclplug_gtk3lo.so`; LibreOffice 24.2.7.2 returned `a-no-handle` (`parent` and `child` XID none). |
| kf5 / X11 via Xvfb | no | not applicable | not run | not run | `libvclplug_kf5lo` + `libvclplug_qt5lo`; LibreOffice 24.2.7.2 returned `a-no-handle`. Xvfb is not a real KDE session, so the Qt path is still unqualified. |
| kf5 / X11, real display | no | not applicable | not run | not run | Same backends; LibreOffice 24.2.7.2 on `localhost:10.0` also returned `a-no-handle`. Not a KDE session, but not Xvfb either. |
| gen / X11, real display | no | not applicable | not run | not run | `libvclplug_genlo`; LibreOffice 24.2.7.2 on `localhost:10.0` returned `a-no-handle`. |
| gtk3 / native Wayland | no | not applicable | not run | not run | `libvclplug_gtk3lo`; LibreOffice 24.2.7.2 under headless weston returned `a-no-handle`. |
| gtk4 / X11, real display | no | not applicable | not run | not run | `libvclplug_gtk4lo`; LibreOffice 24.2.7.2 on `localhost:10.0` returned `a-no-handle`. |
| gtk3 / XWayland | no | not applicable | not run | not run | `libvclplug_gtk3lo.so`; relocated LibreOffice 25.2.3.2 returned `child XID none`. |

The `kf5`/`qt5` front ends were installed on 2026-12-08 and probed under Xvfb and on the real X11
display `localhost:10.0`; both returned `a-no-handle`. Neither is a KDE session, so the Qt/KDE path
remains unqualified rather than measured as working. The `gen` front end on the same real display
and GTK3 under native Wayland (headless weston) also returned `a-no-handle`. GTK4 on the real
display also returned `a-no-handle`. Every probed VCL front end now agrees on the seam; only a real
KDE session remains unqualified. Native Wayland and GTK4 are also unmeasured. These runs do not settle the general embedding decision, but they independently
show that the current `systemchildwindow` handle path does not provide an XID in the tested GTK3 sessions.
The compiled host therefore uses an undocked window for that measured case. It is not clipped to the
sidebar. The probe classifies handles as `a-no-handle`, `b-integer`, or `c-systemdependentxwindow` and
may plug only a child window of the last class.

A later live Calc run on display `:0` (log `/tmp/pluginhost-live.log`, 11:04) did receive a child XID.
`GtkPlug` rejected it (`parent is not a GtkSocket`), then the same WebKit view loaded in a top-level
window: `webhost|ready|mode=floating`, handshake, and `webhost|loaded`. `xwininfo -root -tree` mapped
`Plugin Host` at `200x851+10+45`. That window is not clipped to the sidebar.

## Decision table

| Result | Meaning | Next step |
|---|---|---|
| Page visible with gtk3 | Cross-process plug works in this setup | Move the web host into a helper process (also removes the WebKit link from `pluginhost.so`); keep `GtkPlug` code out of soffice |
| Visible only with kf5/qt5 | Same-process or cross-process plug needs a real child window | First Linux target: LibreOffice with the Qt/KDE front end on X11; document it; no core patch |
| Not visible anywhere, but XID exists | Window exists, embedding refused | Core patch exposing the toolkit widget (`pWidget`), or a separate floating window as an interim |
| No XID (Wayland only) | Handle API gives nothing | Run LibreOffice on X11 (XWayland) as a requirement, or core patch |

Limit of this spike: `plug_webkit.py` embeds from a **separate process**, while `src/webhost_linux.cxx` currently
embeds **inside** soffice. A visible page here proves the out-of-process design (option b in
`REVIEW_2026-11-28.md` 9.3) and says nothing about GTK inside a Qt-based soffice. A third route, linking LibreOffice's
`vcl` to reach the GTK widget, needs no spike but ties the extension to one LibreOffice build.

An out-of-process host is attractive anyway (a WebKit crash cannot take down soffice); the spike also tells whether it
is possible without a LibreOffice patch.
