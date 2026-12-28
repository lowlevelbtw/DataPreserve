"""Regressions for conversion-pattern gaps observed in the synthetic Calc roundtrip."""
import hashlib
import unittest
from pathlib import Path
import tempfile

from datapreserve import CompareOptions, compare_files, scan_file
from datapreserve.classify import cause_tags, risk_codes
from datapreserve.report import to_json


class TestConversionPatterns(unittest.TestCase):
    def test_full_date_spellings_are_risks_not_calendar_validation(self):
        for value in ("03/04/2025", "12/31/25", "31-12-2025", "2025/12/31", "1-2-25", "99/99/9999"):
            with self.subTest(value=value):
                self.assertIn("SCAN_DATE_LIKE", risk_codes(value))
                self.assertIn("DATE_LIKE_CHANGE", cause_tags(value, "different"))
        for value in ("1/2", "1-2", "2025-12-31", "SEP1", "1-September"):
            self.assertIn("SCAN_DATE_LIKE", risk_codes(value))
        for value in ("03/04-2025", "03/04/202", "2025.12.31", "03/04/2025 extra", " 03/04/2025", "1/2/3/4", "१२/०३/२०२५"):
            with self.subTest(value=value):
                self.assertNotIn("SCAN_DATE_LIKE", risk_codes(value))
                self.assertNotIn("DATE_LIKE_CHANGE", cause_tags(value, "different"))

    def test_exponent_text_change_is_not_numerical_equivalence(self):
        for old, new in (("1E5", "1.00E+05"), ("2E-4", "2.00E-04"), ("1e5", "2e5")):
            with self.subTest(old=old, new=new):
                self.assertEqual(cause_tags(old, new), ("SCI_NOTATION_TEXT_CHANGED",))
        self.assertEqual(cause_tags("1E5", "100000"), ("SCI_NOTATION_SHAPE_CHANGED",))
        self.assertEqual(cause_tags("100000", "1E5"), ("SCI_NOTATION_SHAPE_CHANGED",))
        self.assertEqual(cause_tags("1E5", "1E5"), ())
        self.assertEqual(cause_tags("x1E5", "x2E5"), ("UNCLASSIFIED",))
        self.assertEqual(cause_tags("1E" + "9" * 4000, "1E" + "8" * 4000),
                         ("SCI_NOTATION_TEXT_CHANGED",))

    def test_exact_comparison_counts_and_redaction_are_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before = root / "SECRET_PATH.csv"
            after = root / "export.csv"
            before.write_bytes(b"id,date,scientific\nPRIVATE_KEY,03/04/2025,1E5\n")
            after.write_bytes(b"id,date,scientific\nPRIVATE_KEY,03/04/25,1.00E+05\n")
            hashes = [hashlib.sha256(p.read_bytes()).digest() for p in (before, after)]
            scan = scan_file(before)
            self.assertEqual(scan.finding_totals.get("SCAN_DATE_LIKE", 0), 1)
            self.assertEqual(scan.finding_totals["SCAN_SCI_NOTATION"], 1)
            result = compare_files(before, after, CompareOptions(keys=("id",)))
            self.assertEqual(result.exit_code, 1)
            self.assertEqual(result.counts["changed_cells"], 2)
            self.assertEqual(result.counts["disallowed_cell_changes"], 2)
            self.assertEqual(result.finding_totals["CELL_CHANGED"], 2)
            self.assertEqual({(f.column, f.cause_tags) for f in result.findings if f.code == "CELL_CHANGED"},
                             {(2, ("DATE_LIKE_CHANGE",)), (3, ("SCI_NOTATION_TEXT_CHANGED",))})
            report = to_json(result)
            for private in ("SECRET_PATH", "PRIVATE_KEY", "03/04/2025", "1E5"):
                self.assertNotIn(private, report)
            self.assertEqual(hashes, [hashlib.sha256(p.read_bytes()).digest() for p in (before, after)])
            self.assertTrue(compare_files(before, before, CompareOptions(keys=("id",))).contract_satisfied)
