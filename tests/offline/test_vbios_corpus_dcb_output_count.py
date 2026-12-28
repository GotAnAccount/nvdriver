"""Synthetic DCB comparison rows; no parser or firmware inputs."""

import unittest

from tools.vbios_corpus_check import cmp_dcb


class DcbOutputCountTests(unittest.TestCase):
    def test_missing_output_cannot_agree_with_matching_declared_count(self):
        output = {"type": 0, "i2c": 0, "heads": 1, "conn": 0, "ctype": 0,
                  "bus": 0, "loc": 0, "links": 0, "or": 0}
        reference = {"version": "4.0", "entries": [output], "hpd": {}}
        parsed = {"dcb": {"ok": True, "count": 1, "outputs": []}, "enum": {"same": True}}
        self.assertEqual(cmp_dcb(parsed, reference),
                         ("semantic-discrepancy", ["entry count parser declared 1, reported 0"]))
        parsed["dcb"]["outputs"] = [output.copy()]
        self.assertEqual(cmp_dcb(parsed, reference), ("agree", []))
