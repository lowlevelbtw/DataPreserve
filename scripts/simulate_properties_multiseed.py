"""Deterministic synthetic property simulation; no production data or network."""
from __future__ import annotations

import argparse
import codecs
import hashlib
import json
import random
import time
from collections import Counter

from datapreserve.classify import risk_codes
from datapreserve.compare import compare_tables
from datapreserve.contract import decimals_equivalent, is_valid_bounded_decimal, is_valid_bounded_integer, parse_contract_bytes
from datapreserve.csv_reader import parse_csv_snapshot
from datapreserve.limits import Limits
from datapreserve.model import Delimiter, FileStatSignature, IncompleteError, SourceSnapshot
from datapreserve.report import to_dict
from datapreserve.results import CompareOptions, ScanOptions
from datapreserve.scan import scan_table

RNG = random.Random(20261229)
DIGEST = hashlib.sha256()
COUNTS: Counter[str] = Counter()
SIG = FileStatSignature(0, 0, 0, 0, 0)
ASCII = "0123456789"
TERMS = ("\r", "\n", "\r\n")
ENCODINGS = (
    ("utf-8", b"", None),
    ("utf-8", codecs.BOM_UTF8, None),
    ("utf-16-le", codecs.BOM_UTF16_LE, None),
    ("utf-16-be", codecs.BOM_UTF16_BE, None),
    ("cp1252", b"", "windows-1252"),
)


def check(group, value, actual, expected):
    if actual != expected:
        raise AssertionError((group, COUNTS[group], value, actual, expected))
    DIGEST.update(json.dumps((group, value), ensure_ascii=True, sort_keys=True).encode() + b"\n")
    COUNTS[group] += 1


def digits(n):
    return "".join(RNG.choices(ASCII, k=n))


def number():
    return RNG.choice(("", "+", "-")) + digits(RNG.randrange(1, 35)) + RNG.choice(("", "." + digits(RNG.randrange(1, 25))))


def numeric_oracle(text, limit, *, integer=False):
    if len(text) > limit:
        return None
    sign = -1 if text.startswith("-") else 1
    parts = text.removeprefix("+").removeprefix("-").split(".")
    if text.startswith("+-") or (integer and len(parts) != 1):
        return None
    if len(parts) > 2 or any(not part or any(c not in ASCII for c in part) for part in parts):
        return None
    return sign * int("".join(parts)), 10 ** (len(parts[1]) if len(parts) == 2 else 0)


def numeric_cases(n):
    for i in range(n):
        a = number()
        mode = RNG.randrange(6)
        if mode == 0:
            b = a + ("0" * RNG.randrange(1, 8) if "." in a else ".000")
        elif mode == 1:
            sign = a[0] if a[0] in "+-" else ""
            b = sign + "0" * RNG.randrange(1, 10) + a[len(sign):]
        elif mode == 2:
            b = number()
        elif mode == 3:
            b = a + RNG.choice(("e0", "\n", ",0", " ", "١", ".", "x"))
        elif mode == 4:
            a, b = "-" + "0" * RNG.randrange(1, 135), "+" + "0" * RNG.randrange(1, 135) + ".0"
        else:
            a, b = RNG.choice(("+-1", "--1", ".1", "1.", "", "１２", "NaN", "Infinity", "1_0", "1\t")), number()
        limit = RNG.choice((1, 2, 15, 16, 31, 64, 127, 128, 129))
        left = numeric_oracle(a, limit)
        right = numeric_oracle(b, limit)
        eq = left is not None and right is not None and left[0] * right[1] == right[0] * left[1]
        actual = (
            is_valid_bounded_decimal(a, max_chars=limit),
            is_valid_bounded_decimal(b, max_chars=limit),
            is_valid_bounded_integer(a, max_chars=limit),
            is_valid_bounded_integer(b, max_chars=limit),
            decimals_equivalent(a, b, max_chars=limit),
            decimals_equivalent(b, a, max_chars=limit),
        )
        expected = (left is not None, right is not None, numeric_oracle(a, limit, integer=True) is not None,
                    numeric_oracle(b, limit, integer=True) is not None, eq, eq)
        check("numeric_pairs", (i, a, b, limit), actual, expected)


def risk_cases(n):
    for i in range(n):
        mode = RNG.randrange(8)
        if mode == 0:
            v = "0" + digits(RNG.randrange(1, 26))
            expected = {"SCAN_LEADING_ZERO"}
            if len(v.lstrip("0")) >= 16:
                expected.add("SCAN_LONG_NUMBER")
        elif mode == 1:
            v = RNG.choice("123456789") + digits(RNG.randrange(0, 32))
            expected = {"SCAN_LONG_NUMBER"} if len(v) >= 16 else set()
        elif mode == 2:
            v = digits(RNG.randrange(1, 7)) + "E+" + digits(RNG.randrange(1, 4))
            expected = {"SCAN_SCI_NOTATION"}
        elif mode == 3:
            v = f"{RNG.randrange(1, 13):02d}/{RNG.randrange(1, 32):02d}/{RNG.randrange(1900, 2200)}"
            expected = {"SCAN_DATE_LIKE"}
        elif mode == 4:
            v = " " * RNG.randrange(8) + RNG.choice(("=", "+", "-", "@", "\t", "＝", "＠")) + "x" + digits(8)
            expected = {"SCAN_FORMULA"}
        elif mode == 5:
            v = "text" + digits(8) + "\ufffd" + RNG.choice(("", "\u200e", "\x7f"))
            expected = {"SCAN_REPLACEMENT"}
            if v[-1] != "\ufffd":
                expected.add("SCAN_CONTROL")
        elif mode == 6:
            v = "text" + digits(8) + RNG.choice(("\x01", "\x7f", "\u061c", "\u202e", "\u2067"))
            expected = {"SCAN_CONTROL"}
        else:
            v = RNG.choice(("hello", "café", "हिन्दी", "東京", "🧪", "123A")) + digits(11)
            expected = set()
        check("risk_cells", (i, v), set(risk_codes(v)), expected)


def serialise(rows, delimiter, terminator, *, trailing=True, quote=True):
    def field(v):
        if quote or any(ch in v for ch in (delimiter, "\r", "\n", '"')):
            return '"' + v.replace('"', '""') + '"'
        return v
    return terminator.join(delimiter.join(field(v) for v in row) for row in rows) + (terminator if trailing else "")


def parse(raw, encoding, delimiter, *, limits=Limits()):
    snap = SourceSnapshot(raw, len(raw), hashlib.sha256(raw).hexdigest(), SIG, SIG)
    return parse_csv_snapshot(snap, encoding=encoding, delimiter=delimiter, delimiter_explicit=True, limits=limits)


def physical_breaks(value):
    return value.count("\r") + value.count("\n") - value.count("\r\n")


def encode_csv(rows, delimiter, term, encoding, bom, explicit, *, trailing=True, quote=True):
    text = serialise(rows, delimiter.value, term, trailing=trailing, quote=quote)
    raw = bom + text.encode(encoding)
    return parse(raw, explicit, delimiter), raw


def valid_cases(n):
    for i in range(n):
        encoding, bom, explicit = RNG.choice(ENCODINGS)
        delim, term = RNG.choice(tuple(Delimiter)), RNG.choice(TERMS)
        alphabet = 'abc 0123,;"|\t\r\né€' if encoding == "cp1252" else 'abc 0123,;"|\t\r\né€क🧪'
        cols, rows = RNG.randrange(2, 6), RNG.randrange(1, 5)
        headers = tuple(f"col{j}" for j in range(cols))
        matrix = (headers,) + tuple(tuple("".join(RNG.choices(alphabet, k=RNG.randrange(0, 12))) for _ in headers) for _ in range(rows))
        table, raw = encode_csv(matrix, delim, term, encoding, bom, explicit, trailing=bool(RNG.randrange(2)), quote=bool(RNG.randrange(2)))
        spans = []
        start = 1
        for row in matrix:
            end = start + sum(physical_breaks(v) for v in row)
            spans.append((start, end))
            start = end + 1
        records = (table.header_record,) + table.rows
        actual = (tuple(r.cells for r in records), [(r.physical_start_line, r.physical_end_line) for r in records],
                  table.byte_count, table.sha256)
        expected = (matrix, spans, len(raw), hashlib.sha256(raw).hexdigest())
        check("valid_csv_tables", (i, raw.hex(), delim.name, explicit), actual, expected)


def malformed_cases(n):
    kinds = (
        ("bare_quote_in_unquoted_field", lambda d, t, v: f"key{d}value{t}id{d}{v}\"x{t}"),
        ("trailing_chars_after_quote", lambda d, t, v: f'key{d}value{t}id{d}"{v}"x{t}'),
        ("unterminated_quoted_field", lambda d, t, v: f'key{d}value{t}id{d}"{v}'),
        ("ragged_record", lambda d, t, v: f"key{d}value{t}{v}{t}"),
        ("duplicate_header", lambda d, t, v: f"{v}{d}{v}{t}a{d}b{t}"),
        ("invalid_header", lambda d, t, v: f"{v}{d} {t}a{d}b{t}"),
        ("blank_line", lambda d, t, v: f"key{d}value{t}{t}{v}{d}x{t}"),
    )
    for i in range(n):
        encoding, bom, explicit = RNG.choice(ENCODINGS)
        delim, term = RNG.choice(tuple(Delimiter)), RNG.choice(TERMS)
        expected, generate = RNG.choice(kinds)
        raw = bom + generate(delim.value, term, "item" + digits(14)).encode(encoding)
        try:
            parse(raw, explicit, delim)
        except IncompleteError as exc:
            actual = exc.code
        else:
            actual = "accepted-malformed"
        check("malformed_csv_tables", (i, raw.hex(), delim.name, explicit), actual, expected)


def compare_cases(n):
    for i in range(n):
        base = [("k" + str(k), "synthetic_" + digits(14), str(RNG.randrange(1000)) + ".0") for k in range(4)]
        headers = ("id", "text", "amt")
        after = [list(row) for row in base]
        mode = RNG.randrange(8)
        target = RNG.randrange(4)
        key = after[target][0]
        allowed = bool(RNG.randrange(2))
        max_details = RNG.randrange(1, 5)
        if mode == 1:
            after[target][1] += "x"
        elif mode == 2:
            after[target][2] += "0"
        elif mode == 3:
            after.pop(target)
        elif mode == 4:
            after.append(["k4", "synthetic_" + digits(14), "1.0"])
        elif mode == 5:
            after[target][0] = after[(target + 1) % 4][0]
        elif mode == 6:
            after[target][0] = ""
        elif mode == 7:
            after.reverse()
        before_table, before_bytes = encode_csv((headers, *base), Delimiter.COMMA, "\r\n", "utf-8", b"", None)
        after_table, after_bytes = encode_csv((headers, *after), Delimiter.PIPE, "\n", "utf-16-le", codecs.BOM_UTF16_LE, None)
        policy = parse_contract_bytes(json.dumps({"version": 1, "allow_row_reorder": allowed, "columns": {
            "amt": {"type": "decimal", "comparison": "decimal-equivalent"},
            "text": {"type": "text", "required": True, "length": len(base[0][1])}}}).encode())
        limits = Limits(max_detail_findings=max_details)
        result = compare_tables(before_table, after_table, CompareOptions(keys=("id",), contract=policy, limits=limits),
                                byte_equal=before_bytes == after_bytes)
        if mode in (5, 6):
            expected_code = "duplicate_key" if mode == 5 else "empty_key"
            expected_location = max(target, (target + 1) % 4) + 2 if mode == 5 else target + 2
            finding = result.findings[0]
            actual = (result.exit_code, result.complete, finding.code, finding.record, finding.column, finding.side, finding.values)
            expected = (2, False, expected_code, expected_location, None if mode == 5 else 1, "after", ())
        else:
            expect_pass = mode in (0, 2) or mode == 7 and allowed
            actual = (result.exit_code, result.complete, result.contract_satisfied,
                      result.table_equal, result.byte_equal, result.counts["matched_rows"],
                      result.counts["changed_cells"], result.counts["allowed_cell_changes"],
                      result.counts["disallowed_cell_changes"], result.counts["added_rows"], result.counts["removed_rows"],
                      result.counts["row_order_changed"], result.counts["schema_violations"],
                      result.emitted_count + result.omitted_count == sum(result.finding_totals.values()))
            expected = (0 if expect_pass else 1, True, expect_pass, mode == 0, False, 3 if mode == 3 else 4,
                        int(mode in (1, 2)), int(mode == 2), int(mode == 1), int(mode == 4), int(mode == 3),
                        mode == 7, int(mode == 1), True)
            if mode in (1, 2) and "CELL_CHANGED" in result.finding_totals:
                for f in result.findings:
                    if f.code == "CELL_CHANGED":
                        assert (f.record, f.after_record, f.column) == (int(key[1:]) + 2, target + 2, 2 if mode == 1 else 3)
            assert "synthetic_" not in json.dumps(to_dict(result))
        check("keyed_comparisons", (i, mode, target, allowed, base, after, max_details), actual, expected)
        scan = scan_table(before_table, ScanOptions(contract=policy, limits=limits))
        assert scan.complete and scan.counts["schema_violations"] == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", type=int, default=100, help="percentage of cases (1–100)")
    parser.add_argument("--source-revision", default="unspecified")
    parser.add_argument("--seed", type=int, default=20261229)
    args = parser.parse_args()
    RNG.seed(args.seed)
    if not 1 <= args.scale <= 100:
        parser.error("--scale must be in 1–100")
    started = time.perf_counter()
    sizes = ((numeric_cases, 700000), (risk_cases, 200000), (valid_cases, 60000),
             (malformed_cases, 20000), (compare_cases, 20000))
    for run, size in sizes:
        run(size * args.scale // 100)
        print(json.dumps({"progress": dict(COUNTS), "elapsed_seconds": round(time.perf_counter()-started, 3)}), flush=True)
    print(json.dumps({"source_revision": args.source_revision, "python": __import__("platform").python_version(),
                      "seed": args.seed, "cases": dict(COUNTS), "total_cases": sum(COUNTS.values()), "failures": 0,
                      "case_stream_sha256": DIGEST.hexdigest(), "elapsed_seconds": round(time.perf_counter()-started, 3)},
                     sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
