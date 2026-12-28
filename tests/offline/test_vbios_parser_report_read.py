"""Synthetic replay inputs only; no VBIOS parser process."""

import contextlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import vbios_corpus_check as corpus


class ParserReportReadTests(unittest.TestCase):
    def test_unreadable_replay_is_a_cli_error_without_a_report(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source, replay, report = (root / name for name in ("source.bin", "replay.jsonl", "report.json"))
            source.write_bytes(b"synthetic")
            args = [str(source), "--checks", "ccb", "--parser-jsonl", str(replay), "--json", str(report)]
            for case in ("missing", "invalid encoding"):
                with self.subTest(case=case):
                    if case == "invalid encoding":
                        replay.write_bytes(b"\xff")
                    stderr = io.StringIO()
                    with patch.object(corpus, "nvidia_image", return_value=(0, 0x174d)), \
                            contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as exit_status:
                        corpus.main(args)
                    self.assertEqual(exit_status.exception.code, 2)
                    self.assertIn(f"cannot read parser output {replay}", stderr.getvalue())
                    self.assertFalse(report.exists())
