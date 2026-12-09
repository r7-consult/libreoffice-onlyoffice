# Spike: embedding the web view on Linux

**Decision (updated 2026-12-08): keep the undocked WebKitGTK window.** The probe asks whether a UNO
`systemchildwindow` exposes a child XID suitable for a cross-process plug. No row below supplied one.

Background (verified in the LibreOffice source, see `docs/REVIEW_2026-11-28.md`): on Linux the UNO API returns only an
X11 window id (`SystemDependentXWindow`). Under the gtk3 front end that id belongs to a GDK window of the soffice process
itself, so that id alone is insufficient for `GtkPlug`. The Qt/KDE X11 path was a candidate for a
foreign child window; the measured kf5 runs did not establish that it supplies one.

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

## Measured results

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

The probe asks for `SYSTEM_XWINDOW`, including on native Wayland. With no child XID it returns 2
before launching `plug_webkit.py`: the plug and visual checks did not run. These are handle measurements,
not plugin-action tests. A real KDE desktop remains unmeasured.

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
| No child XID (also observed on X11) | This query supplies no plug target | Use the undocked host; changing the display protocol alone is not a demonstrated fix |

Limit of this spike: `plug_webkit.py` embeds from a **separate process**, while `src/webhost_linux.cxx` currently
embeds **inside** soffice. A visible page here proves the out-of-process design (option b in
`REVIEW_2026-11-28.md` 9.3) and says nothing about GTK inside a Qt-based soffice. A third route, linking LibreOffice's
`vcl` to reach the GTK widget, needs no spike but ties the extension to one LibreOffice build.

An out-of-process host is attractive anyway (a WebKit crash cannot take down soffice); the spike also tells whether it
is possible without a LibreOffice patch.
