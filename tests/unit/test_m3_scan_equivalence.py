"""Prove the optimized control-category search retains exact original semantics."""
import random
import unittest
from datapreserve.classify import _CONTROL_PATTERN, control_character, risk_codes

class TestControlCategoryEquivalence(unittest.TestCase):
    def test_all_unicode_code_points(self):
        for cp in range(0x110000):
            ch = chr(cp)
            if bool(_CONTROL_PATTERN.search(ch)) != control_character(ch):
                self.fail(f"Control category differed for U+{cp:04X}")

    def test_synthetic_strings(self):
        rng = random.Random(753602)
        alphabet = ["a", "ह", "界", "🧪", "é", "\t", "\r", "\n", "\u200f", "\u202e", "\x1f"]
        for _ in range(1000):
            value = "".join(rng.choice(alphabet) for _ in range(rng.randrange(0,80)))
            self.assertEqual("SCAN_CONTROL" in risk_codes(value),
                             any(control_character(ch) for ch in value))

    def test_incomplete_text_does_not_imply_a_comparison(self):
        from datapreserve import CompareOptions, compare_files
        from datapreserve.report import to_text
        result = compare_files("unused-before.csv", "unused-after.csv", CompareOptions())
        report = to_text(result)
        self.assertIn("Analysis complete: no", report)
        self.assertIn("Byte equality: not assessed", report)
        self.assertIn("Ordered decoded table equality: not assessed", report)
        self.assertIn("Contract satisfied: not assessed", report)
        self.assertIn("Matching mode: undetermined", report)
        self.assertNotIn("Key matching uses", report)
        self.assertNotIn("Positional matching pairs", report)
