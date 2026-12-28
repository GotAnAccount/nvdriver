from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest


class LedgerReadDiagnosticTests(unittest.TestCase):
    def test_invalid_json_identifies_which_input_failed(self):
        source = Path(__file__).resolve().parents[2] / "tools/build_parity_ledger.py"
        compare = runpy.run_path(str(source))["run_semantic_diff"]
        with TemporaryDirectory() as tmp:
            valid = Path(tmp) / "valid.json"
            invalid = Path(tmp) / "invalid.json"
            valid.write_text('{"summary":{},"totals":{},"entries":[]}', encoding="utf-8")
            invalid.write_text("{", encoding="utf-8")
            for paths in ((valid, invalid), (invalid, valid)):
                with self.subTest(paths=paths):
                    stdout, stderr = StringIO(), StringIO()
                    with redirect_stdout(stdout), redirect_stderr(stderr):
                        self.assertEqual(compare(*paths), 2)
                    self.assertEqual(stdout.getvalue(), "")
                    self.assertIn(f"cannot read ledger {invalid}:", stderr.getvalue())
