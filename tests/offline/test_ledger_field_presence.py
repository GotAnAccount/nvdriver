from pathlib import Path
import runpy
import unittest


class LedgerFieldPresenceTests(unittest.TestCase):
    def test_explicit_null_verification_is_distinct_from_absent_field(self):
        source = Path(__file__).resolve().parents[2] / "tools/build_parity_ledger.py"
        compare = runpy.run_path(str(source))["semantic_diff"]
        row = {"domain": "fixture", "id": "sample"}
        absent = {"summary": {}, "totals": {}, "entries": [row]}
        present = {**absent, "entries": [{**row, "verification": None}]}
        for before, after in ((absent, present), (present, absent)):
            result = compare(before, after)
            self.assertEqual(result["verdict"], "semantic")
            self.assertEqual(result["verification_changed"][0]["fields"], ["verification"])
