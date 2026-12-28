# DataPreserve — M1 Revision 02 Remediation & Evidence Report

Date: 2026-12-19 | Status: **M1 Revision 02 complete; M2 remains unauthorized; awaiting independent ChatGPT review**

## Baseline Preserved
- Authoritative v0.1 baseline archive: `DataPreserve_M1_Foundation_v0.1.zip` (73,206 bytes, 117 entries, SHA-256 `8f1c89e1c3f5ec4ac3d5829a28d4eccc09870955b869f0e24e765aaba7cb0b49`) — untouched.
- Original Phase 0 files: **99/99** non-manifest files in `PHASE0_SHA256SUMS` preserved byte-for-byte (correcting the v0.1 report's 97 count typo).

## Finding-to-Remediation Matrix

| Finding | Severity | Affected Files | Before (v0.1 Reproduced) | After (r02 Verified) | Regression Test |
|---|---|---|---|---|---|
| DP-M1-001 | P1 | `src/datapreserve/contract.py` | `is_valid_bounded_integer("1\n") == True`, `is_valid_bounded_decimal("1.5\n") == True`, `decimals_equivalent("1\n", "1") == True` | All `False`; `parse_bounded_decimal` raises `ContractError` (`.fullmatch` + `re.ASCII`) | `TestDPM1001NumericGrammar` |
| DP-M1-002 | P2 | `src/datapreserve/contract.py` | `{"columns":{"a":{"type":"text","length":null}}}` accepted with `length=None` | Rejected with `ContractError("invalid_column_length")`; all optional fields reject explicit `null` | `TestDPM1002ExplicitNullFields` |
| DP-M1-003 | P2 | `src/datapreserve/contract.py` | `{"columns":{"\ud800":{"type":"text"}}}` accepted | Rejected with `ContractError("invalid_column_name")`; valid Unicode/supplementary/NFC/NFD preserved | `TestDPM1003UnicodeColumnNames` |
| DP-M1-004 | P2 | `src/datapreserve/model.py` | `Contract(1, MappingProxyType(backing), ...)` mutated when `backing` changed | Always defensively copies via `MappingProxyType(dict(self.columns))`; mutation blocked | `TestDPM1004ContractImmutability` |
| DP-M1-005 | P2 | `src/datapreserve/model.py`, `src/datapreserve/source.py`, `docs/M1-security-boundaries.md` | `FileStatSignature` lacked `ctime_ns`; boundaries undocumented | Added `ctime_ns` check; tested same-size overwrite + restored `mtime` across kernel tick; documented coarse-tick & non-authenticity boundaries | `TestDPM1005And006SourceMutationsAndPaths` |
| DP-M1-006 | P2 | `src/datapreserve/source.py`, `docs/M1-security-boundaries.md` | UNC paths not explicitly rejected; OS boundaries undocumented | Rejects `\\server\share` & `//server/share` (`unsupported_network_path`); documented POSIX vs. unverified Windows/macOS boundaries | `TestDPM1005And006SourceMutationsAndPaths` |
| A-07 | Clarification | `src/datapreserve/contract.py` | `required=true` + `length=0` accepted | Rejected with `ContractError("contradictory_required_zero_length")` | `TestA07AndA08Clarifications` |
| A-08 | Clarification | `src/datapreserve/csv_reader.py` | Only checked `csv.field_size_limit()` in `Limits.__post_init__` | Re-checked at `parse_csv_text` entry without mutating global limit (`process_field_size_limit_exceeded`) | `TestA07AndA08Clarifications` |

## Actual Commands, Environment & Verification Results
- **Environment**: Linux container sandbox, `Python 3.11.2`, zero runtime third-party dependencies (`setuptools>=68` build-time only).
- **Unavailable environments / tools**: Windows, macOS, Python `3.12`–`3.14`, `pytest`, `coverage.py` (branch coverage not measured), `ruff`, `mypy`.
- **3x Full Suite Runs (`PYTHONHASHSEED=1`, `42`, `20261219`)**:
  - Command: `PYTHONHASHSEED=<seed> PYTHONPATH=src python3 -m unittest discover -s tests -t .`
  - Exit codes: `0`, `0`, `0`
  - Counts: `30/30` passed (`0` failed, `0` skipped) in `0.144s`, `0.141s`, `0.141s` (includes `1,050` valid + `1,050` malformed seeded property cases).
- **Clean-Import Statement Coverage (stdlib `trace`)**:
  - `__init__.py`: `2/2` (`100.0%`)
  - `contract.py`: `114/114` (`100.0%`)
  - `csv_reader.py`: `209/234` (`89.3%`)
  - `decoding.py`: `56/57` (`98.2%`)
  - `limits.py`: `21/21` (`100.0%`)
  - `model.py`: `54/54` (`100.0%`)
  - `source.py`: `61/73` (`83.6%`)
  - **Total**: `517/555` (**`93.2%`**)

## Residual Risks
1. **Branch coverage & multi-OS matrix pending**: Windows/macOS, Python `3.12`–`3.14`, and branch coverage (`>=85%` target) remain unverified in this offline Linux sandbox.
2. **Coarse filesystem timer tick (`DP-M1-005`)**: Experimentally observed on Linux that a same-size overwrite + `os.utime` occurring within the same ~4ms kernel timer tick as file creation does not advance `st_ctime_ns`; documented as a best-effort limitation.
3. **Independent review pending**: Same-agent verification does not replace ChatGPT's independent audit or owner sign-off.
