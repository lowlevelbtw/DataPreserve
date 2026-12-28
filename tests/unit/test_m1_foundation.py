"""Independent unit and fixture-conformance tests for DataPreserve M1 foundation."""

from __future__ import annotations

import csv
import hashlib
import os
import stat
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from datapreserve import (
    DEFAULT_LIMITS,
    ContractError,
    DecodingError,
    Delimiter,
    LimitExceededError,
    Limits,
    ParseError,
    SourceError,
    decode_bytes,
    decimals_equivalent,
    is_valid_bounded_decimal,
    is_valid_bounded_integer,
    load_contract_file,
    load_csv_file,
    parse_bounded_decimal,
    parse_contract_bytes,
    parse_csv_text,
    read_source_snapshot,
    validate_contract_for_keys,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "fixtures"
PHASE0_SUMS = REPO_ROOT / "PHASE0_SHA256SUMS"


class TestPhase0ArtifactIntegrity(unittest.TestCase):
    def test_phase0_fixtures_and_docs_bytes_unchanged(self) -> None:
        self.assertTrue(PHASE0_SUMS.is_file())
        checked = 0
        for line in PHASE0_SUMS.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            expected_hex, rel_path = line.split("  ", 1)
            target = REPO_ROOT / rel_path
            self.assertTrue(target.is_file(), f"Missing preserved Phase 0 file: {rel_path}")
            actual_hex = hashlib.sha256(target.read_bytes()).hexdigest()
            self.assertEqual(actual_hex, expected_hex, f"Modified Phase 0 file: {rel_path}")
            checked += 1
        self.assertEqual(checked, 99)


class TestLimitsValidation(unittest.TestCase):
    def test_defaults_and_no_global_field_size_mutation(self) -> None:
        before = csv.field_size_limit()
        lim = Limits()
        self.assertEqual(lim, DEFAULT_LIMITS)
        self.assertEqual(csv.field_size_limit(), before)

    def test_rejects_bool_as_int_and_non_positive(self) -> None:
        with self.assertRaises(LimitExceededError):
            Limits(max_columns=True)  # type: ignore[arg-type]
        with self.assertRaises(LimitExceededError):
            Limits(max_file_bytes=0)
        with self.assertRaises(LimitExceededError):
            Limits(max_field_chars=100, max_record_chars=50)
        with self.assertRaises(LimitExceededError):
            Limits(max_field_chars=csv.field_size_limit() + 1, max_record_chars=csv.field_size_limit() + 10)


class TestSourceSnapshot(unittest.TestCase):
    def test_read_regular_file_and_hash_unchanged(self) -> None:
        sample = FIXTURES_DIR / "S01_text.csv"
        raw = sample.read_bytes()
        snap = read_source_snapshot(sample)
        self.assertEqual(snap.raw_bytes, raw)
        self.assertEqual(snap.byte_count, len(raw))
        self.assertEqual(snap.sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(sample.read_bytes(), raw)

    def test_rejects_url_directory_symlink_and_fifo(self) -> None:
        with self.assertRaises(SourceError) as cm:
            read_source_snapshot("https://example.com/data.csv")
        self.assertEqual(cm.exception.code, "unsupported_url_path")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with self.assertRaises(SourceError) as cm_dir:
                read_source_snapshot(tmp_path)
            self.assertEqual(cm_dir.exception.code, "non_regular_file")

            real_file = tmp_path / "real.csv"
            real_file.write_bytes(b"id,value\n1,a\n")
            link_file = tmp_path / "link.csv"
            try:
                os.symlink(real_file, link_file)
            except OSError as exc:
                if os.name != "nt" or getattr(exc, "winerror", None) != 1314:
                    raise
                # Windows runners without symlink privilege cannot exercise this case.
                self.skipTest("Windows symlink privilege unavailable")
            with self.assertRaises(SourceError) as cm_link:
                read_source_snapshot(link_file)
            self.assertEqual(cm_link.exception.code, "symlink_not_allowed")

            if hasattr(os, "mkfifo"):
                fifo_path = tmp_path / "pipe.csv"
                os.mkfifo(fifo_path)
                self.assertTrue(stat.S_ISFIFO(os.lstat(fifo_path).st_mode))
                with self.assertRaises(SourceError) as cm_fifo:
                    read_source_snapshot(fifo_path)
                self.assertEqual(cm_fifo.exception.code, "non_regular_file")

    def test_detects_concurrent_metadata_mutation_during_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "mutating.csv"
            p.write_bytes(b"id,value\n" + b"1,abc\n" * 10)

            def mutate() -> None:
                with open(p, "ab") as f:
                    f.write(b"2,extra\n")

            with self.assertRaises(SourceError) as cm:
                read_source_snapshot(p, _after_first_read_hook=mutate)
            self.assertEqual(cm.exception.code, "source_modified_during_read")

    def test_enforces_file_byte_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "ten.csv"
            p.write_bytes(b"0123456789")
            snap_ok = read_source_snapshot(p, max_bytes=10)
            self.assertEqual(snap_ok.byte_count, 10)
            with self.assertRaises(LimitExceededError) as cm:
                read_source_snapshot(p, max_bytes=9)
            self.assertEqual(cm.exception.code, "file_byte_limit_exceeded")


class TestStrictDecoding(unittest.TestCase):
    def test_utf8_utf8bom_utf16_cp1252_and_conflicts(self) -> None:
        # S11 UTF-8 BOM
        d_bom = decode_bytes((FIXTURES_DIR / "S11_utf8bom.csv").read_bytes())
        self.assertEqual(d_bom.encoding, "utf-8")
        self.assertEqual(d_bom.bom, "utf-8-bom")
        self.assertTrue(d_bom.text.startswith("id,value"))

        # S12 UTF-16 LE BOM
        d_u16 = decode_bytes((FIXTURES_DIR / "S12_utf16.csv").read_bytes())
        self.assertEqual(d_u16.encoding, "utf-16-le")
        self.assertEqual(d_u16.bom, "utf-16-le-bom")
        self.assertIn("café", d_u16.text)

        # UTF-16 BE BOM
        be_bytes = b"\xfe\xff" + "id,value\nabc,café\n".encode("utf-16-be")
        d_be = decode_bytes(be_bytes)
        self.assertEqual(d_be.encoding, "utf-16-be")
        self.assertEqual(d_be.bom, "utf-16-be-bom")

        # Explicit UTF-16 LE without BOM
        le_nobom = "id,value\nabc,café\n".encode("utf-16-le")
        d_le_exp = decode_bytes(le_nobom, encoding="utf-16-le")
        self.assertEqual(d_le_exp.bom, None)
        self.assertIn("café", d_le_exp.text)

        # S13 Windows-1252 explicit succeeds; default UTF-8 fails strictly
        cp_bytes = (FIXTURES_DIR / "S13_cp1252.csv").read_bytes()
        d_cp = decode_bytes(cp_bytes, encoding="windows-1252")
        self.assertIn("café", d_cp.text)
        with self.assertRaises(DecodingError) as cm_default:
            decode_bytes(cp_bytes)
        self.assertEqual(cm_default.exception.code, "strict_decode_failed")

        # S14 invalid UTF-8
        with self.assertRaises(DecodingError) as cm_bad:
            decode_bytes((FIXTURES_DIR / "S14_badutf8.csv").read_bytes())
        self.assertEqual(cm_bad.exception.code, "strict_decode_failed")

        # Conflicting explicit encoding and BOM
        with self.assertRaises(DecodingError) as cm_conf:
            decode_bytes(be_bytes, encoding="utf-16-le")
        self.assertEqual(cm_conf.exception.code, "encoding_bom_conflict")

        with self.assertRaises(DecodingError) as cm_cp_bom:
            decode_bytes((FIXTURES_DIR / "S11_utf8bom.csv").read_bytes(), encoding="windows-1252")
        self.assertEqual(cm_cp_bom.exception.code, "encoding_bom_conflict")

        # UTF-32 rejected (both BOM and explicit)
        with self.assertRaises(DecodingError) as cm_u32:
            decode_bytes(b"\xff\xfe\x00\x00a\x00\x00\x00")
        self.assertEqual(cm_u32.exception.code, "unsupported_encoding_utf32")
        with self.assertRaises(DecodingError) as cm_u32_exp:
            decode_bytes(b"id\n1\n", encoding="utf-32")
        self.assertEqual(cm_u32_exp.exception.code, "unsupported_encoding_utf32")

        # S23 NUL rejected
        with self.assertRaises(DecodingError) as cm_nul:
            decode_bytes((FIXTURES_DIR / "S23_nul.csv").read_bytes())
        self.assertEqual(cm_nul.exception.code, "nul_character")


class TestCsvReaderFixtures(unittest.TestCase):
    def test_valid_scan_fixtures_independent_expectations(self) -> None:
        t1 = load_csv_file(FIXTURES_DIR / "S01_text.csv")
        self.assertEqual(t1.headers, ("id", "value"))
        self.assertEqual(len(t1.rows), 1)
        self.assertEqual(t1.rows[0].cells, ("abc", "hello"))
        self.assertEqual((t1.rows[0].physical_start_line, t1.rows[0].physical_end_line), (2, 2))
        self.assertEqual(t1.line_terminators, ("LF",))

        # S21 header-only valid
        t21 = load_csv_file(FIXTURES_DIR / "S21_headeronly.csv")
        self.assertEqual(t21.headers, ("id", "value"))
        self.assertEqual(t21.rows, ())

        # S22 multiline CRLF and escaped quotes
        t22 = load_csv_file(FIXTURES_DIR / "S22_multiline.csv")
        self.assertEqual(t22.headers, ("id", "value"))
        self.assertEqual(len(t22.rows), 1)
        self.assertEqual(t22.rows[0].cells, ("abc", 'line1\r\nline2, "quoted"'))
        self.assertEqual(t22.header_record.physical_start_line, 1)
        self.assertEqual(t22.header_record.physical_end_line, 1)
        self.assertEqual(t22.rows[0].physical_start_line, 2)
        self.assertEqual(t22.rows[0].physical_end_line, 3)
        self.assertEqual(t22.line_terminators, ("CRLF",))

        # S24 explicit semicolon
        t24 = load_csv_file(
            FIXTURES_DIR / "S24_semicolon.csv",
            delimiter=Delimiter.SEMICOLON,
            delimiter_explicit=True,
        )
        self.assertEqual(t24.headers, ("id", "value"))
        self.assertEqual(t24.rows[0].cells, ("abc", "x"))

        # S27 all-blank cells with proper field count retained
        t27 = load_csv_file(FIXTURES_DIR / "S27_blankcells.csv")
        self.assertEqual(t27.rows[0].cells, ("", ""))

        # S28 literal NA, NULL, NaN preserved as exact strings
        t28 = load_csv_file(FIXTURES_DIR / "S28_nulltokens.csv")
        self.assertEqual([r.cells for r in t28.rows], [("abc", "NA"), ("def", "NULL"), ("ghi", "NaN")])

        # C09 NFC vs NFD remain distinct strings (zero normalization)
        t9a = load_csv_file(FIXTURES_DIR / "C09_unicode.csv")
        t9b = load_csv_file(FIXTURES_DIR / "C09_unicode.after.csv")
        self.assertNotEqual(t9a.rows[0].cells[1], t9b.rows[0].cells[1])

        # C10 empty quoted vs unquoted decode identically
        t10a = load_csv_file(FIXTURES_DIR / "C10_emptyquote.csv")
        t10b = load_csv_file(FIXTURES_DIR / "C10_emptyquote.after.csv")
        self.assertEqual(t10a.rows[0].cells, t10b.rows[0].cells)

    def test_invalid_scan_fixtures_fail_closed(self) -> None:
        expected_errors = {
            "S14_badutf8.csv": (DecodingError, "strict_decode_failed"),
            "S15_badquote.csv": (ParseError, "bare_quote_in_unquoted_field"),
            "S16_unclosed.csv": (ParseError, "unterminated_quoted_field"),
            "S17_postquote.csv": (ParseError, "trailing_chars_after_quote"),
            "S18_ragged.csv": (ParseError, "ragged_record"),
            "S19_dupeheader.csv": (ParseError, "duplicate_header"),
            "S20_empty.csv": (ParseError, "empty_input"),
            "S23_nul.csv": (DecodingError, "nul_character"),
            "S25_ambiguous.csv": (ParseError, "ambiguous_delimiter_confirmation_required"),
            "S26_blankrecord.csv": (ParseError, "blank_line"),
            "C19_badshape.after.csv": (ParseError, "ragged_record"),
        }
        for name, (exc_type, code) in expected_errors.items():
            with self.subTest(fixture=name):
                with self.assertRaises(exc_type) as cm:
                    load_csv_file(FIXTURES_DIR / name)
                self.assertEqual(cm.exception.code, code)

    def test_ambiguous_delimiter_accepted_when_explicit_comma(self) -> None:
        t = load_csv_file(
            FIXTURES_DIR / "S25_ambiguous.csv",
            delimiter=Delimiter.COMMA,
            delimiter_explicit=True,
        )
        self.assertEqual(t.headers, ("id;value",))
        self.assertEqual(t.rows[0].cells, ("abc;x",))

    def test_one_column_quoted_empty_row_valid_and_case_fold_warning(self) -> None:
        raw = b'id,ID\n1,a\n'
        d = decode_bytes(raw)
        t = parse_csv_text(d, byte_count=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        self.assertEqual(t.case_fold_header_collisions, ((0, 1),))

        raw_one_col = b'only\n""\nval\n'
        d2 = decode_bytes(raw_one_col)
        t2 = parse_csv_text(d2, byte_count=len(raw_one_col), sha256=hashlib.sha256(raw_one_col).hexdigest())
        self.assertEqual([r.cells for r in t2.rows], [("",), ("val",)])

    def test_count_and_length_limits_boundaries(self) -> None:
        before_limit = csv.field_size_limit()
        lim = Limits(
            max_columns=2,
            max_data_records=2,
            max_cells=6,
            max_field_chars=5,
            max_record_chars=11,
        )

        # Exact boundary passes (header + 2 data rows = 6 cells, field len 5, record len 11)
        ok = b"a,b\n12345,67890\nx,y\n"
        t = parse_csv_text(decode_bytes(ok), byte_count=len(ok), sha256="0" * 64, limits=lim)
        self.assertEqual(len(t.rows), 2)

        # Exceeds max_field_chars
        bad_field = b"a,b\n123456,1\n"
        with self.assertRaises(LimitExceededError) as cm1:
            parse_csv_text(decode_bytes(bad_field), byte_count=len(bad_field), sha256="0" * 64, limits=lim)
        self.assertEqual(cm1.exception.code, "field_length_limit_exceeded")

        # Exceeds max_columns
        bad_cols = b"a,b,c\n1,2,3\n"
        with self.assertRaises(LimitExceededError) as cm2:
            parse_csv_text(decode_bytes(bad_cols), byte_count=len(bad_cols), sha256="0" * 64, limits=lim)
        self.assertEqual(cm2.exception.code, "column_limit_exceeded")

        # Exceeds max_data_records
        bad_rows = b"a,b\n1,2\n3,4\n5,6\n"
        with self.assertRaises(LimitExceededError) as cm3:
            parse_csv_text(decode_bytes(bad_rows), byte_count=len(bad_rows), sha256="0" * 64, limits=lim)
        self.assertEqual(cm3.exception.code, "record_limit_exceeded")

        # Exceeds max_cells (2 cols * 3 total rows = 6, cap 5)
        lim_cells = Limits(max_columns=2, max_data_records=10, max_cells=5)
        with self.assertRaises(LimitExceededError) as cm4:
            parse_csv_text(decode_bytes(ok), byte_count=len(ok), sha256="0" * 64, limits=lim_cells)
        self.assertEqual(cm4.exception.code, "cell_limit_exceeded")

        self.assertEqual(csv.field_size_limit(), before_limit)


class TestContractValidation(unittest.TestCase):
    def test_supplied_contract_fixtures(self) -> None:
        c_dec = load_contract_file(FIXTURES_DIR / "decimal.json")
        self.assertEqual(c_dec.version, 1)
        self.assertEqual(c_dec.columns["value"].type, "decimal")
        self.assertEqual(c_dec.columns["value"].comparison, "decimal-equivalent")

        c_len = load_contract_file(FIXTURES_DIR / "length.json")
        self.assertEqual(c_len.columns["value"].length, 5)
        self.assertTrue(c_len.columns["value"].required)

        c_int = load_contract_file(FIXTURES_DIR / "integer.json")
        self.assertEqual(c_int.columns["value"].type, "integer")

        c_reord = load_contract_file(FIXTURES_DIR / "reorder.json")
        self.assertTrue(c_reord.allow_row_reorder)
        self.assertFalse(c_reord.allow_column_reorder)

        c_keydec = load_contract_file(FIXTURES_DIR / "keydecimal.json")
        with self.assertRaises(ContractError) as cm_kd:
            validate_contract_for_keys(c_keydec, ["id"])
        self.assertEqual(cm_kd.exception.code, "decimal_equivalent_not_allowed_on_key")

        # Invalid supplied contract fixtures
        with self.assertRaises(ContractError) as cm_u:
            load_contract_file(FIXTURES_DIR / "unknown.json")
        self.assertEqual(cm_u.exception.code, "unknown_contract_key")

        with self.assertRaises(ContractError) as cm_b:
            load_contract_file(FIXTURES_DIR / "boolversion.json")
        self.assertEqual(cm_b.exception.code, "unsupported_contract_version")

        with self.assertRaises(ContractError) as cm_d:
            load_contract_file(FIXTURES_DIR / "dupeconfig.json")
        self.assertEqual(cm_d.exception.code, "duplicate_contract_key")

    def test_depth_bool_length_and_numeric_grammar(self) -> None:
        deep_json = ("{" * 17 + "}" * 17).encode("utf-8")
        with self.assertRaises(LimitExceededError) as cm_depth:
            parse_contract_bytes(deep_json)
        self.assertEqual(cm_depth.exception.code, "contract_depth_limit_exceeded")

        bool_len = b'{"version": 1, "columns": {"a": {"type": "text", "length": true}}}'
        with self.assertRaises(ContractError) as cm_bl:
            parse_contract_bytes(bool_len)
        self.assertEqual(cm_bl.exception.code, "invalid_column_length")

        bad_comp = b'{"version": 1, "columns": {"a": {"type": "text", "comparison": "decimal-equivalent"}}}'
        with self.assertRaises(ContractError) as cm_bc:
            parse_contract_bytes(bad_comp)
        self.assertEqual(cm_bc.exception.code, "invalid_comparison_for_type")

        nan_json = b'{"version": NaN}'
        with self.assertRaises(ContractError) as cm_nan:
            parse_contract_bytes(nan_json)
        self.assertEqual(cm_nan.exception.code, "invalid_json_constant")

        # Bounded integer and decimal grammar
        self.assertTrue(is_valid_bounded_integer("-00123"))
        self.assertFalse(is_valid_bounded_integer("1.0"))
        self.assertFalse(is_valid_bounded_integer("1" * 129))
        self.assertTrue(is_valid_bounded_decimal("1.2300"))
        self.assertTrue(decimals_equivalent("1.2300", "1.23"))
        self.assertTrue(decimals_equivalent("-0.00", "0"))
        self.assertEqual(parse_bounded_decimal("1.2300"), Decimal("1.23"))
        self.assertFalse(is_valid_bounded_decimal("1E05"))
        self.assertFalse(is_valid_bounded_decimal(" 1.23"))
        self.assertFalse(is_valid_bounded_decimal("1,234.56"))
        self.assertFalse(is_valid_bounded_decimal("NaN"))
        self.assertFalse(is_valid_bounded_decimal("1" * 129))


if __name__ == "__main__":
    unittest.main()


class TestM1EdgeCasesAndRedaction(unittest.TestCase):
    def test_delimiter_from_name_and_errors(self) -> None:
        self.assertEqual(Delimiter.from_name("comma"), Delimiter.COMMA)
        self.assertEqual(Delimiter.from_name("SEMICOLON"), Delimiter.SEMICOLON)
        self.assertEqual(Delimiter.from_name("tab"), Delimiter.TAB)
        self.assertEqual(Delimiter.from_name("pipe"), Delimiter.PIPE)
        with self.assertRaises(ParseError) as cm:
            Delimiter.from_name("space")
        self.assertEqual(cm.exception.code, "unsupported_delimiter")

    def test_decoding_edge_cases(self) -> None:
        with self.assertRaises(DecodingError) as cm_u16:
            decode_bytes(b"id\n1\n", encoding="utf-16")
        self.assertEqual(cm_u16.exception.code, "ambiguous_utf16_encoding")

        with self.assertRaises(DecodingError) as cm_unk:
            decode_bytes(b"id\n1\n", encoding="latin-9")
        self.assertEqual(cm_unk.exception.code, "unsupported_encoding")

        with self.assertRaises(DecodingError) as cm_u32be:
            decode_bytes(b"\x00\x00\xfe\xff\x00\x00\x00a")
        self.assertEqual(cm_u32be.exception.code, "unsupported_encoding_utf32")

    def test_csv_reader_edge_cases_and_record_length_limit(self) -> None:
        # Trailing comma without trailing newline
        raw = b"a,b\n1,"
        t = parse_csv_text(decode_bytes(raw), byte_count=len(raw), sha256="0" * 64)
        self.assertEqual(t.rows[0].cells, ("1", ""))

        # BOM-only input is empty after stripping BOM -> empty_input
        bom_only = b"\xef\xbb\xbf"
        with self.assertRaises(ParseError) as cm_bom:
            parse_csv_text(decode_bytes(bom_only), byte_count=len(bom_only), sha256="0" * 64)
        self.assertEqual(cm_bom.exception.code, "empty_input")

        # Whitespace-only header rejected
        ws_hdr = b"id,   \n1,2\n"
        with self.assertRaises(ParseError) as cm_ws:
            parse_csv_text(decode_bytes(ws_hdr), byte_count=len(ws_hdr), sha256="0" * 64)
        self.assertEqual(cm_ws.exception.code, "invalid_header")

        # Record length limit exceeded while each field stays within max_field_chars
        lim = Limits(max_field_chars=5, max_record_chars=6)
        rec_long = b"a,b\n1234,5678\n"
        with self.assertRaises(LimitExceededError) as cm_rec:
            parse_csv_text(decode_bytes(rec_long), byte_count=len(rec_long), sha256="0" * 64, limits=lim)
        self.assertEqual(cm_rec.exception.code, "record_length_limit_exceeded")

    def test_contract_validation_edge_cases(self) -> None:
        cases = [
            (b"[]", "invalid_contract_root"),
            (b"{}", "missing_contract_version"),
            (b'{"version": 2}', "unsupported_contract_version"),
            (b'{"version": 1, "allow_row_reorder": "yes"}', "invalid_contract_field"),
            (b'{"version": 1, "allow_column_reorder": 1}', "invalid_contract_field"),
            (b'{"version": 1, "columns": []}', "invalid_contract_field"),
            (b'{"version": 1, "columns": {" ": {"type": "text"}}}', "invalid_column_name"),
            (b'{"version": 1, "columns": {"a": []}}', "invalid_column_spec"),
            (b'{"version": 1, "columns": {"a": {"type": "text", "extra": 1}}}', "unknown_column_key"),
            (b'{"version": 1, "columns": {"a": {"required": true}}}', "missing_column_type"),
            (b'{"version": 1, "columns": {"a": {"type": "float"}}}', "invalid_column_type"),
            (b'{"version": 1, "columns": {"a": {"type": "text", "comparison": "fuzzy"}}}', "invalid_comparison_policy"),
            (b'{"version": 1, "columns": {"a": {"type": "text", "required": "yes"}}}', "invalid_column_field"),
            (b'{"version": 1, "columns": {"a": {"type": "text", "length": -1}}}', "invalid_column_length"),
            (b'{"version": 1, "columns": {"a": {"type": "text"}}} \x00', "invalid_contract_encoding"),
            (b"\xff\xfe", "invalid_contract_encoding"),
            (b"{not json", "invalid_contract_json"),
        ]
        for payload, expected_code in cases:
            with self.subTest(expected_code=expected_code):
                with self.assertRaises(ContractError) as cm:
                    parse_contract_bytes(payload)
                self.assertEqual(cm.exception.code, expected_code)

        # Contract byte limit
        oversized = b'{"version": 1, "columns": {}}' + b" " * 70_000
        with self.assertRaises(LimitExceededError) as cm_sz:
            parse_contract_bytes(oversized)
        self.assertEqual(cm_sz.exception.code, "contract_byte_limit_exceeded")

        # parse_bounded_decimal invalid raises ContractError; decimals_equivalent returns False
        with self.assertRaises(ContractError):
            parse_bounded_decimal("1.2.3")
        self.assertFalse(decimals_equivalent("1.2.3", "1.2"))
        self.assertFalse(decimals_equivalent("1.2", "NaN"))

    def test_error_messages_do_not_leak_canaries(self) -> None:
        canary_path = "/tmp/SECRET_CANARY_PATH_9911/nonexistent.csv"
        with self.assertRaises(SourceError) as cm_src:
            read_source_snapshot(canary_path)
        self.assertNotIn("SECRET_CANARY_PATH_9911", str(cm_src.exception))

        with self.assertRaises(SourceError) as cm_empty:
            read_source_snapshot("")
        self.assertEqual(cm_empty.exception.code, "invalid_path")

        canary_cell = b'id,val\n1,SECRET_CELL_CANARY_7744"bad\n'
        with self.assertRaises(ParseError) as cm_parse:
            parse_csv_text(decode_bytes(canary_cell), byte_count=len(canary_cell), sha256="0" * 64)
        self.assertNotIn("SECRET_CELL_CANARY_7744", str(cm_parse.exception))

        canary_cfg = b'{"version": 1, "SECRET_CFG_KEY_5522": true}'
        with self.assertRaises(ContractError) as cm_cfg:
            parse_contract_bytes(canary_cfg)
        self.assertNotIn("SECRET_CFG_KEY_5522", str(cm_cfg.exception))
