# Prompt for the coding agent on the Linux host

> **Supersession note (2026-12-01):** This prompt’s historical claim that nothing had been compiled, packaged, installed, or run is superseded by the measured Linux evidence in `docs/RESULTS.md`. The active compiled backend is `src/webhost_linux.cxx`. Native, static-hardening, packaging, provisioning, and install/uninstall gates have measured PASS results. Sidebar docking, live renderer/resource failure classification, and two-document isolation remain unverified. Keep the step instructions and historical details below for any still-open evidence work.

Copy everything below the line into the agent (for example Claude Code started in the repository folder).

---

You are working on **plugin-host**, a LibreOffice extension that runs ONLYOFFICE-style plugins: an HTML page in a
WebKitGTK view in the sidebar, plus plugin commands run in an embedded QuickJS-ng engine that calls UNO through a
policy-checked bridge. Repository: `https://github.com/r7-consult/libreoffice-onlyoffice.git`, branch
`plugin-host-draft`. This document preserves the original Windows-era execution plan. Current Linux evidence is recorded in `docs/RESULTS.md`: `src/webhost_linux.cxx` is the active compiled backend, and native, static-hardening, packaging, provisioning, and install/uninstall gates have measured PASS results. Sidebar docking, live renderer/resource failure classification, and two-document isolation remain unverified. Use the fixed order below for still-open evidence work and fix only what blocks each step.

## Read first (in this order)

1. `docs/REVIEW_2026-11-28.md` section 10 (the current plan; 10.5 is your task list).
2. `docs/LINUX_BUILD.md` (prerequisites, commands, output paths).
3. `docs/DECISION_LOG.md` (decisions you must not change).
4. `docs/SPIKE_EMBEDDING.md` (step 2) and `docs/UNO_MAPPING.md` (the ten pilot members).

## Rules

- **Do not re-open decisions** in `docs/DECISION_LOG.md`: Linux only, WebKitGTK, test switches compile-time only
  (`PH_TEST_HOOKS`), no permission prompt (plugins without `hostPermissions` get document.read, document.edit, menu),
  pilot = the ten members in `docs/UNO_MAPPING.md`, AGPL-3.0, internal use only.
- **Fix only what blocks the current step.** Compile errors: the smallest change that compiles, no refactoring, no
  features. Record every fix as one line in `docs/RESULTS.md` (file:line, error, fix).
- **Never weaken a check to make a test pass**: no edits to `tests/expected/*.json`, the allowlist, the denylist,
  permission checks, the watchdog, caps or the content-security policy. If an expectation looks wrong, report it with
  the evidence (for example `tests/pilot_python_uno.py` output) and stop.
- **Stop and report after each step** (format below). Continue to the next step only if the step passed, or if the
  user tells you to.
- **System packages:** list what is missing and ask the user before running `sudo apt-get install`.
- **QuickJS download:** `scripts/fetch_quickjs.sh` checks a SHA-256 that was never verified. If it does not match, stop
  and report the hash it printed. Do not set `PH_ALLOW_UNVERIFIED=1` or change the hash yourself.
- **Git:** work on `plugin-host-draft`. Commit after each step with a message that names the step. Push with
  `git push origin plugin-host-draft`. Never force-push, never rewrite history, never commit `third_party/`, `build/`,
  `dist/` or profiles.
- Use a private LibreOffice profile for everything (`-env:UserInstallation=file:///tmp/ph-...`), never the user's own.
- Pin the locale for tests: `export LC_ALL=en_US.UTF-8` (or `C.UTF-8`); the expectations assume the English sheet
  name `Sheet1`.

## Step 0. Environment report (no changes)

```
uname -a; lsb_release -a; g++ --version; cmake --version; node --version; python3 --version
soffice --version
apt-cache policy libreoffice-dev libwebkit2gtk-4.1-dev python3-uno
pkg-config --modversion gtk+-3.0 webkit2gtk-4.1 libsoup-3.0
echo "$XDG_SESSION_TYPE"; ls /usr/lib/libreoffice/program/libvclplug_*
python3 -c "import uno; print('uno ok')"
```

On the `7.5.3.2` branch, use **LibreOffice 7.5.3.2** and its matching SDK. The content-security policy needs WebKitGTK
**2.36 or newer**. Report both. Then run `bash scripts/run_stage_tests.sh` (no office needed) and report its summary.

## Step 1. Ground truth with plain Python-UNO (no build)

```
soffice --headless --norestore --nologo --nodefault \
  -env:UserInstallation=file:///tmp/ph-oracle --accept="socket,host=localhost,port=2002;urp;" &
python3 tests/pilot_python_uno.py --port 2002
```

Pass: `pilot_python_uno: 0 failure(s)`. Any FAIL means the UNO mapping in `docs/UNO_MAPPING.md` is wrong. Report it
and do not change code. Stop soffice afterwards.

## Step 2. Embedding spike (needs a desktop session)

Follow `docs/SPIKE_EMBEDDING.md`: run `python3 spikes/embed/probe_uno.py --plug` once per installed VCL front end
(`SAL_USE_VCLPLUGIN=gtk3`, `kf5` or `qt5`, `gen`), on X11 or XWayland (`GDK_BACKEND=x11`). Fill in the results table in
that file. The user must say whether the light-blue "SPIKE OK" page appeared **inside** the Writer window, so ask them.
Without a desktop session, skip this step and say so.

## Step 3. Test build

```
bash scripts/fetch_quickjs.sh
bash scripts/gen_uno_headers.sh        # build.sh says if the SDK already ships the headers
PH_TEST_HOOKS=ON bash scripts/build.sh
```

Expected output: `build/bin/pluginhost.so`. Historical note: `src/webhost_linux_webkitgtk.cxx` (removed R12) carried most compile errors: its
WebKitGTK and libsoup calls were never checked against headers. The code uses LibreOffice SDK mode (not
`LIBO_INTERNAL_ONLY`): no brace-initialised `Sequence`, explicit `::rtl::OUString`, no implicit `Reference` up-casts.
Then check the exports: `nm -D --defined-only build/bin/pluginhost.so | grep component_` must list
`component_getFactory`.

## Step 4. Pilot through the real engine (test build)

```
bash scripts/pack.sh                   # dist/pluginhost-linux_x86_64.oxt
LO_PROGRAM=/usr/lib/libreoffice/program python3 tests/run_member.py --all
```

`run_member.py` installs the `.oxt` into a fresh profile with `unopkg`, starts headless soffice with the TestRunner
service enabled and runs the ten tests in `tests/members/` against `tests/expected/`. Exit code 0 = all passed,
1 = a test failed, 2 = could not run. Report each test's line.

Then the crash check (a UNO exception must not end soffice). `GetRange` alone makes no UNO call, so read the bad range:
create a scratch test `tests/members/_scratch/CrashCheck.js` (copy the shape of
`tests/members/cell/ApiWorksheet/GetRange.js`, id `crash-check`, `run` returns
`{ value: ctx.target.GetRange("x").GetValue() }`) and `tests/expected/crash-check.json` with `{"value": null}`
(the runner refuses a test without an expectation). Run
`python3 tests/run_member.py --test tests/members/_scratch/CrashCheck.js tests/members/cell/ApiWorksheet/GetName.js`.
Pass: the crash check reports an engine error (it is expected to fail) **and** the GetName test after it still runs
and passes, which proves soffice survived. If soffice dies, report the last 50 lines of its output. Delete both
scratch files afterwards; do not commit them.

## Step 5. Release build and panel

```
bash scripts/build.sh                  # PH_TEST_HOOKS=OFF
bash scripts/pack.sh
bash scripts/install.sh -s -p /tmp/ph-profile
PLUGINHOST_LOG=/tmp/pluginhost.log soffice -env:UserInstallation=file:///tmp/ph-profile --norestore --writer
```

Ask the user to open the sidebar deck "Plugin Host" in Writer and in Calc and say what they see. Report
`/tmp/pluginhost.log` (lines `panel|created`, `webhost|created`, `webhost|error|...`). Repeat with
`SAL_USE_VCLPLUGIN=kf5` (or `qt5`) under X11 if installed.

## Report format (after every step)

```
STEP <n>: PASS | FAIL | SKIPPED
Evidence: <exact command and the key output lines, not a summary>
Fixes made: <file:line - change - why>, also added to docs/RESULTS.md
Commit: <hash> pushed to plugin-host-draft (or: nothing to commit)
Open questions for the user: <...>
```

Report faithfully: if something failed or was skipped, say so with the output. Do not mark anything PASS without the
output that shows it.
