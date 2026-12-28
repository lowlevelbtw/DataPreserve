# M1 Specification Clarifications (Revision 02)

Date: 2026-12-19 | Status: Proposed reviewer decisions implemented in M1 r02; original Phase 0 docs preserved byte-for-byte.

| ID | Topic | Adopted M1 r02 Behavior | Notes |
|---|---|---|---|
| A-01 | Windows-1252 with BOM-like prefixes | Reject recognized UTF-8, UTF-16 LE/BE, and UTF-32 BOM prefixes under explicit `windows-1252` (`encoding_bom_conflict`). | Fails closed instead of silently decoding a BOM as header text. |
| A-02 | Explicit bare `utf-16` | Reject bare `utf-16` (`ambiguous_utf16_encoding`). | Callers must pass explicit `utf-16-le`/`utf-16-be` or omit encoding for BOM detection. |
| A-03 | Record character budget | Count raw decoded record characters (including delimiters and quoting), excluding the terminating record separator (`CR`/`LF`/`CRLF`). | Enforced before `csv.reader` allocation. |
| A-04 | Alternate delimiter confirmation | Trigger only on `;`, `\t`, and `|` inside an unquoted single-column header when `delimiter_explicit=False`. | Spaces remain ordinary data. |
| A-05 | Bare `.5` and `1.` decimals | Reject bare leading/trailing decimal points; require digits on both sides (`[+-]?[0-9]+(?:\.[0-9]+)?`) with `fullmatch()` (`DP-M1-001`). | Zero whitespace or non-ASCII digits accepted. |
| A-06 | Contract JSON depth cap | Default `Limits.max_contract_depth = 16`. | Enforced in O(n) before `json.loads`. |
| A-07 | Column `length` & contradictory policy | `length` applies to all declared column types and counts exact decoded Unicode code points; `0` is permitted; `required=true` combined with `length=0` is rejected (`contradictory_required_zero_length`), subject to owner approval. | Explicit JSON `null` for `length` is rejected (`DP-M1-002`). |
| A-08 | Global `csv.field_size_limit()` | Never mutate the process-wide `csv.field_size_limit()`. Validate at `Limits.__post_init__` AND at `parse_csv_text` entry (`process_field_size_limit_exceeded`). | Regression-tested when an external caller lowers the global limit after `Limits` construction. |
| DP-M1-003 | Contract column names | Reject unpaired UTF-16 surrogates (`U+D800`–`U+DFFF`) and NUL (`U+0000`) in contract column names (`invalid_column_name`). | Valid Unicode (including supplementary plane and NFC/NFD) preserved without normalization. |
