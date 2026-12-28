"""Synthetic probe and debugger output; no compiler or debugger process."""

from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import diff_uvm_ioctls as diff


class DuplicateLayoutTests(unittest.TestCase):
    def test_conflicting_layouts_for_one_type_are_rejected(self):
        layout = "@@UVM_SYNTHETIC_PARAMS\n/* total size (bytes): 8 */\n"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            uvm = root / "kernel-open/nvidia-uvm"
            uvm.mkdir(parents=True)
            for name in (*diff.HEADERS, "uvm.c"):
                (uvm / name).write_text("")
            for debugger_output, duplicate in ((layout, False), (layout + layout.replace("8", "16"), True)):
                replies = ["", "} UVM_SYNTHETIC_PARAMS;", "", "", debugger_output]
                with patch.object(diff, "_run_bounded", side_effect=[
                    CompletedProcess([], 0, stdout=text, stderr="") for text in replies
                ]):
                    if duplicate:
                        with self.assertRaisesRegex(SystemExit, "duplicate layout for UVM_SYNTHETIC_PARAMS"):
                            diff.collect(root, root, "fixture")
                    else:
                        self.assertEqual(diff.collect(root, root, "fixture"),
                                         ({}, {"UVM_SYNTHETIC_PARAMS": "/* total size (bytes): 8 */"}))
