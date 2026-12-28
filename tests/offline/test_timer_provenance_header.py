import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


class TimerProvenanceHeaderTests(unittest.TestCase):
    def test_incomplete_property_section_reports_error_and_preserves_report(self):
        source = Path(__file__).resolve().parents[2] / "tools/timer-timeout-provenance-report.py"
        main = runpy.run_path(str(source))["main"]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            header = root / "src/nvidia/generated/g_gpu_nvoc.h"
            header.parent.mkdir(parents=True)
            report = root / "reports/timer-timeout-provenance.json"
            report.parent.mkdir()
            report.write_bytes(b'{"previous":true}\n')
            instructions = [value for value in main.__code__.co_consts if isinstance(value, str)]
            evidence = {"normalized_result": {"instructions": instructions}}
            with patch.dict(main.__globals__, ROOT=root, SOURCE=root, evidence=lambda _: evidence):
                for text, error in (
                    ("unrelated header", "missing PDB property section"),
                    ("// 124 PDB properties\nNvBool placeholder;", "unexpected property at 0x915"),
                ):
                    with self.subTest(text=text):
                        header.write_text(text, encoding="utf-8")
                        with self.assertRaisesRegex(SystemExit, error):
                            main()
                        self.assertEqual(report.read_bytes(), b'{"previous":true}\n')
