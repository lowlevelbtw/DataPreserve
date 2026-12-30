<p align="center">
  <img src="../assets/wordmark.svg" alt="DataPreserve" width="350">
</p>

<p align="center">Catch silent changes in CSV files before and after spreadsheet editing.</p>

<p align="center">
  <a href="https://github.com/lowlevelbtw/DataPreserve/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/lowlevelbtw/DataPreserve/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="../LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-466995"></a>
</p>

<p align="center">
  <a href="#try-it">Quick start</a> ·
  <a href="#what-happened-in-a-real-spreadsheet-test">Spreadsheet test</a> ·
  <a href="../docs/USAGE.md">Documentation</a>
</p>

## Find what changed

Compare the original CSV with a separate export. DataPreserve reports exact
changes to cell strings, records, columns and order.

| Before | After | Finding |
| --- | --- | --- |
| `001234` | `1234` | Leading zeros lost |
| `1.2300` | `1.23` | Text changed; decimal equivalence can allow it |
| `1E5` | `1.00E+05` | Exponent-shaped text changed |

Scan a file for common risk patterns before import, then compare by explicit
keys or row position. The examples above are illustrative, not a claim about
every spreadsheet application.

## Try it

Download the source checkout (GitHub **Code → Download ZIP**, or clone it).
Extract the ZIP if needed, and open a terminal in the repository root
(the folder containing `src` and `fixtures`). Python 3.11+ is required; no
package installation is needed for this source-only quickstart.

First configure your shell for this session:

- Linux/macOS shell: `export PYTHONPATH=src`
- Windows PowerShell: `$env:PYTHONPATH="src"`

Then try these commands with the bundled synthetic CSV examples:

```text
python -m datapreserve --help
python -m datapreserve scan fixtures/S02_zero.csv
python -m datapreserve compare fixtures/C01_zero.csv fixtures/C01_zero.after.csv --key id
python -m datapreserve compare fixtures/C01_zero.csv fixtures/C01_zero.csv --key id --format json
```

The scan reports a leading-zero risk (exit 1). The first comparison identifies
a changed cell (exit 1); the second confirms an unchanged file (exit 0). These
examples are synthetic and do not reproduce actual spreadsheet behavior.

For a complete walkthrough, optional wheel installation, report controls,
privacy, exit codes and limits, see [usage](../docs/USAGE.md).

Comparison uses explicitly declared keys or positions, never guessed row
identities. Exit 0 means the selected contract was satisfied (or no scan risks
were found); 1 means findings/violations; 2 means incomplete; 3 operational
failure. A positive result is not proof of semantic correctness or provenance.

Reports omit source paths, headers, keys and values by default. Coordinates
identify records and physical lines when parsing can establish them reliably.
Never send personal or proprietary CSVs in support requests.

## What happened in a real spreadsheet test

The [hosted Calc diagnostic](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52295764567) used LibreOffice Calc 7.3.7.2 on synthetic data. Automatic CSV→XLSX→CSV conversion changed 10 cells; DataPreserve reported all 10 exact changed-cell coordinates, adding textual date and exponent hints for four of them. Importing all fields as text preserved the original CSV byte-for-byte, and the comparison reported no changes. This is one tested application/configuration, not an Excel compatibility claim or direct XLSX support.

## Development and verification

The [dev10 runtime CI run](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52295764622) passed nine jobs on Linux, Windows and macOS. [Dev11 package and platform CI](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52299996376) passed ten jobs. Dev12 improved redacted header and key diagnostics; dev13 fixed exit handling when the output stream is closed. See the current workflow for exact-version results.

Test from the source directory:

```text
python -m unittest discover -s tests -v
```

Set PYTHONPATH=src first as shown above. The original fixture manifest remains
byte-identical. [Contribution policy](../CONTRIBUTING.md), [security boundaries](../SECURITY.md)
and [release gates](../docs/M4-release-gates.md) describe how to evaluate changes.


## Scope and project history

The current public source development preview is CSV-only; a registry release and independent volunteer usability testing are pending. See [the project state](../PROJECT_STATE.md) for exact versions. DataPreserve reads local CSV files. It does not open XLSX files, convert
spreadsheets, repair data, infer provenance, or certify semantic correctness.
An incomplete check is never a successful result.

The [original Phase 0 README](../README.md) and its original handoff
are retained byte-for-byte. Use [the current project state](../PROJECT_STATE.md)
for the implementation and release history. The [current source checksums](../SHA256SUMS) cover the tracked files; the [previous checksum snapshot](../evidence/historical/source-manifest-before-readme-refresh.sha256) is preserved separately.

## License

MIT. See [LICENSE](../LICENSE).
