# DataPreserve M1 Foundation — Verification Evidence

Date: 2026-12-19 | Status: **M1 Foundation complete; NOT release-ready; awaiting independent ChatGPT review**

## Environment
- OS: Linux (isolated container sandbox)
- Python: `Python 3.11.2`
- Runtime third-party dependencies: `0` (standard library only)
- Test runner: Python stdlib `unittest` + stdlib `trace` (no `pytest`/`coverage.py` installed in offline sandbox)
- Repository / Package publication: None (local isolated directory only)

## Exact Commands & Actual Outcomes

### 1. Phase 0 Handoff Integrity Check
Command:
```bash
sha256sum -c PHASE0_SHA256SUMS
```
- Exit code: `0`
- Result: All 97 Phase 0 files (`README.md`, `docs/01..06`, `fixtures/*`, `prompts/GEMINI.md`) verified `OK` (byte-identical).

### 2. Full M1 Unit & Property Test Suite
Command:
```bash
PYTHONPATH=src python3 -m unittest discover -s tests -t . -v
```
- Exit code: `0`
- Result: `Ran 22 tests in 0.123s — OK`
- Passed: `22` | Failed: `0` | Skipped: `0`
- Property test breakdown (deterministic seeds):
  - `VALID_SEED = 20261219`: `1,050` valid CSV tables (all 4 delimiters, `LF`/`CRLF`/`CR`, quoted/escaped quotes, embedded newlines, Unicode, empty cells, 1-col quoted empty rows) — 100% exact round-trip & physical line span match.
  - `MALFORMED_SEED = 20261220`: `1,050` malformed/mutated CSV inputs (bare quotes, unclosed quotes, trailing chars after quote, ragged rows, physically blank lines, NUL bytes, invalid UTF-8 bytes) — 100% fail-closed (`IncompleteError`).

### 3. Clean-Import Statement Coverage (Stdlib `trace`)
Command:
```bash
PYTHONPATH=src python3 - << 'EOF'
# trace.Trace(count=True, trace=False) over clean-import unittest discover
EOF
```
- Exit code: `0`
- Measured statement coverage across `src/datapreserve/`:
  - `__init__.py`: `2/2` (`100.0%`)
  - `contract.py`: `107/109` (`98.2%`)
  - `csv_reader.py`: `207/232` (`89.2%`)
  - `decoding.py`: `56/57` (`98.2%`)
  - `limits.py`: `21/21` (`100.0%`)
  - `model.py`: `54/54` (`100.0%`)
  - `source.py`: `59/71` (`83.1%`)
  - **Total**: `506/546` (**`92.7%`**)

## Residual Risks & Limitations (M1)
1. **Single-platform testing only**: Tested on Linux with Python `3.11.2`. Windows (`O_NOFOLLOW`/`islink`/path semantics), macOS, and Python `3.12`–`3.14` are not yet verified.
2. **Branch coverage not measured**: Only statement coverage via stdlib `trace` (`92.7%`) was measured because `coverage.py` is not installed in the offline sandbox; `>=85%` branch coverage remains to be measured in CI/M3.
3. **Unresolved ambiguities (`docs/M1-ambiguities.md`)**: 8 specification ambiguities (`A-01`–`A-08`) have proposed resolutions implemented and require independent reviewer sign-off before M2.
4. **No independent second-party review yet**: Same-agent self-review does not substitute for ChatGPT's independent technical review of this archive.
5. **M2+ not implemented**: Preflight risk rules (`scan.py`), exact comparison (`compare.py`), cause classification (`classify.py`), reporting (`report.py`), and CLI (`cli.py`) are intentionally deferred until M1 is accepted.
