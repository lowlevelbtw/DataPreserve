# DataPreserve

Find possible CSV conversion risks before editing a spreadsheet. Then compare
the original and exported CSV to see exactly which cell strings, rows, columns,
or order changed. No network integration, conversion, or automatic repair.

**Public source development preview, 0.1.0.dev8.** Licensed under MIT. This
is the CSV-only prototype; package release, hosted OS matrix and usability study
remain pending.
The [original Phase 0 README](../README.md) is retained byte-for-byte as historical material.

## Try it

With Python 3.11+ and a local source checkout, from this directory:

- Linux/macOS shell: `PYTHONPATH=src python -m datapreserve --help`
- Windows PowerShell: `$env:PYTHONPATH="src"; python -m datapreserve --help`

A wheel is an alternative for an offline installation. See [usage](../docs/USAGE.md)
for installation, walkthrough, flags, output/privacy, exit codes, and limits.

```text
datapreserve scan original.csv
datapreserve compare original.csv exported.csv --key record_id
datapreserve compare original.csv exported.csv --match position --format json
```

Comparison uses explicitly declared keys or positions, never guessed row
identities. Exit 0 means the selected contract was satisfied (or no scan risks
were found); 1 means findings/violations; 2 means incomplete; 3 operational
failure. A positive result is not proof of semantic correctness or provenance.

Reports omit source paths, headers, keys and values by default. Coordinates
identify records and physical lines when parsing can establish them reliably.
Never send personal or proprietary CSVs in support requests.

## Development and verification

Test from the source directory:

```text
python -m unittest discover -s tests -v
```

Set PYTHONPATH=src first as shown above. The original fixture manifest remains
byte-identical. [Contribution policy](../CONTRIBUTING.md), [security boundaries](../SECURITY.md)
and [release gates](../docs/M4-release-gates.md) describe how to evaluate changes.
