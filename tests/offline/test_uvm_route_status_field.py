"""Synthetic route and layout text; no probe processes."""

import contextlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import diff_uvm_ioctls as diff


class RouteStatusFieldTests(unittest.TestCase):
    def test_similarly_named_field_cannot_stand_in_for_rm_status(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "src/nvidia/src"
            routes = source / "uvm/ioctl.rs"
            profile = source / "profile/v615_71_09.rs"
            routes.parent.mkdir(parents=True)
            profile.parent.mkdir()
            routes.write_text('pub const ROUTES: Routes = [route(0x7, "UVM_FIXTURE", 8, 4, false, false)];\n'
                              "pub const EXT_ROUTES: Routes = [];")
            profile.write_text("pub const UVM_ROUTES: Routes = [];\nremoved: &[]")
            commands = {"UVM_FIXTURE": "7"}
            for field, expected in (("rmStatus", 0), ("rmStatusShadow", 1)):
                layouts = {"UVM_FIXTURE_PARAMS": f"/* 4 | 4 */ NV_STATUS {field};\n/* total size (bytes): 8 */"}
                with self.subTest(field=field), \
                        patch.object(diff, "__file__", str(root / "tools/diff_uvm_ioctls.py")), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(diff.check_rust(commands, commands, layouts, "615.71.09"), expected)
                    if expected:
                        self.assertIn("UVM_FIXTURE_PARAMS has no size or rmStatus", output.getvalue())
