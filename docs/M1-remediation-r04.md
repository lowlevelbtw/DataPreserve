# DataPreserve — M1 Revision 04 Adversarial Self-Audit & Hardening

Date: 2026-12-23 | Status: **M1 Revision 04 complete; M2 and publication remain unauthorized; awaiting independent ChatGPT review**

## Five Remaining Holes Found & Closed in Self-Audit of r03

| Probe | Affected File | Defect Reproduced on r03 | Fix in r04 | Regression Test |
|---|---|---|---|---|
| **P1** | `src/datapreserve/csv_reader.py` | `parse_csv_text` accepted 404-char text with forged `byte_count=1` and `sha256="not-a-sha"` under `max_file_bytes=10` | Reject `byte_count < len(text)` (or `< 2 * len(text)` for UTF-16) (`inconsistent_byte_count`) and non-64-hex `sha256` (`invalid_sha256`) | `test_parse_csv_text_rejects_impossible_byte_count_and_invalid_sha256` |
| **P2** | `src/datapreserve/csv_reader.py` | `parse_csv_snapshot` accepted manually constructed `SourceSnapshot` with forged `sha256` | Verify `hashlib.sha256(snapshot.raw_bytes).hexdigest() == snapshot.sha256` (`snapshot_sha256_mismatch`) | `test_parse_csv_snapshot_verifies_sha256_integrity` |
| **P7** | `src/datapreserve/model.py` | `Record` and `Table` public constructors allowed mutable `list` aliasing | Defensively copy sequence fields to `tuple` in `Record.__post_init__` and `Table.__post_init__` | `test_record_and_table_defensively_copy_mutable_sequences` |
| **P8** | `src/datapreserve/csv_reader.py` | `parse_csv_text` accepted unpaired UTF-16 surrogates (`\ud800`) injected via `DecodedText` | Reject `0xD800 <= ord(ch) <= 0xDFFF` in `_scan_grammar` (`invalid_unicode_surrogate`) | `test_parse_csv_text_rejects_unpaired_surrogates` |
| **P15** | `src/datapreserve/contract.py` | `parse_contract_bytes` accepted 300 columns under `limits.max_columns=5` and unbounded column-name lengths | Enforce `len(columns) <= limits.max_columns` (`column_limit_exceeded`) and `len(col_name) <= limits.max_field_chars` (`field_length_limit_exceeded`) | `test_contract_enforces_max_columns_and_column_name_length` |

## Preserved Baselines
- All 99 original Phase 0 files (`PHASE0_SHA256SUMS` exit `0`), all prior r02/r03 test files, and all prior archives (`v0.1`, `r02`, `r03`) remain byte-identical.
