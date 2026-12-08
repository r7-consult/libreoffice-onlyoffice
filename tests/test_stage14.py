"""Stage 14: a selected Writer graphic reaches the plugin as {src, width, height}.

Use the LibreOffice Python and an isolated profile with the test OXT installed
and the default sidebar deck (so the probe first opens after selection).
"""
import base64
import json
import os
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

# Valid 2 x 1 RGB PNG (red, green). Non-square so swapped dimensions fail.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAABCAIAAAB7QOjdAAAAD0lEQVR4nGP4z8DA8J8BAAf/Af8B"
    "f4mnAAAAAElFTkSuQmCC"
)
RESULT = "|plugin-test|image_data|"
HANDSHAKE = "|protocol|handshake|probe-real|"


def check_image(payload):
    image = json.loads(payload)
    if not isinstance(image, dict):
        raise ValueError("expected image object")
    prefix = "data:image/png;base64,"
    src = image.get("src")
    if not isinstance(src, str) or not src.startswith(prefix):
        raise ValueError("expected PNG data URL in src")
    png = base64.b64decode(src[len(prefix):], validate=True)
    if len(png) < 33 or not png.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"):
        raise ValueError("missing PNG signature or IHDR")
    dims = struct.unpack_from(">II", png, 16)
    reported = (image.get("width"), image.get("height"))
    if any(type(n) is not int for n in reported) or reported != dims or dims != (2, 1):
        raise ValueError(f"expected 2 x 1; PNG has {dims}, API reports {reported}")
    print(f"stage14: selected {dims[0]} x {dims[1]} PNG, {len(png)} bytes")


def run():
    os.environ.update(PLUGINHOST_PLUGIN="probe-real", PLUGINHOST_TEST_MODE="1",
                      PLUGINHOST_PLUGINS_DIR=str(Path(__file__).resolve().parent / "plugins"))
    start = harness.log_mark()
    office = harness.Office().start()
    try:
        doc = office.new_document("writer")
        try:
            controller = doc.getCurrentController()
            frame = controller.getFrame()
            frame.activate()
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "probe.png"
                path.write_bytes(PNG)
                url = office.uno.createUnoStruct("com.sun.star.beans.PropertyValue")
                url.Name, url.Value = "URL", path.as_uri()
                provider = office.ctx.ServiceManager.createInstanceWithContext(
                    "com.sun.star.graphic.GraphicProvider", office.ctx)
                shape = doc.createInstance("com.sun.star.text.TextGraphicObject")
                shape.Graphic = provider.queryGraphic((url,))
                text = doc.getText()
                text.insertTextContent(text.createTextCursor(), shape, False)
            if not controller.select(shape):
                raise RuntimeError("Writer did not select the inserted graphic")
            mark = harness.log_mark()
            if any(HANDSHAKE in line for line in harness.read_log_lines()[start:mark]):
                raise RuntimeError("probe restored before selection; use a default-deck test profile")
            harness.show_sidebar_deck(office, frame, "PluginHostDeck")
            hits = harness.wait_for_new_log(mark, lambda line: RESULT in line)
            if not hits or not any(HANDSHAKE in line for line in harness.read_log_lines()[mark:]):
                raise RuntimeError("no fresh probe handshake and result after selection")
            check_image(hits[0].split(RESULT, 1)[1])
        finally:
            doc.close(True)  # discard fixture edits before terminate() can ask to save
    finally:
        office.stop()
    return True


if __name__ == "__main__":
    try:
        run()
    except (RuntimeError, ValueError) as err:
        sys.exit(f"stage14 image_data: FAIL: {err}")
    print("stage14 image_data: PASS")
