# One million seeded synthetic property cases — 2026-12-29

The exact development source revision `fe03849608a315f1dd689d92edcf6b792a54d3e9b012a02420f41023d6331b2c` was exercised with a deterministic seed (20261229) under CPython 3.12.16 on Linux.

| Case group | Executed | Result |
|---|---:|---|
| Numeric pairs, independent integer-rational oracle and bounded ASCII grammar | 700,000 | 0 failures |
| Independently labelled risk cells | 200,000 | 0 failures |
| Valid CSV tables (four delimiters, five encoding/BOM variants, three line terminators), original arrays and independently counted physical spans | 60,000 | 0 failures |
| Malformed CSV tables, expected incomplete code | 20,000 | 0 failures |
| Keyed comparisons (mutations, schema, allowed decimal representation, order, empty/duplicate keys, redaction and detail count) and schema scans | 20,000 | 0 failures |
| **Total** | **1,000,000** | **0 failures** |

The script is `scripts/simulate_properties.py`; run from a source checkout using CPython 3.12.16:

```sh
PYTHONPATH=src python scripts/simulate_properties.py --source-revision fe03849608a315f1dd689d92edcf6b792a54d3e9b012a02420f41023d6331b2c
```

Source code for all 15 runtime modules was fetched at that exact revision and its Git SHA-256 blob IDs were independently verified. The cloud environment was read-only: the module contents were imported directly in memory, without altering source or using production CSV files. The full run exited 0 in 300.660 seconds; deterministic case stream SHA-256 was `5fa86632abfca08a9374e426f949e318f4090f74a301709d7e8b543a482e214d`. The script content SHA-256 and actual result are in [the recorded JSON](../evidence/M4-million-properties-2026-12-29.json). An initial 10,000-case smoke also passed.

This is one million generated property cases, not one million full-process or physical spreadsheet executions, not a proof that every input is correct and not independent human usability or market validation. Direct file I/O and CLI process integration are not part of this run; those paths are covered separately by standard CI. Original Phase 0 files and runtime behavior are unchanged.
