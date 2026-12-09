"""Physically click a pinned Text Highlighter button (system Python, X11)."""
import argparse
import subprocess
import sys
import time


# The upstream index.html has no <title>; identify WebKit's document by its URI.
DOCUMENT_URI = "pluginhost://texthighlighter.plugin.invalid/index.html"
LABELS = ("Apply", "Revert")


def _find_target(label):
    import pyatspi as at
    from gi.repository import GLib

    def walk(node, path=(), in_frame=False, in_document=False):
        try:
            role = node.getRoleName()
            name = node.name or ""
            path = path + ((role, name),)
            if role == "frame":
                if name != "Plugin Host":
                    return None
                in_frame, in_document = True, False
            elif role == "document web":
                if not in_frame or node.queryDocument().getAttributeValue("URI") != DOCUMENT_URI:
                    return None
                in_document = True
            elif in_document and role == "push button" and name == label:
                state = node.getState()
                if all(state.contains(s) for s in (at.STATE_SENSITIVE, at.STATE_VISIBLE, at.STATE_SHOWING)):
                    x, y, w, h = node.queryComponent().getExtents(at.DESKTOP_COORDS)
                    if min(x, y) >= 0 and min(w, h) > 0:
                        return path, (x, y, w, h)
            if len(path) < 18:
                for i in range(min(node.childCount, 120)):
                    hit = walk(node[i], path, in_frame, in_document)
                    if hit is not None:
                        return hit
        except (GLib.Error, IndexError, NotImplementedError):
            pass  # The panel may be rebuilding its accessible tree.
        return None

    return walk(at.Registry.getDesktop(0))


def physical_click(label, timeout=40):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        hit = _find_target(label)
        if hit is not None:
            path, (x, y, w, h) = hit
            subprocess.run(["xdotool", "mousemove", str(x + w // 2), str(y + h // 2),
                            "click", "1"], check=True, timeout=5)
            ancestry = " > ".join(f"{role}:{name!r}" for role, name in path)
            print(f"CLICKED {ancestry} URI {DOCUMENT_URI} EXTENTS {x},{y} {w}x{h}", flush=True)
            return 0
        time.sleep(0.2)
    print(f"NOT FOUND: {label!r} in Plugin Host at {DOCUMENT_URI}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", choices=LABELS)
    sys.exit(physical_click(parser.parse_args().label))
