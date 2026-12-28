"""Statically extract the RPC comparison without importing the generator."""

import ast
from pathlib import Path
import sys
import unittest


class RpcClassificationTests(unittest.TestCase):
    def test_handler_replacement_is_distinct_from_body_change(self):
        guarded = True

        def block_processes(event, _args):
            if guarded and (event == "subprocess.Popen" or event.startswith(
                ("os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.system", "os.startfile", "pty.spawn")
            )):
                raise AssertionError(f"unexpected process event: {event}")

        sys.addaudithook(block_processes)
        try:
            source = Path(__file__).resolve().parents[2] / "tools/driver_profile.py"
            tree = ast.parse(source.read_text())
            compare = next(node for node in tree.body
                           if isinstance(node, ast.FunctionDef) and node.name == "rpc_items")
            old = {"event": "EXISTING", "handler": "before", "structure": "payload", "body_sha256": "old"}
            current = [
                {**old, "handler": "after", "body_sha256": "replacement"},
                {"event": "ADDED", "handler": "fresh", "structure": None, "body_sha256": "fresh"},
                {**old, "event": "CHANGED", "body_sha256": "new"},
            ]
            baseline = [old, {**old, "event": "CHANGED"}]
            profiles = {"old": {"functions": {}, "events": {}, "layouts": {}, "dispatch": baseline},
                        "new": {"functions": {}, "events": {}, "layouts": {}, "dispatch": current}}
            scope = dict(load_rpc=profiles.__getitem__, gsp_event_lists=lambda: None,
                         fixed_functions=set, item=lambda _, ident, text, blocking, **kw: (ident, text))
            exec(compile(ast.Module(body=[compare], type_ignores=[]), str(source), "exec"), scope)
            items = dict(scope["rpc_items"]("new", "old"))
            self.assertIn("newly dispatched", items["rpc:dispatch:ADDED"])
            self.assertIn("before/payload -> after/payload", items["rpc:dispatch:EXISTING"])
            self.assertIn("handler `before` body changed", items["rpc:dispatch:CHANGED"])
        finally:
            guarded = False
