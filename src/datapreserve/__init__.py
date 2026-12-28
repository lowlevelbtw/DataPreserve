"""DataPreserve — local CSV preservation checks."""

from __future__ import annotations

from .contract import (
    decimals_equivalent,
    is_valid_bounded_decimal,
    is_valid_bounded_integer,
    load_contract_file,
    parse_bounded_decimal,
    parse_contract_bytes,
    validate_contract_for_keys,
)
from .csv_reader import load_csv_file, parse_csv_snapshot, parse_csv_text
from .decoding import decode_bytes, normalize_encoding_name
from .limits import DEFAULT_LIMITS, Limits
from .model import (
    ColumnSpec,
    Contract,
    ContractError,
    DataPreserveError,
    DecodedText,
    DecodingError,
    Delimiter,
    FileStatSignature,
    IncompleteError,
    InternalError,
    LimitExceededError,
    ParseError,
    Record,
    SourceError,
    SourceSnapshot,
    Table,
)
from .source import read_source_snapshot
from .results import CompareOptions, CompareResult, FileOptions, Finding, ScanOptions, ScanResult
from .scan import scan_file, scan_table
from .compare import compare_files, compare_tables

__version__ = "0.1.0.dev11"

__all__ = [
    "__version__",
    "FileOptions", "ScanOptions", "CompareOptions", "ScanResult", "CompareResult",
    "Finding", "scan_file", "scan_table", "compare_files", "compare_tables",
    "ColumnSpec",
    "Contract",
    "ContractError",
    "DEFAULT_LIMITS",
    "DataPreserveError",
    "DecodedText",
    "DecodingError",
    "Delimiter",
    "FileStatSignature",
    "IncompleteError",
    "InternalError",
    "LimitExceededError",
    "Limits",
    "ParseError",
    "Record",
    "SourceError",
    "SourceSnapshot",
    "Table",
    "decode_bytes",
    "decimals_equivalent",
    "is_valid_bounded_decimal",
    "is_valid_bounded_integer",
    "load_contract_file",
    "load_csv_file",
    "normalize_encoding_name",
    "parse_bounded_decimal",
    "parse_contract_bytes",
    "parse_csv_snapshot",
    "parse_csv_text",
    "read_source_snapshot",
    "validate_contract_for_keys",
]
