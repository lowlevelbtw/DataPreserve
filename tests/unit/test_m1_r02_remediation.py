"""Regression tests for M1 Revision 02 remediation (DP-M1-001 through DP-M1-006, A-07, A-08)."""

from __future__ import annotations

import csv
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import MappingProxyType

from datapreserve import (
    ColumnSpec,
    Contract,
    ContractError,
    LimitExceededError,
    Limits,
    SourceError,
    decode_bytes,
    decimals_equivalent,
    is_valid_bounded_decimal,
    is_valid_bounded_integer,
    parse_bounded_decimal,
    parse_contract_bytes,
    parse_csv_text,
    read_source_snapshot,
)


class TestDPM1001NumericGrammar(unittest.TestCase):
    def test_rejects_trailing_leading_embedded_whitespace_and_non_ascii_digits(self) -> None:
        invalid_ints = [
            "1\n",
            "1\r",
            "1\r\n",
            "\n1",
            " 1",
            "1 ",
            "1\t",
            "\t1",
            "1\v",
            "1\f",
            "1\u00a0",
            "1\u2028",
            "1\u2029",
            "1\x00",
            "1 2",
            "1\n2",
            "١٢٣",  # Arabic-Indic digits
            "१२३",  # Devanagari digits
            "１２３",  # Fullwidth digits
            "",
            "+",
            "-",
        ]
        for s in invalid_ints:
            with self.subTest(value=repr(s)):
                self.assertFalse(is_valid_bounded_integer(s))

        invalid_decimals = invalid_ints + [
            "1.5\n",
            "1.5\r",
            "1.5\r\n",
            " 1.5",
            "1.5 ",
            "1.5\t",
            "1.5\v",
            "1.5\f",
            "1.5\u00a0",
            "1.5\u2028",
            "1.5\u2029",
            "1.5\x00",
            "1.\n5",
            ".5",
            "1.",
            "-.5",
            "+1.",
            "١.٥",
            "१.५",
            "1e5",
            "1E5",
        ]
        for s in invalid_decimals:
            with self.subTest(value=repr(s)):
                self.assertFalse(is_valid_bounded_decimal(s))
                with self.assertRaises(ContractError):
                    parse_bounded_decimal(s)
                self.assertFalse(decimals_equivalent(s, "1"))
                self.assertFalse(decimals_equivalent("1", s))
                self.assertFalse(decimals_equivalent(s, "1.5"))

        # Valid boundary cases remain accepted
        self.assertTrue(is_valid_bounded_integer("0"))
        self.assertTrue(is_valid_bounded_integer("-00123"))
        self.assertTrue(is_valid_bounded_decimal("1.50"))
        self.assertTrue(decimals_equivalent("1.50", "1.5"))
        self.assertTrue(decimals_equivalent("-0.0", "0"))
        self.assertFalse(decimals_equivalent("1\n", "1"))
        self.assertFalse(decimals_equivalent("1.5\n", "1.5"))


class TestDPM1002ExplicitNullFields(unittest.TestCase):
    def test_explicit_null_rejected_for_every_optional_contract_field(self) -> None:
        null_cases = [
            (b'{"version": 1, "columns": {"a": {"type": "text", "length": null}}}', "invalid_column_length"),
            (b'{"version": 1, "columns": {"a": {"type": "text", "required": null}}}', "invalid_column_field"),
            (b'{"version": 1, "columns": {"a": {"type": "text", "comparison": null}}}', "invalid_comparison_policy"),
            (b'{"version": 1, "columns": {"a": {"type": null}}}', "invalid_column_type"),
            (b'{"version": 1, "columns": null}', "invalid_contract_field"),
            (b'{"version": 1, "allow_row_reorder": null}', "invalid_contract_field"),
            (b'{"version": 1, "allow_column_reorder": null}', "invalid_contract_field"),
            (b'{"version": null}', "unsupported_contract_version"),
        ]
        for payload, code in null_cases:
            with self.subTest(code=code, payload=payload):
                with self.assertRaises(ContractError) as cm:
                    parse_contract_bytes(payload)
                self.assertEqual(cm.exception.code, code)

        # Omitted length remains valid and defaults to None
        c = parse_contract_bytes(b'{"version": 1, "columns": {"a": {"type": "text"}}}')
        self.assertIsNone(c.columns["a"].length)


class TestDPM1003UnicodeColumnNames(unittest.TestCase):
    def test_rejects_unpaired_surrogates_and_escaped_nul_preserves_valid_unicode(self) -> None:
        bad_names = [
            b'{"version": 1, "columns": {"\\ud800": {"type": "text"}}}',  # high surrogate
            b'{"version": 1, "columns": {"\\udfff": {"type": "text"}}}',  # low surrogate
            b'{"version": 1, "columns": {"col\\ud83dname": {"type": "text"}}}',  # embedded unpaired high
            b'{"version": 1, "columns": {"a\\u0000b": {"type": "text"}}}',  # escaped NUL
        ]
        for payload in bad_names:
            with self.subTest(payload=payload):
                with self.assertRaises(ContractError) as cm:
                    parse_contract_bytes(payload)
                self.assertEqual(cm.exception.code, "invalid_column_name")

        # Valid supplementary Unicode (surrogate pair -> single scalar U+1F600) and multilingual names
        valid_payload = (
            '{"version": 1, "columns": {'
            '"\\ud83d\\ude00": {"type": "text"}, '
            '"café": {"type": "text"}, '
            '"cafe\\u0301": {"type": "text"}, '
            '"हिन्दी": {"type": "text"}, '
            '"中文": {"type": "text"}'
            "}}"
        ).encode("utf-8")
        c = parse_contract_bytes(valid_payload)
        self.assertIn("\U0001f600", c.columns)
        # NFC and NFD remain distinct without normalization
        self.assertIn("caf\u00e9", c.columns)
        self.assertIn("cafe\u0301", c.columns)
        self.assertIn("हिन्दी", c.columns)
        self.assertIn("中文", c.columns)


class TestDPM1004ContractImmutability(unittest.TestCase):
    def test_defensive_copy_blocks_dict_and_mapping_proxy_aliasing(self) -> None:
        raw_dict = {"x": ColumnSpec("text")}
        c_dict = Contract(1, raw_dict, False, False, "0" * 64)
        raw_dict["y"] = ColumnSpec("integer")
        self.assertNotIn("y", c_dict.columns)

        backing: dict[str, ColumnSpec] = {}
        proxy = MappingProxyType(backing)
        c_proxy = Contract(1, proxy, False, False, "0" * 64)
        backing["a"] = ColumnSpec("text")
        self.assertNotIn("a", c_proxy.columns)

        with self.assertRaises(TypeError):
            c_proxy.columns["z"] = ColumnSpec("text")  # type: ignore[index]


class TestDPM1005And006SourceMutationsAndPaths(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "Windows ctime is creation time, not POSIX metadata-change time")
    def test_detects_same_size_overwrite_and_restored_mtime_via_ctime(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "same_size.csv"
            original_bytes = b"id,val\n1,aaaa\n"
            p.write_bytes(original_bytes)
            orig_st = os.lstat(p)
            # Advance past coarse kernel filesystem timer tick (~4ms on Linux)
            time.sleep(0.02)

            def overwrite_same_size_and_restore_mtime() -> None:
                # Overwrite with identical byte length, then restore original atime/mtime.
                with open(p, "r+b") as f:
                    f.write(b"id,val\n1,bbbb\n")
                os.utime(p, ns=(orig_st.st_atime_ns, orig_st.st_mtime_ns))

            with self.assertRaises(SourceError) as cm:
                read_source_snapshot(p, _after_first_read_hook=overwrite_same_size_and_restore_mtime)
            self.assertEqual(cm.exception.code, "source_modified_during_read")

    def test_rejects_unc_and_network_paths(self) -> None:
        for bad in (r"\\server\share\data.csv", "//server/share/data.csv"):
            with self.subTest(path=bad):
                with self.assertRaises(SourceError) as cm:
                    read_source_snapshot(bad)
                self.assertEqual(cm.exception.code, "unsupported_network_path")


class TestA07AndA08Clarifications(unittest.TestCase):
    def test_a07_length_zero_and_contradictory_required_zero_length(self) -> None:
        # length: 0 with required=false is permitted on all types
        ok = parse_contract_bytes(b'{"version": 1, "columns": {"a": {"type": "text", "length": 0}}}')
        self.assertEqual(ok.columns["a"].length, 0)
        self.assertFalse(ok.columns["a"].required)

        # required: true + length: 0 is contradictory -> rejected
        with self.assertRaises(ContractError) as cm:
            parse_contract_bytes(
                b'{"version": 1, "columns": {"a": {"type": "text", "required": true, "length": 0}}}'
            )
        self.assertEqual(cm.exception.code, "contradictory_required_zero_length")

    def test_a08_external_lowering_of_csv_field_size_limit_fails_closed_without_mutation(self) -> None:
        lim = Limits(max_field_chars=1_000, max_record_chars=2_000)
        original_global = csv.field_size_limit()
        try:
            csv.field_size_limit(500)
            raw = b"id,value\n1,hello\n"
            with self.assertRaises(LimitExceededError) as cm:
                parse_csv_text(decode_bytes(raw), byte_count=len(raw), sha256="0" * 64, limits=lim)
            self.assertEqual(cm.exception.code, "process_field_size_limit_exceeded")
            # Confirm DataPreserve did NOT mutate csv.field_size_limit() back.
            self.assertEqual(csv.field_size_limit(), 500)
        finally:
            csv.field_size_limit(original_global)


if __name__ == "__main__":
    unittest.main()
