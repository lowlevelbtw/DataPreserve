"""Regression tests for M1 Revision 03 remediation (DP-M1-007 and DP-M1-008)."""

from __future__ import annotations

import csv
import hashlib
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path, PureWindowsPath

from datapreserve import (
    DEFAULT_LIMITS,
    FileStatSignature,
    LimitExceededError,
    SourceError,
    SourceSnapshot,
    decode_bytes,
    load_csv_file,
    parse_csv_snapshot,
    parse_csv_text,
    read_source_snapshot,
)
from datapreserve.source import _validate_local_path


class TestDPM1007ExportedApiByteBudgets(unittest.TestCase):
    def test_exact_below_above_caps_for_utf8_multibyte_and_utf16(self) -> None:
        before_limit = csv.field_size_limit()
        # Multibyte UTF-8: 16 chars ("id,v\na,हिन्दी\n"), 28 bytes (bytes > chars)
        utf8_text = "id,v\na,हिन्दी\n"
        utf8_bytes = utf8_text.encode("utf-8")
        self.assertGreater(len(utf8_bytes), len(utf8_text))

        # UTF-16 LE with BOM: 14 chars ("id,v\na,café\n"), 2 + 24 = 26 bytes
        utf16_bytes = b"\xff\xfe" + "id,v\na,café\n".encode("utf-16-le")
        self.assertEqual(len(utf16_bytes), 26)

        for label, raw in [("utf8_multibyte", utf8_bytes), ("utf16_le_bom", utf16_bytes)]:
            with self.subTest(case=label):
                n = len(raw)
                with tempfile.TemporaryDirectory() as tmp:
                    p = Path(tmp) / "sample.csv"
                    p.write_bytes(raw)

                    # Capture genuine snapshot under larger default budget
                    snap = read_source_snapshot(p)
                    self.assertEqual(snap.byte_count, n)

                    # Exact cap (== n) and above cap (n + 1) succeed across all 3 paths
                    for cap in (n, n + 1):
                        lim = replace(DEFAULT_LIMITS, max_file_bytes=cap)
                        t_load = load_csv_file(p, limits=lim)
                        t_snap = parse_csv_snapshot(snap, limits=lim)
                        t_text = parse_csv_text(
                            decode_bytes(raw),
                            byte_count=n,
                            sha256=snap.sha256,
                            limits=lim,
                        )
                        self.assertEqual(t_load.byte_count, n)
                        self.assertEqual(t_snap.byte_count, n)
                        self.assertEqual(t_text.byte_count, n)

                    # Strictly below byte cap (n - 1) fails closed even if >= char count
                    tight = replace(DEFAULT_LIMITS, max_file_bytes=n - 1)
                    with self.assertRaises(LimitExceededError) as cm_l:
                        load_csv_file(p, limits=tight)
                    self.assertEqual(cm_l.exception.code, "file_byte_limit_exceeded")

                    with self.assertRaises(LimitExceededError) as cm_s:
                        parse_csv_snapshot(snap, limits=tight)
                    self.assertEqual(cm_s.exception.code, "file_byte_limit_exceeded")

                    with self.assertRaises(LimitExceededError) as cm_t:
                        parse_csv_text(
                            decode_bytes(raw),
                            byte_count=n,
                            sha256=snap.sha256,
                            limits=tight,
                        )
                    self.assertEqual(cm_t.exception.code, "file_byte_limit_exceeded")

        self.assertEqual(csv.field_size_limit(), before_limit)

    def test_snapshot_count_mismatch_and_invalid_declared_byte_count(self) -> None:
        raw = b"id,value\n1,ok\n"
        sig = FileStatSignature(len(raw), 1, 1, 1, 1)
        tampered = SourceSnapshot(
            raw_bytes=raw,
            byte_count=len(raw) - 1,
            sha256=hashlib.sha256(raw).hexdigest(),
            stat_before=sig,
            stat_after=sig,
        )
        with self.assertRaises(SourceError) as cm_m:
            parse_csv_snapshot(tampered)
        self.assertEqual(cm_m.exception.code, "snapshot_byte_count_mismatch")

        decoded = decode_bytes(raw)
        for bad_count in (-1, True, False):
            with self.subTest(bad_count=bad_count):
                with self.assertRaises(LimitExceededError) as cm_b:
                    parse_csv_text(
                        decoded,
                        byte_count=bad_count,  # type: ignore[arg-type]
                        sha256=tampered.sha256,
                    )
                self.assertEqual(cm_b.exception.code, "invalid_byte_count")


class TestDPM1008UncLexicalPrefixClassification(unittest.TestCase):
    def test_rejects_all_four_unc_prefix_variants_without_mutating_local_paths(self) -> None:
        unc_variants = [
            r"\\server\share\data.csv",
            "//server/share/data.csv",
            r"/\server/share/data.csv",
            r"\/server/share/data.csv",
        ]
        for path in unc_variants:
            with self.subTest(path=path):
                self.assertTrue(PureWindowsPath(path).drive.startswith("\\\\"))
                with self.assertRaises(SourceError) as cm_v:
                    _validate_local_path(path)
                self.assertEqual(cm_v.exception.code, "unsupported_network_path")
                with self.assertRaises(SourceError) as cm_r:
                    read_source_snapshot(path)
                self.assertEqual(cm_r.exception.code, "unsupported_network_path")

        # Ordinary absolute and relative POSIX paths remain untouched
        p_abs = _validate_local_path("/tmp/normal_file.csv")
        self.assertEqual(p_abs, Path("/tmp/normal_file.csv"))
        p_rel = _validate_local_path("relative/path.csv")
        self.assertEqual(p_rel, Path("relative/path.csv"))


if __name__ == "__main__":
    unittest.main()
