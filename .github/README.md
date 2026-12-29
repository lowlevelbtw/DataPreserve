# DataPreserve

Find possible CSV conversion risks before editing a spreadsheet. Then compare
the original and exported CSV to see exactly which cell strings, rows, columns,
or order changed. No network integration, conversion, or automatic repair.

**Public source development preview, 0.1.0.dev13.** Licensed under MIT. This
is the CSV-only prototype. The [dev10 runtime CI run](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52295764622) passed all nine jobs including Linux, Windows and macOS. [Dev11 package and platform CI](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52299996376) passed all ten jobs. Dev12 added redacted locations to known header/key errors; dev13 fixes closed-output-stream exit handling. Check the current CI run for verification. Registry release and a volunteer usability study remain pending.
The [original Phase 0 README](../README.md) is retained byte-for-byte as historical material.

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

## Observed spreadsheet workflow

The [hosted Calc diagnostic](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52295764567) used LibreOffice Calc 7.3.7.2 on synthetic data. Automatic CSV→XLSX→CSV conversion changed 10 cells; DataPreserve reported all 10 exact changed-cell coordinates, adding textual date and exponent hints for four of them. Importing all fields as text preserved the original CSV byte-for-byte, and the comparison reported no changes. This is one tested application/configuration, not an Excel compatibility claim or direct XLSX support.

## Development and verification

Test from the source directory:

```text
python -m unittest discover -s tests -v
```

Set PYTHONPATH=src first as shown above. The original fixture manifest remains
byte-identical. [Contribution policy](../CONTRIBUTING.md), [security boundaries](../SECURITY.md)
and [release gates](../docs/M4-release-gates.md) describe how to evaluate changes.
