"""Stage 12: enforce empty and read-only hostPermissions in live office sessions.

Use a PH_TEST_HOOKS build and point PLUGINHOST_PLUGINS_DIR at tests/plugins.
An empty grant cannot LogTest, so check both host denials. For read-only,
verify the method replies in the page and the final Writer body through UNO.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402


def check_fixture(plugin):
    os.environ["PLUGINHOST_PLUGIN"] = plugin
    mark = harness.log_mark()
    office = harness.Office().start()
    doc = None
    try:
        readonly = plugin == "hello-readonly"
        doc = office.new_document("writer" if readonly else "calc")
        if readonly:
            harness.select_all_text(doc)
        frame = doc.getCurrentController().getFrame()
        frame.activate()  # stage 8 showed frames must be activated before deck activation
        harness.show_sidebar_deck(office, frame, "PluginHostDeck")

        def wait(fragment):
            return harness.wait_for_new_log(mark, lambda line: fragment in line, timeout=30)

        assert wait(f"|webhost|created|{plugin}|"), f"no session for {plugin}"
        assert wait(f"|protocol|handshake|{plugin}|"), f"no handshake for {plugin}"
        if readonly:
            marker = "|plugin-test|readonly_replies|"
            replies = wait(marker)
            assert replies, "no read-only probe results"
            actual = json.loads(replies[-1].split(marker, 1)[1])
            body = doc.getText().getString()
            print("readonly replies:", actual, "Writer body:", repr(body))
            denied = "PermissionDenied: plugin lacks document.edit"
            assert actual == {"GetSelectedText": "abc", "PasteText": denied,
                              "ReplaceCurrentWord": denied}, actual
            assert body == "abc", body
        else:
            # The raw "command" channel shares document.edit; it must be denied AND replied to (the
            # hello-deny fixture fires it so this line proves the fix in protocol_adapter.cxx).
            # executeMethod denials carry the method name and the encoded args
            # (`executeMethod|GetSelectedText|[]`); raw command/callCommand denials have no
            # single method name/args and keep the shorter shape.
            for fragment in ["|protocol|denied|{}|executeMethod|GetSelectedText|[]|needs document.read".format(plugin),
                             f"|protocol|denied|{plugin}|callCommand|needs document.edit",
                             f"|protocol|denied|{plugin}|command|needs document.edit"]:
                assert wait(fragment), fragment
        assert not any("|webhost|created|hello|" in line for line in harness.read_log_lines()[mark:])
    finally:
        if doc is not None:
            try:
                doc.close(True)
            except Exception:  # noqa: BLE001 - best effort during teardown
                pass
        office.stop()


def run():
    check_fixture("hello-deny")
    check_fixture("hello-readonly")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Stage 12 permission checks.")
    parser.add_argument("fixture", nargs="?", choices=("hello-deny", "hello-readonly"),
                        help="run one fixture (default: run both)")
    args = parser.parse_args()
    if args.fixture is None:
        result = run()
        print("stage12:", "PASS" if result else "FAIL")
        sys.exit(0 if result else 1)

    check_fixture(args.fixture)
    print(f"stage12 ({args.fixture}): PASS")
