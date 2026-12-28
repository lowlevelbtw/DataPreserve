"""Deterministic seeded property tests for DataPreserve M1 (1000+ valid, 1000+ malformed)."""

from __future__ import annotations

import csv
import hashlib
import random
import unittest

from datapreserve import (
    Delimiter,
    IncompleteError,
    decode_bytes,
    parse_csv_text,
)

VALID_SEED = 20261219
MALFORMED_SEED = 20261220
VALID_CASES = 1_050
MALFORMED_CASES = 1_050


def _quote_cell(cell: str, delim: str, force_quote: bool) -> str:
    needs_quote = force_quote or (delim in cell) or ('"' in cell) or ("\n" in cell) or ("\r" in cell)
    if not needs_quote:
        return cell
    return '"' + cell.replace('"', '""') + '"'


def _serialize_table(
    rows: list[list[str]],
    delim: str,
    terminator: str,
    rng: random.Random,
    trailing_nl: bool,
) -> tuple[str, list[tuple[int, int]]]:
    parts: list[str] = []
    spans: list[tuple[int, int]] = []
    line_no = 1
    for r_idx, row in enumerate(rows):
        start_line = line_no
        rendered_cells: list[str] = []
        for c_idx, cell in enumerate(row):
            # Single-column empty row must be quoted to avoid physically blank line.
            must_quote = len(row) == 1 and cell == ""
            force = must_quote or (rng.random() < 0.35)
            rendered = _quote_cell(cell, delim, force)
            rendered_cells.append(rendered)
            # Count embedded physical newlines inside cell (CRLF = 1 line)
            i = 0
            while i < len(cell):
                if cell[i] == "\r":
                    line_no += 1
                    i += 2 if (i + 1 < len(cell) and cell[i + 1] == "\n") else 1
                elif cell[i] == "\n":
                    line_no += 1
                    i += 1
                else:
                    i += 1
        end_line = line_no
        spans.append((start_line, end_line))
        line_text = delim.join(rendered_cells)
        if r_idx < len(rows) - 1 or trailing_nl:
            parts.append(line_text + terminator)
            line_no += 1
        else:
            parts.append(line_text)
    return "".join(parts), spans


class TestM1PropertySuites(unittest.TestCase):
    def test_seeded_valid_csv_tables(self) -> None:
        rng = random.Random(VALID_SEED)
        delimiters = list(Delimiter)
        terminators = ["\n", "\r\n", "\r"]
        alphabet = ["a", "b", "0", " ", '"', ",", ";", "\t", "|", "é", "ह", "中", "\n", "\r\n", "\r"]
        before_limit = csv.field_size_limit()

        for case_id in range(VALID_CASES):
            delim_enum = rng.choice(delimiters)
            delim = delim_enum.value
            term = rng.choice(terminators)
            trailing_nl = rng.choice([True, False])
            ncols = rng.randint(1, 6)
            nrows = rng.randint(0, 6)

            headers = [f"col_{c}_{rng.randint(0, 99)}" for c in range(ncols)]
            data_rows: list[list[str]] = []
            for _ in range(nrows):
                row = [
                    "".join(rng.choices(alphabet, k=rng.randint(0, 10)))
                    for _ in range(ncols)
                ]
                data_rows.append(row)

            all_rows = [headers] + data_rows
            text, expected_spans = _serialize_table(all_rows, delim, term, rng, trailing_nl)
            raw = text.encode("utf-8")
            decoded = decode_bytes(raw)
            table = parse_csv_text(
                decoded,
                byte_count=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),
                delimiter=delim_enum,
                delimiter_explicit=True,
            )

            self.assertEqual(table.headers, tuple(headers), f"case={case_id}")
            self.assertEqual(len(table.rows), nrows, f"case={case_id}")
            self.assertEqual(
                (table.header_record.physical_start_line, table.header_record.physical_end_line),
                expected_spans[0],
                f"case={case_id}",
            )
            for idx, rec in enumerate(table.rows):
                self.assertEqual(rec.cells, tuple(data_rows[idx]), f"case={case_id} row={idx}")
                self.assertEqual(
                    (rec.physical_start_line, rec.physical_end_line),
                    expected_spans[idx + 1],
                    f"case={case_id} row={idx}",
                )

        self.assertEqual(csv.field_size_limit(), before_limit)

    def test_seeded_malformed_and_mutated_inputs_fail_closed(self) -> None:
        rng = random.Random(MALFORMED_SEED)
        before_limit = csv.field_size_limit()

        for case_id in range(MALFORMED_CASES):
            kind = case_id % 7
            if kind == 0:
                # Bare quote inside unquoted field
                raw = f"a,b\n{rng.randint(1,9)},x\"y{case_id}\n".encode("utf-8")
            elif kind == 1:
                # Unterminated quoted field
                raw = f'a,b\n{case_id},"unclosed_{rng.randint(0,999)}\n'.encode("utf-8")
            elif kind == 2:
                # Trailing chars after closing quote
                raw = f'a,b\n{case_id},"ok"extra{rng.randint(0,99)}\n'.encode("utf-8")
            elif kind == 3:
                # Ragged row (too few or too many fields)
                extra = ",z" if (case_id % 2 == 0) else ""
                row = f"{case_id},v{extra}" if extra else f"{case_id}"
                raw = f"a,b\n{row}\n".encode("utf-8")
            elif kind == 4:
                # Physically blank line
                raw = f"a,b\n\n{case_id},ok\n".encode("utf-8")
            elif kind == 5:
                # NUL byte injection
                raw = f"a,b\n{case_id},val".encode("utf-8") + b"\x00tail\n"
            else:
                # Invalid UTF-8 byte sequence
                bad_byte = bytes([rng.choice([0x80, 0xFE, 0xFF, 0xC0, 0xC1])])
                raw = f"a,b\n{case_id},".encode("utf-8") + bad_byte + b"\n"

            with self.assertRaises(IncompleteError, msg=f"case={case_id} kind={kind} raw={raw!r}"):
                decoded = decode_bytes(raw)
                parse_csv_text(
                    decoded,
                    byte_count=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(),
                )

        self.assertEqual(csv.field_size_limit(), before_limit)


if __name__ == "__main__":
    unittest.main()
