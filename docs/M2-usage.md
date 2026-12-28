# DataPreserve M2 development checkpoint (0.1.0.dev5)

Runnable local CSV-only preflight and preservation checks. The original Phase 0
README and design documents are historical handoff artifacts preserved unchanged.
This checkpoint is **not a released product**.

Python 3.11+ (only Python 3.12 Linux independently exercised at this stage).
Runtime dependencies: Python standard library only.

```sh
python -m pip install --no-deps --no-build-isolation .
datapreserve scan fixtures/S02_zero.csv
datapreserve compare fixtures/C01_zero.csv fixtures/C01_zero.after.csv --key id
datapreserve compare fixtures/C11_decimal.csv fixtures/C11_decimal.after.csv --key id --contract fixtures/decimal.json --format json
datapreserve compare fixtures/C03_quote.csv fixtures/C03_quote.after.csv --match position
```

Install requires an existing setuptools >=68 backend. From source set
PYTHONPATH=src and use python -m datapreserve. For nondefault interpretation use
--encoding or --delimiter comma/semicolon/tab/pipe; compare uses file-specific
--before-encoding, --after-encoding, --before-delimiter, --after-delimiter.
See the unchanged docs/02-specification.md for exact supported encodings/limits.
Repeat --key for composite keys. No inferred keys, fuzzy identity or automatic
repair. Comparison is not a preflight scan; scan separately. Byte equality,
ordered table equality and contract satisfaction are independent outcomes.

Reports are redacted by default. --show-values includes escaped displays capped
at 160 source characters and a truncation flag. Treat disclosed values and
fingerprints as sensitive, not anonymized. --output exclusively creates a new
local destination; existing files are refused. Do not shell-redirect output to
a source, since the shell can truncate it before the program starts. Failed writes
return an error; do not rely on partial report files. No URL/remote integrations,
spreadsheet execution, XLSX, or stdin.

Exit codes 0 (no risk/schema findings or contract satisfied), 1 (findings or
contract violated), 2 (incomplete input/configuration/usage), 3 (operational
failure), 130 (cancellation). A completed result with violations is not a
positive preservation result. Information-only observations can coexist with 0.

## API and decisions

```python
from datapreserve import CompareOptions, ScanOptions, scan_file, compare_files
from datapreserve.report import to_json
print(to_json(scan_file("original.csv", ScanOptions())))
print(to_json(compare_files("original.csv","exported.csv",CompareOptions(keys=("record_id",)))))
```

Use immutable FileOptions and contract loaded via load_contract_file or
parse_contract_bytes. Values are available in memory to API callers; callers
must handle sensitive data. Pure compare_tables reports byte equality unknown
unless supplied an actual read-byte comparison. compare_files compares raw
snapshots exactly. Default policy fingerprint corresponds to UTF-8
`{"version":1}`; explicit policy fingerprints original bytes.

- Empty numeric cells violate the declared numeric grammar even when required
  is false. Required is separately exact-nonempty; no silent trimming.
- Case-fold header collisions are scan warnings, compare warnings without
  independent policy violation. Mixed record terminators are informational.
- Pair primary coordinates describe before; after_* fields identify matched
  exported coordinates; reports are 1-based. No byte offsets or quote lexemes.
- Date/exponent/cause patterns are narrow textual heuristics, not provenance or
  calendar inference. Exponent shape change means exactly one side is exponent
  shaped; other changes still yield CELL_CHANGED. Causes are suspected.
- Common relative key/column sequences determine order differences; positional
  matching makes no record identity claim across insertion/reordering.
- Canonical finding detail order before/after/pair, record, column, code, with
  null positions first. Bounded detail count does not truncate analysis totals.

## Checkpoint verification

PYTHONPATH=src python -m unittest discover -s tests -t . -v

The checkpoint was reconstructed after an execution host rollback using the
verified original input and the preceding implementation design. Tests in
evidence/M2-native.log are newly rerun against this reconstructed checkpoint.
The earlier independent candidate results do not certify these reconstituted
bytes until independently rerun. Unchanged Phase 0 checks are in
evidence/phase0-integrity.log. M3 performance, packaging, wider property/coverage
and platform verification; M4 human usability; and owner release/license
approval remain mandatory. No remote publication or license grant.
