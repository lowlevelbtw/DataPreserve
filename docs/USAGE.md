# DataPreserve

Local, standard-library-only CSV integrity verifier. Scan one CSV for common
preservation risks and compare two separately exported CSV files under an
explicit contract. DataPreserve does not repair data, run spreadsheets, infer
provenance, or guarantee semantic correctness.

## Run from source

Python 3.11+ is required. The [dev10 runtime CI run](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52295764622) passed all nine jobs, including native Linux, Windows and macOS tests. [Dev11 package and platform CI](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52299996376) passed all ten jobs. Dev12 added redacted invalid header and key locations; dev13 fixes unusable stdout stream exit handling. Consult the current CI run for verification.

For a source checkout, open a terminal in the repository root (the folder
containing `src` and `fixtures`). Configure the current terminal session:

- Linux/macOS shell: `export PYTHONPATH=src`
- Windows PowerShell: `$env:PYTHONPATH="src"`

Then run `python -m datapreserve --help`. No installation is needed.
For all commands below, replace `datapreserve` with `python -m datapreserve`
when running from source. The following wheel-install instructions are optional.

## Optional wheel installation

Install the local wheel into a fresh virtual environment. Installing a wheel
needs only Python and pip, not a compiler, build backend, or network. On Linux
(Linux tested for this workflow):

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps /path/to/datapreserve-0.1.0.dev13-py3-none-any.whl
datapreserve --help
```

A source build is different: a fresh Python environment may lack the build
backend. Use a local wheelhouse with verified compatible setuptools >=77.0.1 and
wheel. Install those build tools with pip's --no-index --find-links option
before offline source builds. If unavailable, use the already-built wheel.
The example fixture files are in the source distribution, not the runtime
wheel.

### Uninstall

For the optional wheel installed in your activated virtual environment, run
`python -m pip uninstall datapreserve`. This removes the installed package,
not your data, original CSVs or reports. A source-only checkout needs no
uninstall operation; removing or clearing the session's PYTHONPATH setting ends
source access. Do not delete your own CSVs or reports when removing a checkout.

### Compatibility and versioning

This preview targets Python 3.11–3.14 (Linux matrix for all four; Windows and
macOS with Python 3.12). The CSV interpretation, contract version 1, JSON
report version 1 and exit status semantics are documented here and in the
historical specification. Development preview versions are not a stable API:
pin exact versions when relying on results, check the changelog before an
upgrade, and re-run a synthetic control fixture. Unsupported versions,
unreviewed operating systems, network filesystems and spreadsheet applications
are not certified. Future changes to parsing, schema or report semantics require
a documented compatibility decision and regression tests; no fixed support
lifetime is promised.

## Textual risk and difference hints

Dev10 adds full slash/hyphen date-like spellings, such as `03/04/2025`,
`31-12-25` and `2025/12/31`, to the existing narrow warning patterns. These
are textual risk hints, not calendar validation, date inference or coercion.
If both changed strings are exponent-shaped (for example `1E5` and
`1.00E+05`), compare reports `SCI_NOTATION_TEXT_CHANGED`. This does not
assert numeric equality or the cause of the difference. The original
`SCI_NOTATION_SHAPE_CHANGED` still means exactly one side is exponent-shaped.
Exact-string comparison, findings and contract decisions are unchanged.

## Practice: before → export → compare

Create a local original.csv (synthetic data only):

```csv
record_id,postal_code,amount
a1,001234,1.2300
```

Run `datapreserve scan original.csv`. Expected exit 1 with SCAN_LEADING_ZERO;
a risk pattern is not proof of damage. Preserve the original before working
in any spreadsheet. Import identifiers as text if they must retain zeros.

To simulate an export without assuming any specific spreadsheet behavior,
create a separate exported.csv:

```csv
record_id,postal_code,amount
a1,1234,1.23
```

Run `datapreserve compare original.csv exported.csv --key record_id`.
Expected exit 1: both matched cell strings changed. The report's
analysis-complete flag is yes, but contract satisfaction is no. If the
key does not exist or CSV is invalid, analysis is incomplete, the comparison
is not assessed, and exit 2 means no conclusion was reached.

Save this local contract as contract.json:

```json
{
  "version": 1,
  "columns": {
    "postal_code": {"type": "text", "required": true, "length": 6},
    "amount": {"type": "decimal", "comparison": "decimal-equivalent"}
  }
}
```

Run `datapreserve compare original.csv exported.csv --key record_id --contract contract.json`.
The decimal representation change is allowed but the postal-code
difference and length violation are not: expected exit 1.
Now restore only the exported postal-code string to 001234 and repeat the
comparison, leaving exported amount at 1.23. Expected exit 0: contract
satisfied, but byte and ordered table equality are both no. This demonstrates
hand-authored synthetic CSV, not verified spreadsheet behavior or a volunteer
usability study.

## Inputs and reports

Repeat --key for exact composite keys, or explicitly use --match position
instead. Invalid or duplicate headers identify the offending column; empty
keys identify the first empty component in declared key order; duplicate keys
identify the later record that repeats an earlier key (no single column
asserted). Physical line spans refer to the full record, including multiline
fields, not cell-level character offsets. A missing key column has no invented
location. These input errors remain incomplete (exit 2), with raw values omitted.
Positional matching pairs row numbers, not identities across insertion
or reordering. Default delimiter is comma; supported names comma, semicolon,
tab, pipe. UTF-8 with recognized BOM detection; explicit Windows-1252 and
UTF-16 LE/BE. Scan uses --encoding and --delimiter; compare has
--before-encoding, --after-encoding, --before-delimiter, --after-delimiter.
If a single-column header looks like another delimiter, analysis is incomplete:
retry e.g. `datapreserve scan exported.csv --delimiter semicolon` for a known
semicolon export or explicitly confirm --delimiter comma. Check the report's
actual interpretation; the tool does not infer a universal correct choice.

Use --format json for deterministic machine processing. --output report.json
exclusively creates a new local destination; existing files are refused.
Never redirect a shell output to a source path because the shell can truncate
it before execution. Do not use partial reports after failed writes.

Reports omit raw paths, headers, keys and values by default. --show-values
includes escaped and truncated diagnostic displays; content may still be
sensitive. Fingerprints are not anonymous or authenticating. Keep reports local
until reviewed. Compare does not include all scan risk patterns; scan separately.

Exit codes: 0 no risk/schema findings or contract satisfied; 1 findings or
contract violated; 2 incomplete input/configuration/usage; 3 operational
failure; 130 cancellation. A complete analysis can still report violations.
Informational observations may coexist with exit 0.

Contract comparison uses exact strings and row/column order unless explicitly
allowed. Numeric schemas use bounded ASCII grammar, no locale/date inference
or coercion; decimal-equivalent policy cannot target a key. Missing declared
columns and length/type/required violations are checked independently on both
inputs. See preserved specification and M2 usage notes for exact details.

## Boundaries

CSV only, local files only, no URL integrations, XLSX, stdin, repair,
spreadsheet formula evaluation or provenance guarantee. Default limits:
16 MiB per file, 100,000 data rows, 256 columns, 1 million cells including
header, 65,536 code points per field, 1,048,576 per record, 64 KiB contract,
1,000 detailed findings with exact aggregate counts. Unsupported shapes/limits
yield incomplete, never a positive result.

The owner approved MIT licensing for the public development source (see the
root LICENSE). Package registration and release remain separate decisions. The
historical Phase 0 README and requirements are preserved unchanged; this guide
describes the actual executable product.
