# Expected results of the ten pilot tests

Hand-written; confirm against tests/pilot_python_uno.py output on the Linux host.

Each `<id>.json` is the whole object the test's `run` returns, `{"value": ...}`, and is compared by
`tests/run_member.py`. They were written from the ONLYOFFICE behaviour (see "Value semantics" in
`docs/UNO_MAPPING.md`), not from a run. `cell-ApiWorksheet-GetName` assumes an English UI locale ("Sheet1").
The tests are in `tests/members/<area>/<class>/`; an optional `<Name>.seed.json` next to a test fills the blank
fixture document with plain UNO before the test runs.
