"""Exercise the generated-file publication block with a synthetic write failure."""

import ast
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import driver_profile as profile


class GeneratedWriteTests(unittest.TestCase):
    def test_failed_publication_preserves_previous_generated_file(self):
        source = Path(profile.__file__)
        tree = ast.parse(source.read_text())
        generate = next(node for node in tree.body
                        if isinstance(node, ast.FunctionDef) and node.name == "generate_locked")
        publication = next(node for node in generate.body
                           if isinstance(node, ast.For) and ast.unparse(node.iter) == "stale")
        code = compile(ast.Module(body=[publication], type_ignores=[]), str(source), "exec")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "profile.rs"
            previous = b"previous profile\n"
            destination.write_bytes(previous)
            destination.chmod(0o644)

            def partial_write(path, text):
                path.write_bytes(text[:4].encode())
                raise OSError("synthetic write failure")

            scope = dict(ROOT=root, stale=[destination], rendered={destination: "replacement"},
                         write_whole=profile.write_whole)
            with patch.object(Path, "write_text", partial_write), \
                    patch.object(profile.os, "replace", side_effect=OSError("synthetic rename failure")), \
                    self.assertRaises(OSError):
                exec(code, scope)
            self.assertEqual(destination.read_bytes(), previous)
            self.assertEqual(list(root.iterdir()), [destination])
            exec(code, scope)
            self.assertEqual(destination.read_text(), "replacement")
            self.assertEqual(destination.stat().st_mode & 0o777, 0o644)
