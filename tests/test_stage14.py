"""Stage 14 gate: GetImageDataFromSelection returns real bytes for a selected image.

Run with the LibreOffice python: LO_PROGRAM=<lo>/program <lo>/program/python tests/test_stage14.py
Needs PLUGINHOST_PLUGIN=probe-real (the probe polls the method while the page is live).
The harness inserts a generated PNG into Writer, selects it, and waits for the probe's
plugin-test|image_data log line with a base64 payload.
"""
import base64
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import harness  # noqa: E402

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAABQAB"
    "h6FO1AAAAABJRU5ErkJggg=="
)


def run():
    png_path = "/tmp/ph-run/probe-image.png"
    with open(png_path, "wb") as fh:
        fh.write(PNG_1PX)
    office = harness.Office().start()
    try:
        doc = office.new_document("writer")
        text = doc.getText()
        cursor = text.createTextCursor()
        graphic = office.ctx.ServiceManager.createInstanceWithContext(
            "com.sun.star.graphic.GraphicProvider", office.ctx)
        from com.sun.star.beans import PropertyValue

        def prop(name, value):
            p = PropertyValue()
            p.Name = name
            p.Value = value
            return p

        img = graphic.queryGraphic((prop("URL", "file://" + png_path),))
        shape = doc.createInstance("com.sun.star.text.TextGraphicObject")
        shape.setPropertyValue("Graphic", img)
        text.insertTextContent(cursor, shape, False)
        # A text-range transferable never carries image/png: select the graphic object itself.
        doc.getCurrentController().select(shape)
        harness.show_sidebar_deck(office, doc.getCurrentController().getFrame(), "PluginHostDeck")
        deadline = time.time() + 30
        while time.time() < deadline:
            hits = [l for l in harness.read_log_lines() if "plugin-test|image_data|" in l]
            if hits and '"undefined"' not in hits[-1] and "no-image-in-timeout" not in hits[-1]:
                return True
            time.sleep(0.5)
        return False
    finally:
        office.stop()


if __name__ == "__main__":
    ok = run()
    print(f"stage14 image_data: {'PASS' if ok else 'FAIL'}")
    sys.exit(0 if ok else 1)
