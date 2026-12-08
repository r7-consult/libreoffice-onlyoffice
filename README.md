# Plugin host for LibreOffice

One LibreOffice extension hosts existing ONLYOFFICE web plugins. On Linux, the sidebar opens the plugin in a separate WebKitGTK window. The host implements a subset of the ONLYOFFICE API: its QuickJS-ng command engine maps supported document operations to UNO.

## Status

**Try it in Calc without building LibreOffice.** With the prebuilt `dist/pluginhost-linux_x86_64.oxt` in place, run:

```sh
LO_PROGRAM=/path/to/libreoffice/program ./run-calc.sh
```

Use the program directory of your LibreOffice installation (minimum 7.6; tested here on 25.2 and 25.8). Dismiss the Welcome dialog if shown. In the **right-hand sidebar**, click **Plugin Host**; expect a separate window titled **Plugin Host**, not content docked inside the sheet. The launcher defaults to the bundled Hello fixture. To use your own plugins, set `PLUGINHOST_PLUGINS_DIR` to their parent directory. See [measured actions and limitations](docs/RESULTS.md).

The Linux launcher and its install/remove helpers require Python 3 for profile paths. By default the launcher installs the OXT. If the extension is already installed in the selected profile, skip installation on subsequent starts:

```sh
PH_INSTALL=0 LO_PROGRAM=/path/to/libreoffice/program ./run-calc.sh
```

Use the same `PH_PROFILE_DIR` on both runs if you set one. Reuse does not need the original OXT, and it does not install or update the extension. Quit the office using that profile before reinstalling or switching plugin environment settings.

To try the tested Date Picker rather than Hello, use the `sdkjs-plugins/content` directory from [the pinned marketplace checkout](https://github.com/ONLYOFFICE/onlyoffice.github.io/tree/82f3349aaa9d6baa7201a4bf309d0763afd23cb8/sdkjs-plugins/content/datepicker); the plugin is not bundled:

```sh
PLUGINHOST_PLUGIN=datepicker PLUGINHOST_PLUGINS_DIR=/path/to/sdkjs-plugins/content \
  LO_PROGRAM=/path/to/libreoffice/program ./run-calc.sh
```

Select a few cells in a scratch sheet, open **Plugin Host**, and click **Insert date**. With **Keep cell formatting** unchecked, insertion clears the selected cells’ original formatting and notes. One Calc Undo restores the selection’s previous contents and formatting.

To try Chinese Formatter with the **same extension** and marketplace checkout:

```sh
PLUGINHOST_PLUGIN=chineseautoformattool PLUGINHOST_PLUGINS_DIR=/path/to/sdkjs-plugins/content \
  LO_PROGRAM=/path/to/libreoffice/program ./run-calc.sh
```

In a scratch sheet, enter `你好,世界!`, select that cell, open **Plugin Host** in Calc, then click **Force Full-width** in its detached window. The cell should read `你好，世界！`; Ctrl+Z in Calc restores the original. To convert the punctuation in the other direction, start with `你好，世界！` and click **Force Half-width**. **Select plain text only:** when any punctuation changes, the upstream plugin writes back values for the whole selection and can replace a selected formula with its result.

Click **Settings** in the detached plugin window to open the punctuation form. Press **Escape** to close it; **Return** reopens it from the Settings button. You can also close it with **Save**. Opening and closing without edits leaves the sheet and Undo history unchanged. To leave commas alone, uncheck **Comma** and click **Save**. Reopen Settings to see it unchecked; in the same Calc session, **Force Full-width** now changes `你好,世界!` to `你好,世界！`. If you save the ODS before opening Plugin Host, the setting also survives quitting Calc and reopening that same file with the same profile and plugin data directory (tested on Linux 25.2.3.2 and 25.8.7.3). This does not imply it follows the file elsewhere. [Test results](docs/RESULTS.md#calc-chinese-formatter-settings).

To try [the upstream Add comment sample](https://github.com/ONLYOFFICE/sdkjs-plugins/tree/06c4b858e6f1f49b27257c707f0bf71884e141d5/example_add_comment_in_cell), point the launcher at the directory **containing** its plugin folder:

```sh
PLUGINHOST_PLUGIN=example_add_comment_in_cell PLUGINHOST_PLUGINS_DIR=/path/to/sdkjs-plugins \
  LO_PROGRAM=/path/to/libreoffice/program ./run-calc.sh
```

Select **one cell without a note**, open **Plugin Host**, enter some text, and click **Add comment**. Calc adds a note without changing the cell value. Ctrl+Z removes the note. The host refuses existing notes and multi-cell selections instead of overwriting or guessing.

## Key documents

- `docs/DECISION_LOG.md`: decisions taken by the user, and where each one is applied
- `docs/FULL_API_STATUS.md`: status of the full API work that needs no binary
- `docs/TEST_RUNNER.md`: the headless test runner
- `docs/PLAN_FULL_API.md`: the full API plan
- `docs/PLAN_NEXT.md`: next steps
- `docs/adr/`: architecture decision records (ADR-002 permission policy, ADR-003 mapped-limited rules)
- `docs/LINUX_BUILD.md`: Linux build steps
- `docs/LINUX_AGENT_PROMPT.md`: the prompt for the coding agent on the Linux host (first build and pilot run)
- `docs/REVIEW_2026-11-28.md`: review history; section 10 is the current plan

## Licence

AGPL-3.0. See `LICENSE` and `docs/LICENSING.md`.

## Running the Node tests

The tests need Node.js only:

```
node tests/test_runtime.js
node tests/test_api_shim.js
```

Passing these tests does not show that the C++ code works.
