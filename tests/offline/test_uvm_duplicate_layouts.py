"""Synthetic probe and debugger output; no compiler or debugger process."""

from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import diff_uvm_ioctls as diff


class DuplicateLayoutTests(unittest.TestCase):
    def test_truncated_first_layout_is_not_completed_by_the_second(self):
        body = "type = struct {\n/* 0 | 8 */ unsigned long value;\n/* total size (bytes): 8 */\n"
        first = "@@UVM_FIRST_PARAMS\n" + body
        second = "@@UVM_SECOND_PARAMS\n" + body + "}\n"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            uvm = root / "kernel-open/nvidia-uvm"
            uvm.mkdir(parents=True)
            for name in (*diff.HEADERS, "uvm.c"):
                (uvm / name).write_text("")
            replies = ["", "} UVM_FIRST_PARAMS;\n} UVM_SECOND_PARAMS;", "", "", first + second]
            with patch.object(diff, "_run_bounded", side_effect=[
                CompletedProcess([], 0, stdout=text, stderr="") for text in replies
            ]), self.assertRaisesRegex(SystemExit, r"gdb layouts incomplete for fixture.*\['UVM_FIRST_PARAMS'\]"):
                diff.collect(root, root, "fixture")

    def test_conflicting_layouts_for_one_type_are_rejected(self):
        layout = "@@UVM_SYNTHETIC_PARAMS\ntype = struct {\n/* total size (bytes): 8 */\n}\n"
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
                                         ({}, {"UVM_SYNTHETIC_PARAMS": layout.split("\n", 1)[1].strip()}))
