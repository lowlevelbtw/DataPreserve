"""Strict CSV quote-grammar guard, stdlib reader cross-check, and Table loader."""

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
from dataclasses import dataclass

from .decoding import decode_bytes
from .limits import DEFAULT_LIMITS, Limits
from .model import (
    DecodedText,
    Delimiter,
    LimitExceededError,
    ParseError,
    Record,
    SourceError,
    SourceSnapshot,
    Table,
    TerminatorKind,
)
from .source import read_source_snapshot

_STATE_FIELD_START = 0
_STATE_UNQUOTED = 1
_STATE_QUOTED = 2
_STATE_AFTER_QUOTE = 3

_ALT_DELIMITERS = (";", "\t", "|")
_SHA256_HEX_RE = re.compile(r"[0-9a-f]{64}", re.ASCII)


@dataclass(frozen=True, slots=True)
class _RecordSpan:
    physical_start_line: int
    physical_end_line: int
    field_count: int


@dataclass(frozen=True, slots=True)
class _GuardResult:
    spans: tuple[_RecordSpan, ...]
    terminators: tuple[TerminatorKind, ...]
    header_first_field_quoted: bool


def _scan_grammar(text: str, delimiter: str, limits: Limits) -> _GuardResult:
    """Validate strict RFC-inspired CSV quote grammar and enforce budgets before decoding."""
    if text == "":
        raise ParseError("empty_input", "CSV input is empty; a header record is required.")
    if "\x00" in text:
        raise ParseError("nul_character", "CSV input contains NUL (U+0000), which is rejected.")
    if any(0xD800 <= ord(ch) <= 0xDFFF for ch in text):
        raise ParseError(
            "invalid_unicode_surrogate",
            "CSV input contains unpaired UTF-16 surrogate code point.",
        )

    n = len(text)
    i = 0
    state = _STATE_FIELD_START
    line_no = 1
    record_start_line = 1
    field_count = 0
    field_chars = 0
    record_chars = 0
    total_cells = 0
    spans: list[_RecordSpan] = []
    seen_terminators: list[TerminatorKind] = []
    terminator_set: set[TerminatorKind] = set()
    header_first_field_quoted = False

    def record_terminator(kind: TerminatorKind) -> None:
        if kind not in terminator_set:
            terminator_set.add(kind)
            seen_terminators.append(kind)

    def finish_record(end_line: int) -> None:
        nonlocal field_count, field_chars, record_chars, total_cells, record_start_line
        completed_fields = field_count + 1
        if completed_fields > limits.max_columns:
            raise LimitExceededError("column_limit_exceeded", "Column count exceeds limit.")
        if len(spans) > 0 and len(spans) >= limits.max_data_records + 1:
            raise LimitExceededError("record_limit_exceeded", "Data record count exceeds limit.")
        total_cells += completed_fields
        if total_cells > limits.max_cells:
            raise LimitExceededError("cell_limit_exceeded", "Total cell count exceeds limit.")
        spans.append(_RecordSpan(record_start_line, end_line, completed_fields))
        field_count = 0
        field_chars = 0
        record_chars = 0

    while i < n:
        ch = text[i]

        if state == _STATE_FIELD_START:
            if ch == '"':
                if len(spans) == 0 and field_count == 0:
                    header_first_field_quoted = True
                record_chars += 1
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
                state = _STATE_QUOTED
                i += 1
            elif ch == delimiter:
                field_count += 1
                if field_count + 1 > limits.max_columns:
                    raise LimitExceededError("column_limit_exceeded", "Column count exceeds limit.")
                field_chars = 0
                record_chars += 1
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
                i += 1
            elif ch == "\r" or ch == "\n":
                if field_count == 0:
                    raise ParseError("blank_line", "Physically blank lines are not allowed.", location=(len(spans)+1, record_start_line, line_no, None))
                if ch == "\r" and i + 1 < n and text[i + 1] == "\n":
                    record_terminator("CRLF")
                    i += 2
                elif ch == "\r":
                    record_terminator("CR")
                    i += 1
                else:
                    record_terminator("LF")
                    i += 1
                finish_record(line_no)
                line_no += 1
                record_start_line = line_no
                state = _STATE_FIELD_START
            else:
                field_chars = 1
                record_chars += 1
                if field_chars > limits.max_field_chars:
                    raise LimitExceededError(
                        "field_length_limit_exceeded", "Field length exceeds limit."
                    )
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
                state = _STATE_UNQUOTED
                i += 1

        elif state == _STATE_UNQUOTED:
            if ch == '"':
                raise ParseError(
                    "bare_quote_in_unquoted_field",
                    "Bare double quote inside an unquoted CSV field.",
                    location=(len(spans)+1, record_start_line, line_no, field_count+1),
                )
            elif ch == delimiter:
                field_count += 1
                if field_count + 1 > limits.max_columns:
                    raise LimitExceededError("column_limit_exceeded", "Column count exceeds limit.")
                field_chars = 0
                record_chars += 1
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
                state = _STATE_FIELD_START
                i += 1
            elif ch == "\r" or ch == "\n":
                if ch == "\r" and i + 1 < n and text[i + 1] == "\n":
                    record_terminator("CRLF")
                    i += 2
                elif ch == "\r":
                    record_terminator("CR")
                    i += 1
                else:
                    record_terminator("LF")
                    i += 1
                finish_record(line_no)
                line_no += 1
                record_start_line = line_no
                state = _STATE_FIELD_START
            else:
                field_chars += 1
                record_chars += 1
                if field_chars > limits.max_field_chars:
                    raise LimitExceededError(
                        "field_length_limit_exceeded", "Field length exceeds limit."
                    )
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
                i += 1

        elif state == _STATE_QUOTED:
            if ch == '"':
                if i + 1 < n and text[i + 1] == '"':
                    field_chars += 1
                    record_chars += 2
                    if field_chars > limits.max_field_chars:
                        raise LimitExceededError(
                            "field_length_limit_exceeded", "Field length exceeds limit."
                        )
                    if record_chars > limits.max_record_chars:
                        raise LimitExceededError(
                            "record_length_limit_exceeded", "Record length exceeds limit."
                        )
                    i += 2
                else:
                    record_chars += 1
                    if record_chars > limits.max_record_chars:
                        raise LimitExceededError(
                            "record_length_limit_exceeded", "Record length exceeds limit."
                        )
                    state = _STATE_AFTER_QUOTE
                    i += 1
            elif ch == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    field_chars += 2
                    record_chars += 2
                    i += 2
                else:
                    field_chars += 1
                    record_chars += 1
                    i += 1
                line_no += 1
                if field_chars > limits.max_field_chars:
                    raise LimitExceededError(
                        "field_length_limit_exceeded", "Field length exceeds limit."
                    )
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
            elif ch == "\n":
                field_chars += 1
                record_chars += 1
                line_no += 1
                if field_chars > limits.max_field_chars:
                    raise LimitExceededError(
                        "field_length_limit_exceeded", "Field length exceeds limit."
                    )
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
                i += 1
            else:
                field_chars += 1
                record_chars += 1
                if field_chars > limits.max_field_chars:
                    raise LimitExceededError(
                        "field_length_limit_exceeded", "Field length exceeds limit."
                    )
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
                i += 1

        else:  # _STATE_AFTER_QUOTE
            if ch == delimiter:
                field_count += 1
                if field_count + 1 > limits.max_columns:
                    raise LimitExceededError("column_limit_exceeded", "Column count exceeds limit.")
                field_chars = 0
                record_chars += 1
                if record_chars > limits.max_record_chars:
                    raise LimitExceededError(
                        "record_length_limit_exceeded", "Record length exceeds limit."
                    )
                state = _STATE_FIELD_START
                i += 1
            elif ch == "\r" or ch == "\n":
                if ch == "\r" and i + 1 < n and text[i + 1] == "\n":
                    record_terminator("CRLF")
                    i += 2
                elif ch == "\r":
                    record_terminator("CR")
                    i += 1
                else:
                    record_terminator("LF")
                    i += 1
                finish_record(line_no)
                line_no += 1
                record_start_line = line_no
                state = _STATE_FIELD_START
            else:
                raise ParseError(
                    "trailing_chars_after_quote",
                    "Unexpected character after closing quote.",
                    location=(len(spans)+1, record_start_line, line_no, field_count+1),
                )

    if state == _STATE_QUOTED:
        raise ParseError("unterminated_quoted_field", "Unterminated quoted CSV field at EOF.", location=(len(spans)+1, record_start_line, line_no, field_count+1))
    if state in (_STATE_UNQUOTED, _STATE_AFTER_QUOTE) or field_count > 0:
        finish_record(line_no)

    if not spans:
        raise ParseError("empty_input", "CSV input contains no records.")

    return _GuardResult(
        spans=tuple(spans),
        terminators=tuple(seen_terminators),
        header_first_field_quoted=header_first_field_quoted,
    )


def _find_case_fold_collisions(headers: tuple[str, ...]) -> tuple[tuple[int, ...], ...]:
    buckets: dict[str, list[int]] = {}
    for idx, name in enumerate(headers):
        buckets.setdefault(name.casefold(), []).append(idx)
    return tuple(tuple(indices) for indices in buckets.values() if len(indices) > 1)


def parse_csv_text(
    decoded: DecodedText,
    *,
    byte_count: int,
    sha256: str,
    delimiter: Delimiter = Delimiter.COMMA,
    delimiter_explicit: bool = False,
    limits: Limits = DEFAULT_LIMITS,
) -> Table:
    """Parse strictly decoded CSV text using the grammar guard and stdlib csv.reader.

    Trust boundary: original raw bytes are unavailable here, so byte_count and sha256
    are caller-declared metadata validated against limits.max_file_bytes. Use
    parse_csv_snapshot() or load_csv_file() for direct raw-byte verification.
    """
    if type(byte_count) is not int or byte_count < 0:
        raise LimitExceededError(
            "invalid_byte_count",
            "Declared byte_count must be a non-negative integer.",
        )
    if byte_count > limits.max_file_bytes:
        raise LimitExceededError(
            "file_byte_limit_exceeded",
            "Declared byte_count exceeds configured max_file_bytes.",
        )
    # Every supported encoding uses >=1 byte per char (UTF-16 uses >=2); reject impossible counts.
    min_bytes = len(decoded.text) * (2 if decoded.encoding.startswith("utf-16") else 1)
    if byte_count < min_bytes:
        raise LimitExceededError(
            "inconsistent_byte_count",
            "Declared byte_count is smaller than the minimum encoded byte length of decoded text.",
        )
    if not isinstance(sha256, str) or _SHA256_HEX_RE.fullmatch(sha256) is None:
        raise SourceError(
            "invalid_sha256",
            "Declared sha256 must be a 64-character lowercase hexadecimal digest.",
        )
    # Re-check without mutating global csv.field_size_limit() in case another caller lowered it (A-08).
    if limits.max_field_chars > csv.field_size_limit():
        raise LimitExceededError(
            "process_field_size_limit_exceeded",
            "Configured max_field_chars exceeds the current process csv.field_size_limit().",
        )
    guard = _scan_grammar(decoded.text, delimiter.value, limits)

    reader = csv.reader(
        io.StringIO(decoded.text, newline=""),
        delimiter=delimiter.value,
        quotechar='"',
        doublequote=True,
        strict=True,
    )

    records: list[Record] = []
    try:
        for rec_idx, row in enumerate(reader, start=1):
            if rec_idx > len(guard.spans):
                raise ParseError(
                    "parser_guard_mismatch",
                    "CSV reader produced more records than grammar guard.",
                )
            span = guard.spans[rec_idx - 1]
            if len(row) != span.field_count or reader.line_num != span.physical_end_line:
                raise ParseError(
                    "parser_guard_mismatch",
                    "CSV reader disagreed with grammar guard on record shape or line span.",
                )
            records.append(
                Record(
                    record_number=rec_idx,
                    physical_start_line=span.physical_start_line,
                    physical_end_line=span.physical_end_line,
                    cells=tuple(row),
                )
            )
    except csv.Error as exc:
        raise ParseError("csv_reader_error", "Standard CSV reader rejected input.") from exc

    if len(records) != len(guard.spans):
        raise ParseError(
            "parser_guard_mismatch",
            "CSV reader produced fewer records than grammar guard.",
        )

    header_record = records[0]
    headers = header_record.cells

    if (
        not delimiter_explicit
        and delimiter is Delimiter.COMMA
        and len(headers) == 1
        and not guard.header_first_field_quoted
        and any(alt in headers[0] for alt in _ALT_DELIMITERS)
    ):
        raise ParseError(
            "ambiguous_delimiter_confirmation_required",
            "Single-column header contains an unquoted alternate delimiter; specify delimiter explicitly.",
        )

    for index, col_name in enumerate(headers, 1):
        if col_name == "" or col_name.strip() == "":
            raise ParseError(
                "invalid_header",
                "Header contains an empty or whitespace-only column name.",
                location=(header_record.record_number, header_record.physical_start_line,
                          header_record.physical_end_line, index),
            )

    seen_headers: set[str] = set()
    for index, col_name in enumerate(headers, 1):
        if col_name in seen_headers:
            raise ParseError(
                "duplicate_header", "Header contains duplicate exact column names.",
                location=(header_record.record_number, header_record.physical_start_line,
                          header_record.physical_end_line, index),
            )
        seen_headers.add(col_name)

    expected_cols = len(headers)
    data_rows = records[1:]
    for rec in data_rows:
        if len(rec.cells) != expected_cols:
            raise ParseError(
                "ragged_record",
                f"Record {rec.record_number} field count does not match header column count.",
                location=(rec.record_number, rec.physical_start_line, rec.physical_end_line, None),
            )

    return Table(
        headers=headers,
        header_record=header_record,
        rows=tuple(data_rows),
        delimiter=delimiter,
        delimiter_explicit=delimiter_explicit,
        line_terminators=guard.terminators,
        case_fold_header_collisions=_find_case_fold_collisions(headers),
        byte_count=byte_count,
        sha256=sha256,
        encoding=decoded.encoding,
        bom=decoded.bom,
    )


def parse_csv_snapshot(
    snapshot: SourceSnapshot,
    *,
    encoding: str | None = None,
    delimiter: Delimiter = Delimiter.COMMA,
    delimiter_explicit: bool = False,
    limits: Limits = DEFAULT_LIMITS,
) -> Table:
    """Decode and parse an already-captured SourceSnapshot under the selected Limits."""
    actual_bytes = len(snapshot.raw_bytes)
    if type(snapshot.byte_count) is not int or snapshot.byte_count != actual_bytes:
        raise SourceError(
            "snapshot_byte_count_mismatch",
            "SourceSnapshot byte_count does not match len(raw_bytes).",
        )
    if actual_bytes > limits.max_file_bytes:
        raise LimitExceededError(
            "file_byte_limit_exceeded",
            "Source snapshot byte length exceeds configured max_file_bytes.",
        )
    if hashlib.sha256(snapshot.raw_bytes).hexdigest() != snapshot.sha256:
        raise SourceError(
            "snapshot_sha256_mismatch",
            "SourceSnapshot sha256 does not match SHA-256 of raw_bytes.",
        )
    decoded = decode_bytes(snapshot.raw_bytes, encoding=encoding)
    return parse_csv_text(
        decoded,
        byte_count=snapshot.byte_count,
        sha256=snapshot.sha256,
        delimiter=delimiter,
        delimiter_explicit=delimiter_explicit,
        limits=limits,
    )


def load_csv_file(
    path: str | os.PathLike[str],
    *,
    encoding: str | None = None,
    delimiter: Delimiter = Delimiter.COMMA,
    delimiter_explicit: bool = False,
    limits: Limits = DEFAULT_LIMITS,
) -> Table:
    """Read, strictly decode, and parse a local regular CSV file into an immutable Table."""
    snapshot = read_source_snapshot(path, max_bytes=limits.max_file_bytes, limits=limits)
    return parse_csv_snapshot(
        snapshot,
        encoding=encoding,
        delimiter=delimiter,
        delimiter_explicit=delimiter_explicit,
        limits=limits,
    )
