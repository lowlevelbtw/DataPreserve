"""Regression tests for M1 Revision 04 self-audit hardening (P1, P2, P7, P8, P15)."""

from __future__ import annotations

import hashlib
import json
import unittest
from dataclasses import replace

from datapreserve import (
    DEFAULT_LIMITS,
    DecodedText,
    Delimiter,
    FileStatSignature,
    LimitExceededError,
    Limits,
    ParseError,
    Record,
    SourceError,
    SourceSnapshot,
    Table,
    parse_contract_bytes,
    parse_csv_snapshot,
    parse_csv_text,
)


class TestM1R04AdversarialHardening(unittest.TestCase):
    def test_parse_csv_text_rejects_impossible_byte_count_and_invalid_sha256(self) -> None:
        text = "a,b\n1,2\n"
        valid_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()

        # byte_count smaller than len(text) in UTF-8
        with self.assertRaises(LimitExceededError) as cm_u8:
            parse_csv_text(
                DecodedText(text, "utf-8", None, False),
                byte_count=len(text) - 1,
                sha256=valid_sha,
            )
        self.assertEqual(cm_u8.exception.code, "inconsistent_byte_count")

        # byte_count smaller than 2 * len(text) in UTF-16
        with self.assertRaises(LimitExceededError) as cm_u16:
            parse_csv_text(
                DecodedText(text, "utf-16-le", None, True),
                byte_count=len(text),
                sha256=valid_sha,
            )
        self.assertEqual(cm_u16.exception.code, "inconsistent_byte_count")

        # Invalid SHA-256 format rejected
        for bad_sha in ("", "not-a-sha", "A" * 64, "0" * 63, "0" * 65):
            with self.subTest(bad_sha=bad_sha):
                with self.assertRaises(SourceError) as cm_sha:
                    parse_csv_text(
                        DecodedText(text, "utf-8", None, False),
                        byte_count=len(text),
                        sha256=bad_sha,
                    )
                self.assertEqual(cm_sha.exception.code, "invalid_sha256")

    def test_parse_csv_snapshot_verifies_sha256_integrity(self) -> None:
        raw = b"id,value\n1,ok\n"
        sig = FileStatSignature(len(raw), 1, 1, 1, 1)
        forged = SourceSnapshot(
            raw_bytes=raw,
            byte_count=len(raw),
            sha256="0" * 64,
            stat_before=sig,
            stat_after=sig,
        )
        with self.assertRaises(SourceError) as cm:
            parse_csv_snapshot(forged)
        self.assertEqual(cm.exception.code, "snapshot_sha256_mismatch")

    def test_record_and_table_defensively_copy_mutable_sequences(self) -> None:
        cells = ["1", "abc"]
        rec = Record(1, 1, 1, cells)  # type: ignore[arg-type]
        cells.append("MUTATED")
        self.assertEqual(rec.cells, ("1", "abc"))

        hdrs = ["id", "val"]
        rows = [rec]
        terms = ["LF"]
        coll = [[0, 1]]
        tbl = Table(
            headers=hdrs,  # type: ignore[arg-type]
            header_record=rec,
            rows=rows,  # type: ignore[arg-type]
            delimiter=Delimiter.COMMA,
            delimiter_explicit=False,
            line_terminators=terms,  # type: ignore[arg-type]
            case_fold_header_collisions=coll,  # type: ignore[arg-type]
            byte_count=10,
            sha256="0" * 64,
            encoding="utf-8",
            bom=None,
        )
        hdrs.append("extra")
        rows.clear()
        terms.append("CRLF")
        coll[0].append(2)
        self.assertEqual(tbl.headers, ("id", "val"))
        self.assertEqual(len(tbl.rows), 1)
        self.assertEqual(tbl.line_terminators, ("LF",))
        self.assertEqual(tbl.case_fold_header_collisions, ((0, 1),))

    def test_parse_csv_text_rejects_unpaired_surrogates(self) -> None:
        bad = "a,\ud800\n1,2\n"
        with self.assertRaises(ParseError) as cm:
            parse_csv_text(
                DecodedText(bad, "utf-8", None, False),
                byte_count=len(bad) * 3,
                sha256="0" * 64,
            )
        self.assertEqual(cm.exception.code, "invalid_unicode_surrogate")

    def test_contract_enforces_max_columns_and_column_name_length(self) -> None:
        cols = {f"c{i}": {"type": "text"} for i in range(6)}
        raw = json.dumps({"version": 1, "columns": cols}).encode("utf-8")
        with self.assertRaises(LimitExceededError) as cm_cols:
            parse_contract_bytes(raw, limits=replace(DEFAULT_LIMITS, max_columns=5))
        self.assertEqual(cm_cols.exception.code, "column_limit_exceeded")

        long_name = json.dumps({"version": 1, "columns": {"x" * 11: {"type": "text"}}}).encode("utf-8")
        with self.assertRaises(LimitExceededError) as cm_len:
            parse_contract_bytes(
                long_name,
                limits=Limits(max_field_chars=10, max_record_chars=20),
            )
        self.assertEqual(cm_len.exception.code, "field_length_limit_exceeded")


if __name__ == "__main__":
    unittest.main()
