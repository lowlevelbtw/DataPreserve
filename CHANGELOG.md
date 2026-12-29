# Changelog

## 0.1.0.dev13 (source development preview)

- Return the documented operational-error exit 3 when a CLI report's buffered stdout stream becomes unusable; avoid a second failed interpreter-shutdown flush and raw BrokenPipeError warning. Regression uses a real subprocess whose output pipe has no reader.
- Complete original CSV acceptance follow-up: common normalized report on native platform/version matrix, hardlink output alias, actual POSIX interrupt/write-limit controls, all default resource limits, malformed multi-MiB input, exact synthetic risk metrics and clean sdist rebuild/consumer install/uninstall tests.
- Preserve original Phase 0 documents and fixture bytes; no changes to parser, compare/scan semantics, contract or report schema. Human demand and stable release gates remain separate.

## 0.1.0.dev12 (source development preview)

- Report known header and key problem locations using the existing redacted record, physical line and column fields. Repeated headers identify the later column; repeated keys identify the later record, including composite keys. Empty key components identify their actual column.
- Preserve error precedence, status/exit codes, exact matching, and unknown coordinates as null. No report schema change.

## 0.1.0.dev11 (source development preview)

- Migrate deprecated setuptools license-table metadata to PEP 639 SPDX MIT metadata, keeping the approved LICENSE byte-for-byte. Require setuptools >=77.0.1 for source builds.
- Verify both wheel and source archive license metadata and packaged license bytes; preserve all original Phase 0 files. Runtime behavior and dependency requirements are unchanged.

## 0.1.0.dev10 (source development preview)

- Extend date-like risk patterns to ordinary slash/hyphen full-date spellings, without date parsing, validation or locale inference.
- Add `SCI_NOTATION_TEXT_CHANGED` when both unequal cells are exponent-shaped, without asserting numeric equivalence or cause. The prior shape-change tag retains its original meaning.
- Preserve exact matching, contract outcomes, bounded redaction, and original fixtures. Add targeted regression tests based on synthetic spreadsheet conversion diagnostics.

## 0.1.0.dev9 (source development preview)

- Compare Windows path and descriptor ctime within each stat API while maintaining cross-API identity, size and mtime checks. Preserve fail-closed same-API mutation detection and POSIX checks.
- Add three controlled regression tests. Hosted verification remains required. 

All notable changes to DataPreserve are documented in this file.

## [0.1.0.dev8] - Development candidate (static gates)

- Minimal annotation/naming and test formatting fixes for Ruff and mypy.
- Added Linux static CI checks and hash-pinned CI tooling.
- Runtime behavior is unchanged; no public release or license grant.

## [0.1.0.dev7] - Development candidate (M4)

- Command-specific sanitized usage help and actionable source diagnostics.
- Numeric record/line coordinates for selected grammar and shape failures.
- Deterministic end-to-end keyed corruption/unchanged control workflow.
- Current start guide and draft cross-platform native/coverage CI; original phase
  files retained. No license grant or public release.

## [0.1.0.dev6] - Development candidate (M3)

- Source distribution includes preserved Phase 0 artifacts, synthetic fixtures, native tests, and current usage guide. Wheel description is current usage rather than the historical README.
- Faster control-category search with equivalent Unicode code-point membership.
- Human reports distinguish unavailable assessments from actual equality results.
- No released version, supported-platform claim, or license grant.

## [0.1.0.dev5] - 2026-12-28 (M2 local development checkpoint)

- Added scan, compare, immutable result model, bounded redacted reports and CLI.
- Added native fixture and functional acceptance checks. See docs/M2-usage.md.
- Reconstructed following cloud rollback; rerun tests recorded. No release or license grants.

## [0.1.0.dev4] - 2026-12-23 (M1 Foundation Revision 04 — Adversarial Hardening)

### Fixed
- **P1 (`csv_reader.py`)**: `parse_csv_text` now rejects impossible `byte_count` values smaller than the minimum encoded byte length of `decoded.text` (`len(text)` for UTF-8/Windows-1252, `2 * len(text)` for UTF-16) and rejects malformed `sha256` strings (must be 64 lowercase hex chars).
- **P2 (`csv_reader.py`)**: `parse_csv_snapshot` now verifies `hashlib.sha256(snapshot.raw_bytes).hexdigest() == snapshot.sha256` (`snapshot_sha256_mismatch`), preventing forged digests in manually constructed `SourceSnapshot` instances.
- **P7 (`model.py`)**: `Record.__post_init__` and `Table.__post_init__` now defensively convert mutable sequences (`cells`, `headers`, `rows`, `line_terminators`, `case_fold_header_collisions`) to immutable tuples, eliminating all remaining public-constructor aliasing.
- **P8 (`csv_reader.py`)**: `_scan_grammar` now rejects unpaired UTF-16 surrogate code points (`U+D800`–`U+DFFF`) passed directly via `DecodedText` (`invalid_unicode_surrogate`).
- **P15 (`contract.py`)**: `parse_contract_bytes` now enforces `len(columns) <= limits.max_columns` (`column_limit_exceeded`) and `len(col_name) <= limits.max_field_chars` (`field_length_limit_exceeded`).

### Added
- `tests/unit/test_m1_r04_hardening.py` and `docs/M1-remediation-r04.md`.

### Preserved
- All 99 original Phase 0 non-manifest files (`PHASE0_SHA256SUMS`), all prior r02/r03 test files, and all prior archives (`v0.1`, `r02`, `r03`) preserved byte-for-byte.

## [0.1.0.dev3] - 2026-12-19 (M1 Foundation Revision 03 — Targeted Remediation)
- Closed `DP-M1-007` and `DP-M1-008`; integrated `test_independent_probes.py` (seed `417628`).

## [0.1.0.dev2] - 2026-12-19 (M1 Foundation Revision 02 — Remediation)
- Closed `DP-M1-001` through `DP-M1-004`, mitigated `DP-M1-005`, addressed `DP-M1-006`, and implemented `A-07`/`A-08`.

## [0.1.0.dev1] - 2026-12-19 (M1 Foundation — Initial)
- Initial M1 foundation (`model.py`, `limits.py`, `source.py`, `decoding.py`, `csv_reader.py`, `contract.py`).
