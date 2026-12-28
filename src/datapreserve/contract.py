"""Bounded local JSON preservation contract parsing, validation, and numeric grammar."""

from __future__ import annotations

import hashlib
import json
import os
import re
from decimal import Decimal
from typing import Iterable

from .limits import DEFAULT_LIMITS, Limits
from .model import ColumnSpec, Contract, ContractError, LimitExceededError
from .source import read_source_snapshot

_ALLOWED_TOP_KEYS = frozenset(
    {"version", "columns", "allow_row_reorder", "allow_column_reorder"}
)
_ALLOWED_COLUMN_KEYS = frozenset({"type", "comparison", "required", "length"})
_ALLOWED_TYPES = frozenset({"text", "integer", "decimal"})
_ALLOWED_COMPARISONS = frozenset({"exact", "decimal-equivalent"})

# Strict full-string ASCII patterns (used with fullmatch to prevent trailing-\n bypass; DP-M1-001).
_BOUNDED_INT_RE = re.compile(r"[+-]?[0-9]+", re.ASCII)
_BOUNDED_DECIMAL_RE = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?", re.ASCII)


def _has_invalid_unicode_scalar(value: str) -> bool:
    """Return True if value contains NUL or any unpaired UTF-16 surrogate code point."""
    return "\x00" in value or any(0xD800 <= ord(ch) <= 0xDFFF for ch in value)


def is_valid_bounded_integer(value: str, *, max_chars: int = DEFAULT_LIMITS.max_numeric_chars) -> bool:
    """Return True iff value matches the bounded ASCII signed integer grammar."""
    return len(value) <= max_chars and _BOUNDED_INT_RE.fullmatch(value) is not None


def is_valid_bounded_decimal(value: str, *, max_chars: int = DEFAULT_LIMITS.max_numeric_chars) -> bool:
    """Return True iff value matches the bounded ASCII decimal grammar (no exponent/locale)."""
    return len(value) <= max_chars and _BOUNDED_DECIMAL_RE.fullmatch(value) is not None


def parse_bounded_decimal(value: str, *, max_chars: int = DEFAULT_LIMITS.max_numeric_chars) -> Decimal:
    """Parse a bounded ASCII decimal string into an exact Decimal without float arithmetic."""
    if not is_valid_bounded_decimal(value, max_chars=max_chars):
        raise ContractError("invalid_decimal_value", "Value does not match bounded decimal grammar.")
    return Decimal(value)


def decimals_equivalent(
    left: str,
    right: str,
    *,
    max_chars: int = DEFAULT_LIMITS.max_numeric_chars,
) -> bool:
    """Exact Decimal equality under bounded ASCII decimal grammar (returns False if either invalid)."""
    if not is_valid_bounded_decimal(left, max_chars=max_chars):
        return False
    if not is_valid_bounded_decimal(right, max_chars=max_chars):
        return False
    return Decimal(left) == Decimal(right)


def _check_json_depth(text: str, max_depth: int) -> None:
    """Enforce JSON container nesting depth in O(n) before json.loads recursion."""
    depth = 0
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{" or ch == "[":
            depth += 1
            if depth > max_depth:
                raise LimitExceededError(
                    "contract_depth_limit_exceeded",
                    "Contract JSON nesting depth exceeds configured limit.",
                )
        elif ch == "}" or ch == "]":
            depth -= 1


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate_contract_key", "Contract JSON contains duplicate keys.")
        result[key] = value
    return result


def _reject_json_constant(token: str) -> object:
    raise ContractError("invalid_json_constant", "Non-standard JSON numeric constants are rejected.")


def parse_contract_bytes(raw_bytes: bytes, *, limits: Limits = DEFAULT_LIMITS) -> Contract:
    """Parse and validate a preservation contract from raw UTF-8 JSON bytes."""
    if len(raw_bytes) > limits.max_contract_bytes:
        raise LimitExceededError(
            "contract_byte_limit_exceeded",
            "Contract file exceeds byte limit.",
        )
    if b"\x00" in raw_bytes:
        raise ContractError("invalid_contract_encoding", "Contract contains NUL byte.")

    try:
        text = raw_bytes.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ContractError(
            "invalid_contract_encoding",
            "Contract must be valid UTF-8.",
        ) from exc

    _check_json_depth(text, limits.max_contract_depth)

    try:
        parsed = json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_json_constant,
        )
    except ContractError:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ContractError("invalid_contract_json", "Contract is not valid JSON.") from exc

    if not isinstance(parsed, dict):
        raise ContractError("invalid_contract_root", "Contract root must be a JSON object.")

    unknown_top = set(parsed.keys()) - _ALLOWED_TOP_KEYS
    if unknown_top:
        raise ContractError("unknown_contract_key", "Contract contains unsupported top-level key.")

    if "version" not in parsed:
        raise ContractError("missing_contract_version", "Contract must specify integer version 1.")
    version = parsed["version"]
    if type(version) is not int or version != 1:
        raise ContractError(
            "unsupported_contract_version",
            "Contract version must be integer 1 (booleans rejected).",
        )

    allow_row_reorder = parsed["allow_row_reorder"] if "allow_row_reorder" in parsed else False
    if type(allow_row_reorder) is not bool:
        raise ContractError("invalid_contract_field", "allow_row_reorder must be a boolean.")

    allow_column_reorder = (
        parsed["allow_column_reorder"] if "allow_column_reorder" in parsed else False
    )
    if type(allow_column_reorder) is not bool:
        raise ContractError("invalid_contract_field", "allow_column_reorder must be a boolean.")

    raw_columns = parsed["columns"] if "columns" in parsed else {}
    if not isinstance(raw_columns, dict):
        raise ContractError("invalid_contract_field", "columns must be a JSON object.")
    if len(raw_columns) > limits.max_columns:
        raise LimitExceededError(
            "column_limit_exceeded",
            "Contract declares more columns than limits.max_columns.",
        )

    columns: dict[str, ColumnSpec] = {}
    for col_name, raw_spec in raw_columns.items():
        if (
            not isinstance(col_name, str)
            or col_name == ""
            or col_name.strip() == ""
            or _has_invalid_unicode_scalar(col_name)
        ):
            raise ContractError(
                "invalid_column_name",
                "Contract column names must be non-empty valid Unicode scalar strings without NUL.",
            )
        if len(col_name) > limits.max_field_chars:
            raise LimitExceededError(
                "field_length_limit_exceeded",
                "Contract column name exceeds limits.max_field_chars.",
            )
        if not isinstance(raw_spec, dict):
            raise ContractError(
                "invalid_column_spec",
                "Each column specification must be a JSON object.",
            )
        unknown_col = set(raw_spec.keys()) - _ALLOWED_COLUMN_KEYS
        if unknown_col:
            raise ContractError(
                "unknown_column_key",
                "Column specification contains unsupported key.",
            )
        if "type" not in raw_spec:
            raise ContractError(
                "missing_column_type",
                "Each declared column specification must include 'type'.",
            )
        col_type = raw_spec["type"]
        if not isinstance(col_type, str) or col_type not in _ALLOWED_TYPES:
            raise ContractError("invalid_column_type", "Unsupported column type.")

        comparison = raw_spec["comparison"] if "comparison" in raw_spec else "exact"
        if not isinstance(comparison, str) or comparison not in _ALLOWED_COMPARISONS:
            raise ContractError("invalid_comparison_policy", "Unsupported comparison policy.")
        if comparison == "decimal-equivalent" and col_type != "decimal":
            raise ContractError(
                "invalid_comparison_for_type",
                "decimal-equivalent comparison is only valid for decimal columns.",
            )

        required = raw_spec["required"] if "required" in raw_spec else False
        if type(required) is not bool:
            raise ContractError("invalid_column_field", "Column 'required' must be a boolean.")

        # Distinguish omitted length from explicit null (DP-M1-002).
        length: int | None = None
        if "length" in raw_spec:
            raw_length = raw_spec["length"]
            if type(raw_length) is not int or raw_length < 0 or raw_length > limits.max_field_chars:
                raise ContractError(
                    "invalid_column_length",
                    "Column 'length' must be an integer between 0 and max_field_chars.",
                )
            length = raw_length

        # Contradictory required=true with length=0 rejected (A-07).
        if required and length == 0:
            raise ContractError(
                "contradictory_required_zero_length",
                "Column cannot be both required=true and length=0.",
            )

        columns[col_name] = ColumnSpec(
            type=col_type,  # type: ignore[arg-type]
            comparison=comparison,  # type: ignore[arg-type]
            required=required,
            length=length,
        )

    fingerprint = hashlib.sha256(raw_bytes).hexdigest()
    return Contract(
        version=version,
        columns=columns,
        allow_row_reorder=allow_row_reorder,
        allow_column_reorder=allow_column_reorder,
        fingerprint_sha256=fingerprint,
    )


def load_contract_file(
    path: str | os.PathLike[str],
    *,
    limits: Limits = DEFAULT_LIMITS,
) -> Contract:
    """Read and validate a local regular JSON contract file."""
    snapshot = read_source_snapshot(path, max_bytes=limits.max_contract_bytes, limits=limits)
    return parse_contract_bytes(snapshot.raw_bytes, limits=limits)


def validate_contract_for_keys(contract: Contract, key_columns: Iterable[str]) -> None:
    """Reject contracts that apply decimal-equivalent comparison to any key column."""
    for key_col in key_columns:
        spec = contract.columns.get(key_col)
        if spec is not None and spec.comparison == "decimal-equivalent":
            raise ContractError(
                "decimal_equivalent_not_allowed_on_key",
                "decimal-equivalent comparison cannot be applied to a key column.",
            )
