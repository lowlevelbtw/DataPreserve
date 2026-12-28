# Architecture and ADRs
## Alternatives
Python stdlib: lowest dependency footprint, exact strings/Decimal, argparse, fast prototype; native CSV reader permissive on some malformed inputs; desktop GUI packaging later. TypeScript browser-first: convenient for nontechnical users; JS numeric coercion and duplicated CLI/browser distribution risks; good future option only after shared conformance fixtures. Rust: strong bounded parsing and standalone binaries; higher initial engineering and packaging cost. Adopt Python 3.11–3.14 initially (verify supported versions at release), standard-library-only runtime, wheel + sdist; no pandas. One core implementation, no GUI initially. Optional local Tkinter UI after core and usability gates; Tk availability and distribution must be tested; do not imply GUI included. Avoid desktop/browser engine duplication unless portability justifies it.

## Proposed module boundaries
```
src/datapreserve/
  __init__.py       # version, public typed API
  model.py          # immutable tables, records, findings and result types
  limits.py         # validated budgets; no mutable process global state
  source.py         # safe regular-file input, bounded read, hash, metadata
  decoding.py       # BOM handling and strict codecs
  csv_reader.py     # quote grammar guard; stdlib reader with newline=''
  contract.py       # validated JSON policy and bounded type checks
  scan.py           # pure, bounded hazard functions
  compare.py        # position/exact key indexing, shape/order and cell diff
  classify.py       # nonauthoritative cause tags
  report.py         # deterministic redacted result presentation
  cli.py            # parse args, safe output, exit mapping
  __main__.py
```
Public `scan_file(path, options) -> ScanResult` and `compare_files(before, after, options) -> CompareResult`; immutable configuration dataclasses; no global config, no network, no arbitrary execution. API data remains in memory; caller responsible for its handling. Exception categories map to incomplete or internal error; never include user data in default diagnostic. No packaging implementation is supplied yet.

Read bounded snapshot once from regular file; record initial/final fstat and compare size/mtime/identity where available, fail if changed or short read; compare exact snapshot, not claim file stayed unchanged after read or against hostile concurrent manipulation. Open file read-only, no file writes; reject directories, devices and FIFO before reading and revalidate descriptor; race-resistant open strategies per platform, no attacker-controlled filesystem guarantee until tested. No symlink input by default (reject where supported); document platform limitations. Limits enforce actual bytes read not just metadata. Two files max 16 MiB each, 100k data records, 256 columns, 1 million cells per file, 64 Ki Unicode code points per field, 1 Mi code points per record, 64 KiB JSON config, 1000 detail findings. Limits include headers as cells and field/record lengths; physical terminators excluded from record length. Stop with incomplete at first exceeded limit. Limit rows before allocations grow, guard grammar scan before CSV reader allocates large row; bound errors. Avoid repeated concatenation, quadratic scans or exponential numeric expansion. Strict parsing guard states FIELD_START, UNQUOTED, QUOTED, AFTER_QUOTE; escaped double quotes handled in quoted state; CRLF recognized as one physical newline; use csv.reader as authoritative cell decoder with strict=True; guard/reader disagreement = incomplete. Track spans with guard or reader line_num (cross-check); no global csv.field_size_limit change. Test on all supported Python versions.

Complexity: expected O(bytes + cells) time and O(decoded cells + input bytes) memory in bounded prototype; key indexing O(rows) expected; document hash table worst-case, no unbounded allocation claim. No spill files or SQLite in initial release. Future large-file path may use streaming scan and externally sorted/keyed bounded storage; avoid plaintext temp files by default, require explicit consent if added. No benchmark claims before measurement.

## Independently verified parser probes
Local Python stdlib `csv.reader(io.StringIO(text,newline=''), strict=True)` accepted `1,a"b` as literal despite strict=True, rejected `1,"a"b` and unterminated quote, preserved embedded CRLF, and parsed both empty field forms to identical empty strings. This is a narrow observed runtime behavior, not cross-version verification. The guard is justified; exact quote lexemes are not part of MVP cell equality.

## XLSX gate
Only after CSV v0.1 is released and user demand validated. Read-only XLSX adapter with bounded ZIP inflation, entry count and path handling, XML security review, shared strings, inline strings, formulas vs caches, native number/date types, 1900/1904 date epochs, sheet mapping and unsupported feature reporting. Never calculate formulas, load external links, macros or embedded objects; no claim to preserve workbook formatting or semantics via CSV. Separate specification and threat review required.
