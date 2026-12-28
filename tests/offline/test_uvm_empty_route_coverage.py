"""Synthetic Rust tables and release inventories; no probe processes."""

import contextlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import diff_uvm_ioctls as diff


class EmptyRouteCoverageTests(unittest.TestCase):
    def test_check_rust_requires_at_least_one_compared_route(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "src/nvidia/src"
            routes = source / "uvm/ioctl.rs"
            profile = source / "profile/v615_71_09.rs"
            routes.parent.mkdir(parents=True)
            profile.parent.mkdir()
            profile.write_text("pub const UVM_ROUTES: Routes = [];\nremoved: &[]")
            routes.write_text("pub const ROUTES: Routes = [];\npub const EXT_ROUTES: Routes = [];")
            no_params = {"UVM_DEINITIALIZE": "7"}
            with patch.object(diff, "__file__", str(root / "tools/diff_uvm_ioctls.py")), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                status = diff.check_rust(no_params, no_params, {}, "615.71.09")
            self.assertEqual(status, 1)
            self.assertIn("no UVM route layouts checked", output.getvalue())
            self.assertIn("0 routes checked against 615, 0 removed; FAILED", output.getvalue())
