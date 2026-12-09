# Linux build: first compile and first run

To **run the prebuilt OXT**, follow the [Calc quick start](../README.md#status); no LibreOffice or extension build is needed. The instructions below are for compiling the extension. The measured Linux build uses `src/webhost_linux.cxx`. [RESULTS](RESULTS.md) records the live tests and the GTK3 docking limitation.

Scope: Linux only (decision 8 in `docs/DECISION_LOG.md`), x86_64 first. aarch64 is accepted by the pack script but
nobody has thought about it further.

## 1. Read this before you start

- **LibreOffice version.** This branch targets the official Linux x86_64 LibreOffice **7.5.3.2** runtime and matching SDK. Ubuntu 22.04 (jammy) ships 7.3.x.
  The requirement uses the `LibreOffice-minimal-version` element, which is compared with the real version (the old
  `OpenOffice.org-minimal-version` element is compared with 4.1 on every build and would refuse the package everywhere).
  On jammy the library can compile, but `unopkg add` will refuse the package. Use Ubuntu 24.04, a LibreOffice from
  the Document Foundation `.deb` packages, or another office >= 7.5.3.2 for the install and run steps. (Jammy and
  "7.3.x" are from memory, check with `apt-cache policy libreoffice-dev`.)
- **Sidebar docking is blocked for the tested GTK3 runtimes.** The compiled `src/webhost_linux.cxx` attempts a
  `GtkPlug`, but LibreOffice 25.2.3.2 exposes no child X11 handle under GTK3/X11 or GTK3/XWayland. The backend
  therefore keeps the same WebKit view in an undocked `GtkWindow`; live rendering and window reuse are measured.
  This is a native-handle/VCL seam for the tested runtime, not a universal Linux verdict. Qt/KDE, native Wayland,
  and any second browser backend remain deferred (`docs/TEST_MATRIX_LINUX_MACOS.md` rows 1 to 4).
- **Build result.** `scripts/build.sh` now completes and writes `build/bin/pluginhost.so`; see `docs/RESULTS.md`.

## 2. Prerequisites

| What | Package (Debian/Ubuntu) | Minimum |
|---|---|---|
| C++17 compiler, make | `build-essential` | GCC 9 or newer (jammy has 11); not checked |
| CMake | `cmake` | 3.20 (`src/CMakeLists.txt`); jammy has 3.22 |
| Ninja (optional, else Make) | `ninja-build` | any |
| pkg-config | `pkg-config` | any |
| LibreOffice SDK and headers | `libreoffice-dev`, `libreoffice-dev-common` | same version as the office you will run |
| Office program folder (types, unopkg) | `libreoffice-core`, `libreoffice-common` | same |
| GTK 3 | `libgtk-3-dev` | pkg-config module `gtk+-3.0` |
| WebKitGTK, libsoup 3 flavour | `libwebkit2gtk-4.1-dev` | `webkit2gtk-4.1` ≥ 2.40 (Settings uses the main-frame response check); tested with 2.50.6 |
| X11 headers (`gdk/gdkx.h`, `gtk/gtkx.h`) | `libx11-dev` | any |
| Tools | `python3`, `zip`, `unzip`, `readelf` (binutils), `curl`, `git` | any |
| Python UNO bridge (`tests/run_member.py`, `tests/pilot_python_uno.py`) | `python3-uno` | same version as the office; `import uno` must work |
| Node.js | `nodejs` | the tests use plain CommonJS; Node 16 or newer is a safe guess, jammy's Node 12 is untested |

```
sudo apt-get update
sudo apt-get install build-essential cmake ninja-build pkg-config \
    libreoffice-dev libreoffice-dev-common libreoffice-core libreoffice-common \
    libgtk-3-dev libwebkit2gtk-4.1-dev libx11-dev python3 python3-uno nodejs zip unzip binutils curl git
```

To run the extension you also need an office with Writer and Calc and, for the embedding question above, a Qt VCL
plugin package. Package names differ by distribution; not checked. A container with the build packages is in
`docker/Dockerfile.linux` (not built yet).

The defaults in the scripts are the Debian/Ubuntu layout: `LO_SDK=/usr/lib/libreoffice/sdk`,
`LO_PROGRAM=/usr/lib/libreoffice/program`. Export both if your office lives elsewhere.

## 3. Command sequence (rebuild/package steps measured; remaining live rows are conditional)

Run from the repository root (`plugin-host/`). Use `bash scripts/...` so that file modes do not matter.

For this branch install or unpack **both** the [7.5.3.2 Linux x86_64 runtime and SDK](https://downloadarchive.documentfoundation.org/libreoffice/old/7.5.3.2/deb/x86_64/) into the same tree. Set these variables first (adjust `root` for an extracted installation). Use a new build directory so newer generated headers cannot leak into this build:

```bash
root=/opt/libreoffice7.5
export LO_PROGRAM="$root/program" LO_SDK="$root/sdk"
export LIBREOFFICE="$LO_PROGRAM/soffice" UNOPKG="$LO_PROGRAM/unopkg"
export PH_BUILD_DIR="$PWD/build/7.5.3.2" PH_TEST_HOOKS=OFF
export PH_GEN_DIR="$PH_BUILD_DIR/gen" PH_DIST_DIR="$PH_BUILD_DIR/dist"
export PH_OXT="$PH_DIST_DIR/pluginhost-linux_x86_64.oxt"
```

```
bash scripts/fetch_quickjs.sh        # third_party/quickjs-ng (checks a SHA-256, see the script header)
bash scripts/gen_uno_headers.sh      # $PH_GEN_DIR (cppumaker, all types)
bash scripts/build.sh                # Release build; PH_TEST_HOOKS=ON for a test build (default OFF)
bash scripts/pack.sh                 # $PH_OXT with the settings above
bash scripts/install-linux.sh --profile "$HOME/pluginhost-profile" --oxt "$PH_OXT"
```

Settings are environment variables: `LO_SDK`, `LO_PROGRAM`, `PH_GEN_DIR`, `PH_QUICKJS_DIR`, `PH_BUILD_DIR`,
`PH_TEST_HOOKS`, `PH_JOBS` (see each script header). Every script prints each command before it runs it and stops at
the first error.

## 4. Where the outputs are

| Output | Path |
|---|---|
| Generated UNO headers | `build/gen/com/sun/star/...` |
| Shared library | `build/bin/pluginhost.so` (`PREFIX ""` and `LIBRARY_OUTPUT_DIRECTORY` in `src/CMakeLists.txt`). `build.sh` prints the path it found. |
| Staging folder for the package | `build/oxt/` (and the file list in `build/oxt-files.txt`) |
| Package | `dist/pluginhost-linux_x86_64.oxt` |

`pack.sh` writes the Linux versions of `META-INF/manifest.xml`, `pluginhost.components` and `description.xml` into
the staging folder only. The tracked files stay the Windows ones. The library file name goes into the `uri` of the
components file exactly as built: LibreOffice passes that `uri` to `osl::Module` unchanged and adds no `lib` prefix
or `.so` suffix (`cppuhelper/source/shlib.cxx`).

## 5. Install into a private test profile and start the office (target: LibreOffice 7.5.3.2)

```
bash scripts/install-linux.sh --profile "$HOME/pluginhost-profile" --oxt "$PH_OXT"
export PLUGINHOST_LOG="$HOME/pluginhost.log"
profile_uri=$(python3 scripts/profile-uri.py "$HOME/pluginhost-profile") || exit 1
"$LO_PROGRAM/soffice" "-env:UserInstallation=$profile_uri" --norestore --writer
```

- Close every office that uses the same profile before `install-linux.sh` or `uninstall-linux.sh`.
- `bash scripts/uninstall-linux.sh --profile "$HOME/pluginhost-profile"` removes the extension (identifier `org.example.pluginhost`).
- Plugin folder: `$XDG_DATA_HOME/PluginHost/plugins`, else `~/.local/share/PluginHost/plugins` (`src/paths.cxx`).
  Folder names must be DNS labels (`a-z`, `0-9`, `-`); others, and symlinked folders, are skipped with a log line.
- **Ungated (release and test builds):** `PLUGINHOST_PLUGIN` (which plugin the panel shows, by folder name) and
  `PLUGINHOST_PLUGINS_DIR` (plugin folder) are plain `getenv` reads (`src/plugin_panel.cxx`, `src/paths.cxx`), so a
  release build honours them. This is what lets the live bad-resource gate (`tests/test_stage10b.py`) drive a specific
  fixture on a release build with no `PH_TEST_HOOKS`. `PLUGINHOST_LOG` also works in both.
- **Test builds only** (`PH_TEST_HOOKS=ON`): `PLUGINHOST_TEST_MODE`, `PLUGINHOST_API_DIR`, `PLUGINHOST_TEST_SERVICE`.
- Open the sidebar deck "Plugin Host". Look in `$PLUGINHOST_LOG` for lines in the form `area|event|detail`:
  `panel|created`, `webhost|created`, or `webhost|error|...`.
- To try the Qt plugin: `SAL_USE_VCLPLUGIN=kf5 soffice ...` (or `qt5`), under an X11 or XWayland session
  (`GDK_BACKEND=x11`). To see the gtk3 failure: `SAL_USE_VCLPLUGIN=gtk3`.
- Pin the locale for tests: `LC_ALL=en_US.UTF-8` or `C.UTF-8` (the default sheet name `Sheet1` is English).

## 6. Run the tests that need no office (measured gate)

```
bash scripts/run_stage_tests.sh
```

It runs every `tests/test_*.js` with `node`, `py_compile` on `tests/*.py` and `scripts/*.py`, and
`tests/check_xml.py`. The schema part of `check_xml.py` prints SKIPPED unless `LO_SRC` points to a LibreOffice source
tree. Single tests: `node tests/test_runtime.js`.

The stage tests `tests/test_stage1.py` to `test_stage7.py` are **not** run by this script. They start a real office
and were written for Windows. What a Linux port needs:

1. `tests/harness.py`: `soffice.exe` becomes `soffice`; the profile URL `file:///` + path becomes `file://` + an
   absolute path (otherwise four slashes); the "run `scripts\env.ps1`" messages.
2. A shell replacement for `scripts/env.ps1` and `scripts/run_all.ps1`: set `LO_PROGRAM`, `PLUGINHOST_PROFILE_DIR`,
   `PLUGINHOST_PLUGINS_DIR` (copy `tests/plugins/hello`), `PLUGINHOST_PLUGIN=hello`, `PLUGINHOST_TEST_MODE=1`,
   `PLUGINHOST_LOG`.
3. A Python with the `uno` module: the office's own Python (not shipped by the Debian packages) or
   `python3-uno` from the distribution with `LO_PROGRAM` on `sys.path`.
4. A display: a real X11 session, or Xvfb. Note that the sidebar needs a window; the embedding limits above decide
   whether stages 2 to 7 can pass at all.
5. `tests/test_stage7.py`: replace the PowerShell kill of `msedgewebview2.exe` by a kill of the WebKit child
   processes of `soffice.bin` (for example `WebKitWebProcess`) and check that `webhost|renderer_failed` is logged
   (the Linux host logs it in `onProcessTerminated`).
6. `tests/run_member.py` already picks `soffice` and `/usr/lib/libreoffice/program` on Linux; it needs
   `-DPH_TEST_HOOKS=ON`, and its UNO socket start-up is unverified.
7. Set `LO_SRC` to a LibreOffice source tree when schema/allow-list validation is required.

## 7. Known not to work yet

- **LibreOffice runtime and embedding remain unverified.** The Linux CMake/Ninja build and static checks are measured
  in `docs/RESULTS.md`; this does not establish live office behavior.
- **Sidebar-docked embedding**: see section 1. The GTK3 native-handle seam is measured as `FAIL (seam)` for the
  tested runtime; the undocked fallback is measured separately. No CEF fallback is implemented.
- **The separate WebKitGTK draft is not built:** the old `src/webhost_linux_webkitgtk.cxx` was removed (R12); it stayed outside the measured
  source list. The compiled backend is `src/webhost_linux.cxx`.
- **Not built/ready**: the first-use permission prompt (ADR-002), the "Plugin stopped" view, the Linux side of the
  stage tests, `api_bridge` fixes still listed as planned in `docs/REVIEW_2026-11-28.md`.
- **F3 to F8** of the full-API plan (generic bridge compile, conversion layer, headless runner, Document Builder
  expectations, recipes) wait for the Linux build (`docs/FULL_API_STATUS.md`, decisions 10 and 11).
- **TestRunner** (`docs/TEST_RUNNER.md`): written, not compiled; threading and `createSingleComponentFactory` behaviour
  are unverified.
- macOS is out of scope. Flatpak and Snap offices cannot load the host WebKitGTK.

## 8. What to report back after the first compile

Paste verbatim, not summarised:

1. `uname -a`, `lsb_release -a`, `g++ --version`, `cmake --version`, `apt-cache policy libreoffice-dev libwebkit2gtk-4.1-dev`.
2. The output of each script up to the first failure (`fetch.log`, `gen.log`, `build.log` if you used the workflow
   or `tee`). For compile errors: the **first 50 error lines, exactly as printed**, with the file and line. Do not
   fix several unrelated errors before reporting the first batch.
3. Whether the QuickJS SHA-256 matched (the script prints the value).
4. After a successful build: the output of `scripts/pack.sh` (file list) and `unzip -p dist/*.oxt pluginhost.components`.
5. First run: output of `unopkg list`, the contents of `$PLUGINHOST_LOG`, which VCL plugin and session type
   (`echo $XDG_SESSION_TYPE`, `SAL_USE_VCLPLUGIN`), and a yes/no for "panel visible" and "plugin page visible".
6. Any `Gtk-ERROR` or `GLib-GObject-WARNING` line printed to the terminal (criterion 8).
7. Result of `bash scripts/run_stage_tests.sh` (the summary block).
