# DataPreserve — M1 Revision 03 Remediation & Evidence Report

Date: 2026-12-19 | Status: **M1 Revision 03 complete; M2 and publication remain unauthorized; awaiting independent ChatGPT re-review**

## Preserved Baselines
- Phase 0 non-manifest files: **99/99** byte-identical (`PHASE0_SHA256SUMS` exit `0`).
- Prior r02 test files (`test_m1_foundation.py`, `test_m1_r02_remediation.py`, `test_csv_properties.py`): byte-identical.
- Prior archives untouched:
  - `DataPreserve_M1_Foundation_v0.1.zip`: `8f1c89e1c3f5ec4ac3d5829a28d4eccc09870955b869f0e24e765aaba7cb0b49` (73,206 bytes)
  - `DataPreserve_M1_Foundation_r02.zip`: `d4c952c17ea6e5a3889f7de5d414d73df8d0f1bc061aa6af2d1296b9dc990f80` (83,316 bytes)

## Targeted Remediations

| Finding | Affected Files | Before (r02 Reproduced) | After (r03 Verified) | Regression Tests |
|---|---|---|---|---|
| **DP-M1-007** (P2) | `src/datapreserve/csv_reader.py`, `docs/M1-security-boundaries.md` | `independent_probes.py`: `test_snapshot_respects_smaller_budget` & `test_text_respects_smaller_budget` FAILED (returned `Table` with `byte_count=19` under `max_file_bytes=8`) | `parse_csv_snapshot` verifies `byte_count == len(raw_bytes)` and `len(raw_bytes) <= limits.max_file_bytes` before decoding; `parse_csv_text` validates non-negative `int` `byte_count <= limits.max_file_bytes` with documented caller-metadata trust scope | `TestDPM1007ExportedApiByteBudgets` + `IndependentReview` |
| **DP-M1-008** (P2) | `src/datapreserve/source.py`, `docs/M1-security-boundaries.md` | `independent_probes.py`: `test_unc_mixed_slashes_lexical_only` FAILED on `/\server/share/x` and `\/server/share/x` | `_validate_local_path` normalizes only the 2-char prefix (`raw[:2].replace("\\", "/") == "//"`), rejecting `\\`, `//`, `/\`, `\/` without mutating local paths | `TestDPM1008UncLexicalPrefixClassification` + `IndependentReview` |

## Verification Summary (Linux, Python 3.11.2)
- Independent probes on untouched r02: `Ran 5 tests in 0.469s — FAILED (failures=4)` (exit `1`).
- Full r03 suite (3x clean-room runs with `PYTHONHASHSEED=1`, `42`, `20261219`): all `38` tests PASS (`0` failed, `0` skipped), including:
  - `1,050` valid + `1,050` malformed cases (`VALID_SEED=20261219`, `MALFORMED_SEED=20261220`)
  - `3,500` valid + `2,000` malformed independent probe cases (`seed=417628`)
  - Exact/below/above byte caps for multibyte UTF-8 & UTF-16 LE BOM, all 4 UNC lexical prefix forms, and zero `csv.field_size_limit()` mutation.
- Offline wheel build (`pip wheel --no-build-isolation --no-deps --no-index`) + isolated venv install + smoke test verified (exact wheel SHA-256 reported in handoff summary).

## Unavailable Tools & Residual Risks
- Unavailable in offline Linux sandbox: Windows, macOS, Python `3.12`–`3.14`, `pytest`, `coverage.py` (branch coverage not measured), `ruff`, `mypy`.
- UNC rejection tests are lexical-only on Linux; Windows reparse points, junctions, parent-directory symlinks, mapped drives, and mounted network filesystems remain outside portable physical-locality guarantees.
- Same-agent verification does not replace ChatGPT's independent re-review or owner approval.
