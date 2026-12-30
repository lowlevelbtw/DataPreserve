<p align="center">
  <img src="../assets/datapreserve-hero.webp" alt="Two stacks of archival data grids, with one changed cell highlighted" width="760">
</p>

<h1 align="center">DataPreserve</h1>

<p align="center"><strong>Know what changed between your original CSV and its export.</strong></p>

<p align="center">
  A local Python tool for detecting unintended changes in spreadsheet data.
</p>

<p align="center">
  <a href="#try-it">Quick start</a> ·
  <a href="../docs/USAGE.md">Usage guide</a> ·
  <a href="#what-happened-in-a-real-spreadsheet-test">Spreadsheet evidence</a> ·
  <a href="https://github.com/lowlevelbtw/DataPreserve/actions">CI</a>
</p>

---

Spreadsheet imports can change identifiers, decimals and other text without
making the difference obvious. Scan a CSV before editing it, then compare the
original with the exported copy. DataPreserve reports changed cell strings,
records, columns and ordering using explicit keys or row positions.

<a id="find-what-changed"></a>

### Small changes that matter

| Before | After | What changed |
| --- | --- | --- |
| `001234` | `1234` | Leading zeros |
| `1.2300` | `1.23` | Text representation (optional decimal equivalence) |
| `1E5` | `1.00E+05` | Exponent-shaped text |

These examples illustrate the comparison rules; spreadsheet behavior varies.

## Try it

**You need Python 3.11 or newer.**

Clone the repository:

```sh
git clone https://github.com/lowlevelbtw/DataPreserve.git
cd DataPreserve
```

Set the Python source path:

Linux / macOS:

```sh
export PYTHONPATH=src
```

Windows PowerShell:

```powershell
$env:PYTHONPATH="src"
```

Scan a sample CSV:

```sh
python -m datapreserve scan fixtures/S02_zero.csv
```

Compare two files using the ID column:

```sh
python -m datapreserve compare fixtures/C01_zero.csv fixtures/C01_zero.after.csv --key id
```

The sample contains an intentional change. The report finds it and exits with code 1.

## What happened in a real spreadsheet test

LibreOffice Calc changed 10 synthetic CSV cells during import and export. DataPreserve found all 10. [See the test run](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52295764567).

DataPreserve works with CSV files only. It doesn't open XLSX or repair data.

## Learn more

- [Usage and examples](../docs/USAGE.md)
- [Project status](../docs/PROJECT_STATE.md)
- [Contributing](../CONTRIBUTING.md)

[MIT License](../LICENSE) · [Source](https://github.com/lowlevelbtw/DataPreserve)
