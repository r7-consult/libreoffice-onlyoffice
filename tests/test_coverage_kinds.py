"""Regression for object and executeMethod calls that share a spelling."""
import csv
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import check_coverage

sys.path.insert(0, os.path.join(check_coverage.ROOT, "scripts"))
import init_coverage
import inventory


class CoverageKindsTest(unittest.TestCase):
    def test_inventory_and_seed_keep_both_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "calls.js")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write('doc.GetSelectedText(); plugin.executeMethod ("GetSelectedText", []);')
            methods, execs, _ = inventory.build_inventory(tmp)
            inv = os.path.join(tmp, "inventory.csv")
            coverage = os.path.join(tmp, "coverage.csv")
            inventory.write_inventory(inv, methods, execs)
            with patch.object(init_coverage, "INVENTORY", inv), patch.object(init_coverage, "COVERAGE", coverage):
                self.assertEqual(init_coverage.main(), 0)
            with open(coverage, newline="", encoding="utf-8") as fh:
                self.assertEqual([(r["kind"], r["member"], r["state"]) for r in csv.DictReader(fh)], [
                    ("method", "GetSelectedText", "TODO"), ("executeMethod", "GetSelectedText", "TODO"),
                ])

    def test_object_method_cannot_satisfy_dispatch(self):
        with open(check_coverage.CSV_PATH, newline="", encoding="utf-8") as fh:
            covered = {(r["kind"], r["member"]) for r in csv.DictReader(fh)}
        for name in ("GetVersion", "GetCurrentWord", "GetSelectedText", "ReplaceCurrentWord"):
            with self.subTest(name=name):
                self.assertIn(("method", name), covered)
                missing = ("executeMethod", name)
                errors = check_coverage.check_dispatch_coverage(covered - {missing})
                self.assertTrue(any(repr(missing) in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
