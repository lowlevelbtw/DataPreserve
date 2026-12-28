"""Immutable M2 configuration and report model."""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass, field
import heapq
from types import MappingProxyType
from typing import Mapping
from .contract import parse_contract_bytes
from .limits import DEFAULT_LIMITS, Limits
from .model import Contract, Delimiter, Record, Table

DEFAULT_CONTRACT = parse_contract_bytes(b'{"version":1}')
_SIDE_ORDER = {"before": 0, "after": 1, "pair": 2}

@dataclass(frozen=True, slots=True)
class FileOptions:
    encoding: str | None = None
    delimiter: Delimiter = Delimiter.COMMA
    delimiter_explicit: bool = False

@dataclass(frozen=True, slots=True)
class ScanOptions:
    file: FileOptions = FileOptions()
    contract: Contract | None = None
    limits: Limits = DEFAULT_LIMITS

@dataclass(frozen=True, slots=True)
class CompareOptions:
    before: FileOptions = FileOptions()
    after: FileOptions = FileOptions()
    keys: tuple[str, ...] = ()
    match_position: bool = False
    contract: Contract | None = None
    limits: Limits = DEFAULT_LIMITS

    def __post_init__(self) -> None:
        object.__setattr__(self, "keys", (self.keys,) if isinstance(self.keys, str) else tuple(self.keys))

@dataclass(frozen=True, slots=True)
class Finding:
    code: str
    severity: str
    evidence_kind: str
    side: str
    record: int | None = None
    physical_start_line: int | None = None
    physical_end_line: int | None = None
    column: int | None = None
    cause_tags: tuple[str, ...] = ()
    allowed: bool | None = None
    after_record: int | None = None
    after_physical_start_line: int | None = None
    after_physical_end_line: int | None = None
    after_column: int | None = None
    values: tuple[str, ...] = field(default=(), repr=False)

def observation(code: str, side: str, *, row: Record | None = None,
                column: int | None = None, severity: str = "warning",
                evidence_kind: str = "observed", cause_tags: tuple[str, ...] = (),
                allowed: bool | None = None, values: tuple[str, ...] = (),
                after_row: Record | None = None, after_column: int | None = None) -> Finding:
    return Finding(code, severity, evidence_kind, side,
                   row.record_number if row else None,
                   row.physical_start_line if row else None,
                   row.physical_end_line if row else None,
                   column, cause_tags, allowed,
                   after_row.record_number if after_row else None,
                   after_row.physical_start_line if after_row else None,
                   after_row.physical_end_line if after_row else None,
                   after_column, values)

@dataclass(frozen=True, slots=True)
class FileInterpretation:
    encoding: str
    bom: str | None
    delimiter: str
    delimiter_explicit: bool
    line_terminators: tuple[str, ...]
    sha256: str
    byte_count: int
    data_records: int
    columns: int

def interpretation(table: Table) -> FileInterpretation:
    return FileInterpretation(table.encoding, table.bom, table.delimiter.name.lower(),
                              table.delimiter_explicit, table.line_terminators, table.sha256,
                              table.byte_count, len(table.rows), len(table.headers))

@dataclass(frozen=True, slots=True)
class Result:
    operation: str
    status: str
    complete: bool
    interpretation: Mapping[str, FileInterpretation]
    counts: Mapping[str, int | bool]
    match_mode: str | None
    policy_fingerprint: str | None
    findings: tuple[Finding, ...]
    finding_totals: Mapping[str, int]
    emitted_count: int
    omitted_count: int
    byte_equal: bool | None = None
    table_equal: bool | None = None
    contract_satisfied: bool | None = None

    def __post_init__(self) -> None:
        for name in ("interpretation", "counts", "finding_totals"):
            object.__setattr__(self, name, MappingProxyType(dict(getattr(self, name))))

    @property
    def exit_code(self) -> int:
        return {"no_findings": 0, "contract_satisfied": 0, "findings": 1,
                "contract_violated": 1, "incomplete": 2, "internal_error": 3}[self.status]

ScanResult = Result
CompareResult = Result

@dataclass(frozen=True, slots=True)
class _NewestFirst:
    key: tuple[int, int, int, str, int]
    finding: Finding = field(compare=False)
    def __lt__(self, other: _NewestFirst) -> bool:
        return self.key > other.key

class Collector:
    """Exact counts and fixed-size heap of earliest canonical details."""
    def __init__(self, cap: int) -> None:
        self.cap = cap
        self.total: Counter[str] = Counter()
        self._heap: list[_NewestFirst] = []
        self.seen = 0

    def add(self, finding: Finding) -> None:
        self.total[finding.code] += 1
        self.seen += 1
        item = _NewestFirst((_SIDE_ORDER[finding.side], finding.record or 0,
                            finding.column or 0, finding.code, self.seen), finding)
        if len(self._heap) < self.cap:
            heapq.heappush(self._heap, item)
        elif item.key < self._heap[0].key:
            heapq.heapreplace(self._heap, item)

    def report(self, operation: str, status: str,
               files: Mapping[str, FileInterpretation], counts: Mapping[str, int | bool], *,
               policy: Contract | None = None, mode: str | None = None,
               byte_equal: bool | None = None, table_equal: bool | None = None,
               contract_satisfied: bool | None = None) -> Result:
        details = tuple(i.finding for i in sorted(self._heap, key=lambda item: item.key))
        return Result(operation, status, status not in {"incomplete", "internal_error"},
                      files, counts, mode, policy.fingerprint_sha256 if policy else None,
                      details, self.total, len(details), self.seen-len(details),
                      byte_equal, table_equal, contract_satisfied)

def incomplete(operation: str, code: str, limits: Limits, *,
               files: Mapping[str, FileInterpretation] | None = None,
               side: str = "before", policy: Contract | None = None,
               mode: str | None = None, internal: bool = False,
               location: tuple[int, int, int, int | None] | None = None) -> Result:
    collector = Collector(limits.max_detail_findings)
    if location is None:
        collector.add(observation(code, side, severity="error", evidence_kind="incomplete"))
    else:
        collector.add(Finding(code, "error", "incomplete", side, *location))
    return collector.report(operation, "internal_error" if internal else "incomplete",
                            files or {}, {}, policy=policy, mode=mode)
