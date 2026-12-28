"""Validated immutable resource budgets for DataPreserve."""

from __future__ import annotations

import csv
from dataclasses import dataclass

from .model import LimitExceededError


def _require_positive_int(name: str, value: object) -> int:
    if type(value) is not int or value <= 0:
        raise LimitExceededError(
            "invalid_limit_config",
            f"Limit '{name}' must be a positive integer.",
        )
    return value


@dataclass(frozen=True, slots=True)
class Limits:
    """Immutable resource limits enforced before unbounded allocations."""

    max_file_bytes: int = 16 * 1024 * 1024
    max_data_records: int = 100_000
    max_columns: int = 256
    max_cells: int = 1_000_000
    max_field_chars: int = 65_536
    max_record_chars: int = 1_048_576
    max_contract_bytes: int = 65_536
    max_contract_depth: int = 16
    max_detail_findings: int = 1_000
    max_numeric_chars: int = 128

    def __post_init__(self) -> None:
        fields = (
            "max_file_bytes",
            "max_data_records",
            "max_columns",
            "max_cells",
            "max_field_chars",
            "max_record_chars",
            "max_contract_bytes",
            "max_contract_depth",
            "max_detail_findings",
            "max_numeric_chars",
        )
        for field_name in fields:
            _require_positive_int(field_name, getattr(self, field_name))

        if self.max_field_chars > self.max_record_chars:
            raise LimitExceededError(
                "invalid_limit_config",
                "max_field_chars cannot exceed max_record_chars.",
            )
        # Never mutate global csv.field_size_limit(); enforce configured cap within it.
        if self.max_field_chars > csv.field_size_limit():
            raise LimitExceededError(
                "invalid_limit_config",
                "max_field_chars exceeds the process csv.field_size_limit().",
            )


DEFAULT_LIMITS = Limits()
