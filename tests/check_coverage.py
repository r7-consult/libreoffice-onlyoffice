"""Static gate: read docs/API_COVERAGE.csv and validate every row.

The table used to be written by scripts/init_coverage.py but read by nothing, so its 2000+ rows were
untracked drift (a row could say DONE with no test, or cite a rule that does not exist). This gate makes
the states observable: a DONE or MAPPED-LIMITED row must name an existing test file, every `mlr` must be a
rule ADR-003 actually defines (parsed by the same function scripts/check_card.py uses, so the two cannot
drift apart), and every state must be one of the three known values. Stdlib only; no office needed.

It also closes the inverse hole: the table is generated from the ONLYOFFICE *example* corpus, so a member
the host really dispatches but no example calls had NO row at all and was invisible (`GetSelectionType`,
`GetImageDataFromSelection`). `check_dispatch_coverage()` greps the native bridge for every
`name == "Member"` comparison and requires a coverage row for the same kind and name, so implementing a member
without tracking it fails the build.
"""
import csv
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CSV_PATH = os.path.join(ROOT, "docs", "API_COVERAGE.csv")
HEADER = ["id", "kind", "member", "editors", "state", "mlr", "card", "test", "class"]
STATES = {"TODO", "DONE", "MAPPED-LIMITED"}
# The class column says WHICH shim class a finished object-method row actually covers. Without this a
# Writer-only `SetTextPr` could be marked DONE
# and silently claim Calc/PDF/Slide too. `*` is only allowed on TODO rows (no claim). A non-TODO row must
# name the concrete shim class it was verified against, or `n/a` for executeMethod/event paths that have
# no shim class (they are proven by the runtime/UNO gate, not by an Api* method).
KNOWN_CLASSES = {"ApiRange", "ApiWorksheet", "ApiParagraph", "ApiDocument", "ApiRun", "ApiTextPr", "ApiTextRange",
                 "ApiParaPr", "ApiStyle", "ApiColor", "ApiImage", "ApiSearchRange", "ApiTextForm",
                 "ApiParagraphRange", "ApiCore"}
NO_CLASS = "n/a"
# A row that claims finished behaviour must point at the gate that proves it.
NEEDS_TEST = {"DONE", "MAPPED-LIMITED"}
# Some rules prove a behaviour that only exists in ONE editor area. A row that cites such a rule is a
# claim about that area alone, so its `editors` list must not reach into the other editors: an
# MLR-24 `SetBold` proven on a Writer run does not make the row true for `cell;slide;pdf`. Kept here so a
# multi-editor overclaim fails the build instead of surviving in the table. Add an entry only when the
# ADR-003 rule text itself says the behaviour is limited to that area.
SCOPED_MLRS = {
    "MLR-24": {"word"},
    "MLR-25": {"word"},
    "MLR-26": {"word"},
    "MLR-27": {"word"},
    "MLR-28": {"word"},
    "MLR-29": {"word"},
    "MLR-30": {"word"},
    "MLR-31": {"word"},
    "MLR-32": {"cell"},
    "MLR-33": {"word"},
    "MLR-34": {"cell"},
    "MLR-38": {"cell"},
    "MLR-39": {"cell"},
    "MLR-40": {"cell"},
    "MLR-41": {"cell"},
    "MLR-37": {"word"},
    "MLR-42": {"word"},
    "MLR-43": {"cell"},
    "MLR-44": {"word"},
    "MLR-45": {"word"},
    "MLR-46": {"word"},
    "MLR-47": {"word"},
    "MLR-48": {"word"},
    "MLR-49": {"word"},
    "MLR-50": {"word"},
    "MLR-51": {"word"},
    "MLR-52": {"word"},
    "MLR-53": {"word"},
    "MLR-54": {"word"},
    "MLR-55": {"word"},
    "MLR-57": {"word"},
    "MLR-58": {"cell"},
    "MLR-59": {"cell"},
    "MLR-60": {"cell"},
    "MLR-61": {"cell"},
    "MLR-65": {"word"},
    "MLR-66": {"word"},
    "MLR-67": {"word"},
    "MLR-70": {"word"},
    "MLR-71": {"cell"},
    "MLR-72": {"word"},
    "MLR-73": {"word"},
}

# `check_dispatch_coverage()` scans every `src/*.cxx` for `name == "Member"`. Names that must NOT get a
# coverage row say why here, so the exemption is a reviewable decision and not a silent regex miss.
# A name listed here must still be dispatched; a stale entry means the code moved and this map is wrong.
DISPATCH_EXEMPT = {
    # Test-only switch, compiled out unless -DPH_TEST_HOOKS=ON. Never shipped, so it is not a plugin API.
    ("executeMethod", "LogTest"): "test hook (PH_TEST_HOOKS), not a plugin API",
    # The host accepts the attach but only ever emits `onTargetPositionChanged`; ONLYOFFICE declares no
    # `onSelectionChanged` plugin event either (sdkjs/common/base-plugin-events.js), so there is nothing to
    # track. Text Highlighter's attachEvent("onSelectionChanged") is a page-local name, not an editor event.
    ("attachEditorEvent", "onSelectionChanged"): "host emits onTargetPositionChanged instead",
}
DISPATCH_RE = re.compile(r'name\s*==\s*"([A-Za-z0-9_]+)"')
# The page runtime (`extension/content/runtime.js`) answers a few `executeMethod` names itself, without
# ever reaching the native bridge, and installs `window.Asc.PluginWindow` (a native GTK dialog, not an
# executeMethod reply) for the plugin-window surface. The `src/*.cxx` scan cannot see either: it uses
# `name === "X"` (strict) and a `window.Asc.X = …` export. Covering them here is the same fix that made
# the bridge scan necessary — a member the host really serves but no example calls had no inventory row.
RUNTIME_PATH = os.path.join(ROOT, "extension", "content", "runtime.js")
RUNTIME_NAME_RE = re.compile(r'(?<![\w.])name\s*===\s*"([A-Za-z0-9_]+)"')
RUNTIME_EXPORT_RE = re.compile(r'window\.Asc\.([A-Za-z0-9_]+)\s*=')


def _scan_native(find):
    """Add `name == "X"` dispatches from every `src/*.cxx` to `find`."""
    src_dir = os.path.join(ROOT, "src")
    if not os.path.isdir(src_dir):
        return
    for name in sorted(os.listdir(src_dir)):
        if not name.endswith(".cxx"):
            continue
        with open(os.path.join(src_dir, name), encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, start=1):
                for match in DISPATCH_RE.finditer(line):
                    member = match.group(1)
                    kind = "attachEditorEvent" if name == "selection_listener.cxx" else "executeMethod"
                    find.setdefault((kind, member), []).append(f"src/{name}:{lineno}")


def _scan_runtime(find):
    """Add `name === "X"` and `window.Asc.X = …` members from the page runtime to `find`."""
    if not os.path.isfile(RUNTIME_PATH):
        return
    with open(RUNTIME_PATH, encoding="utf-8", errors="replace") as fh:
        for lineno, line in enumerate(fh, start=1):
            for kind, pattern in (("executeMethod", RUNTIME_NAME_RE), ("method", RUNTIME_EXPORT_RE)):
                for match in pattern.finditer(line):
                    find.setdefault((kind, match.group(1)), []).append(f"extension/content/runtime.js:{lineno}")


def dispatched_names():
    """Return {(kind, member): [file:line, ...]} for each dispatch or runtime export.

    Two owners are scanned: the native bridge (`src/*.cxx`, `name == "X"`) and the page runtime
    (`extension/content/runtime.js`, `name === "X"` plus `window.Asc.X = …` exports).
    """
    found = {}
    _scan_native(found)
    _scan_runtime(found)
    return found


def check_dispatch_coverage(covered):
    """Every dispatched member must own a coverage row, or be explicitly exempted with a reason."""
    errors = []
    dispatched = dispatched_names()
    for member in sorted(dispatched):
        if member in covered or member in DISPATCH_EXEMPT:
            continue
        errors.append(f"dispatched member {member!r} ({', '.join(dispatched[member])}) has no "
                      f"docs/API_COVERAGE.csv row (add one, or exempt it in DISPATCH_EXEMPT)")
    # A stale exemption is a lie about the code, so it fails too.
    for member in sorted(DISPATCH_EXEMPT):
        if member not in dispatched:
            errors.append(f"DISPATCH_EXEMPT lists {member!r} but no src/*.cxx dispatches it any more")
    return errors


sys.path.insert(0, os.path.join(ROOT, "scripts"))
from check_card import known_mlr_rules  # noqa: E402  (single owner of the ADR-003 rule parser)


def run():
    errors = []
    if not os.path.isfile(CSV_PATH):
        return ["missing docs/API_COVERAGE.csv"], {}
    with open(CSV_PATH, newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            return ["docs/API_COVERAGE.csv is empty"], {}
        if header != HEADER:
            return ["header must be " + ",".join(HEADER) + ", got " + ",".join(header)], {}
        rows = list(reader)

    rules = known_mlr_rules()
    if not rules:
        errors.append("docs/adr/ADR-003-mapped-limited-rules.md defines no MLR rules")

    counts = {}
    seen_ids = set()
    members_seen = set()
    for lineno, row in enumerate(rows, start=2):
        if not any(cell.strip() for cell in row):
            continue  # tolerate a trailing blank line
        if len(row) != len(HEADER):
            errors.append(f"line {lineno}: {len(row)} columns, want {len(HEADER)}")
            continue
        rec = dict(zip(HEADER, row))
        rid = rec["id"].strip()
        key = (rec["kind"].strip(), rec["member"].strip())
        members_seen.add(key)
        state, mlr, test, cls = (rec["state"].strip(), rec["mlr"].strip(),
                                 rec["test"].strip(), rec["class"].strip())
        if rid in seen_ids:
            errors.append(f"line {lineno}: duplicate id {rid}")
        seen_ids.add(rid)
        counts[state] = counts.get(state, 0) + 1
        if state not in STATES:
            errors.append(f"line {lineno} ({rid}): state {state!r} not in {sorted(STATES)}")
        if mlr and mlr not in rules:
            errors.append(f"line {lineno} ({rid}): mlr {mlr!r} is not an ADR-003 rule")
        # Class honesty: TODO rows make no class claim (`*`); a finished row must name the exact shim
        # class it was verified against (or `n/a` for classless executeMethod/event paths).
        if state == "TODO":
            if cls != "*":
                errors.append(f"line {lineno} ({rid}): TODO row must have class './*' (got {cls!r})")
        elif cls == "*" or not cls:
            errors.append(f"line {lineno} ({rid}): {state} row must name a class, not {cls!r} "
                          "(a name-level claim cannot cover every editor)")
        elif cls != NO_CLASS and cls not in KNOWN_CLASSES:
            errors.append(f"line {lineno} ({rid}): class {cls!r} is not one of {sorted(KNOWN_CLASSES)} or {NO_CLASS!r}")
        elif key[0] == "method" and cls == NO_CLASS and key != ("method", "PluginWindow"):
            errors.append(f"line {lineno} ({rid}): object method {key[1]} needs a verified shim class")
        elif key[0] in {"executeMethod", "attachEditorEvent"} and cls != NO_CLASS:
            errors.append(f"line {lineno} ({rid}): {key[0]} row must have class {NO_CLASS}")
        if state in NEEDS_TEST:
            if not test:
                errors.append(f"line {lineno} ({rid}): {state} row has no test file")
            elif not os.path.isfile(os.path.join(ROOT, test)):
                errors.append(f"line {lineno} ({rid}): test file does not exist: {test}")
        # Editor honesty: a row proven only by a single-area rule may not list other editors.
        if mlr in SCOPED_MLRS and state in NEEDS_TEST:
            allowed = SCOPED_MLRS[mlr]
            claimed = {e.strip() for e in rec["editors"].split(";") if e.strip()}
            extra = claimed - allowed
            if extra:
                errors.append(f"line {lineno} ({rid}): {mlr} is {'/'.join(sorted(allowed))}-only but "
                              f"editors lists {','.join(sorted(extra))}")
    errors.extend(check_dispatch_coverage(members_seen))
    return errors, counts


def main():
    errors, counts = run()
    summary = " ".join(f"{k}={counts[k]}" for k in sorted(counts))
    if errors:
        for err in errors:
            print("FAIL  " + err)
        print(f"coverage: FAIL ({len(errors)} problem(s)); states: {summary}")
        return 1
    print(f"coverage: PASS; states: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
