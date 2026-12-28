"""Immutable typed data model and safe exception hierarchy for DataPreserve M1."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
from typing import Literal, Mapping

ColumnType = Literal["text", "integer", "decimal"]
ComparisonPolicy = Literal["exact", "decimal-equivalent"]
TerminatorKind = Literal["CRLF", "LF", "CR"]


class Delimiter(Enum):
    """Supported named CSV delimiters."""

    COMMA = ","
    SEMICOLON = ";"
    TAB = "\t"
    PIPE = "|"

    @classmethod
    def from_name(cls, name: str) -> "Delimiter":
        key = name.strip().lower()
        mapping = {
            "comma": cls.COMMA,
            "semicolon": cls.SEMICOLON,
            "tab": cls.TAB,
            "pipe": cls.PIPE,
        }
        if key not in mapping:
            raise ParseError("unsupported_delimiter", "Unsupported delimiter name.")
        return mapping[key]


class DataPreserveError(Exception):
    """Base error with a stable machine code and redacted human message."""

    def __init__(self, code: str, message: str, *, location: tuple[int, int, int, int | None] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        # Numeric coordinates only: record, start line, end line, optional column.
        self.location = location


class IncompleteError(DataPreserveError):
    """Input or configuration prevents complete, trustworthy analysis."""


class SourceError(IncompleteError):
    """Regular-file access, symlink, alias, or concurrent mutation error."""


class DecodingError(IncompleteError):
    """Encoding, BOM conflict, NUL byte, or strict decode failure."""


class ParseError(IncompleteError):
    """CSV grammar, shape, header, or delimiter-confirmation failure."""


class LimitExceededError(IncompleteError):
    """Configured byte, record, column, cell, field, or depth cap exceeded."""


class ContractError(IncompleteError):
    """Preservation contract JSON syntax, schema, or key-policy failure."""


class InternalError(DataPreserveError):
    """Unexpected internal invariant failure."""


@dataclass(frozen=True, slots=True)
class FileStatSignature:
    """Comparable file metadata captured before and after reading."""

    size: int
    mtime_ns: int
    ctime_ns: int
    ino: int
    dev: int


@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    """Bounded read-only byte snapshot and SHA-256 digest of a regular file."""

    raw_bytes: bytes
    byte_count: int
    sha256: str
    stat_before: FileStatSignature
    stat_after: FileStatSignature


@dataclass(frozen=True, slots=True)
class DecodedText:
    """Strictly decoded text and its provenance metadata."""

    text: str
    encoding: str
    bom: str | None
    explicit_encoding: bool


@dataclass(frozen=True, slots=True)
class Record:
    """One parsed CSV record with 1-based record and physical line spans."""

    record_number: int
    physical_start_line: int
    physical_end_line: int
    cells: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.cells) is not tuple:
            object.__setattr__(self, "cells", tuple(self.cells))


@dataclass(frozen=True, slots=True)
class Table:
    """Lossless parsed CSV table with byte, encoding, and structural metadata."""

    headers: tuple[str, ...]
    header_record: Record
    rows: tuple[Record, ...]
    delimiter: Delimiter
    delimiter_explicit: bool
    line_terminators: tuple[TerminatorKind, ...]
    case_fold_header_collisions: tuple[tuple[int, ...], ...]
    byte_count: int
    sha256: str
    encoding: str
    bom: str | None

    def __post_init__(self) -> None:
        if type(self.headers) is not tuple:
            object.__setattr__(self, "headers", tuple(self.headers))
        if type(self.rows) is not tuple:
            object.__setattr__(self, "rows", tuple(self.rows))
        if type(self.line_terminators) is not tuple:
            object.__setattr__(self, "line_terminators", tuple(self.line_terminators))
        object.__setattr__(
            self,
            "case_fold_header_collisions",
            tuple(tuple(group) for group in self.case_fold_header_collisions),
        )


@dataclass(frozen=True, slots=True)
class ColumnSpec:
    """Declared preservation contract rule for a single column."""

    type: ColumnType
    comparison: ComparisonPolicy = "exact"
    required: bool = False
    length: int | None = None


@dataclass(frozen=True, slots=True)
class Contract:
    """Validated immutable preservation contract."""

    version: int
    columns: Mapping[str, ColumnSpec]
    allow_row_reorder: bool
    allow_column_reorder: bool
    fingerprint_sha256: str

    def __post_init__(self) -> None:
        # Always copy defensively, even when supplied a MappingProxyType (DP-M1-004).
        object.__setattr__(self, "columns", MappingProxyType(dict(self.columns)))
