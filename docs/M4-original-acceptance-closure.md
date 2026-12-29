# Original CSV acceptance follow-up (2026-12-29)

This read-only original-handoff audit and follow-up preserve all 99 original
payloads and the original SHA-256 manifest byte-for-byte. The original
`DataPreserve_Phase0_Handoff_v0.1(1).zip` was 42,770 bytes, 100 entries, SHA-256
`cf53a2454c0e8dea7941d1f6807352826c4317e6ba701757bfeb616435f773c6`.
All 99 file digests and corresponding Git blobs matched the original public
main before this follow-up; the original manifest is `PHASE0_SHA256SUMS`.
The first verification/documentation candidate did not change runtime.
Final review subsequently corrected a genuine documented output-failure
exit-code defect in dev13; parsing, comparison, schemas and findings remain
unchanged apart from the reported tool version.

## Reproducible checks

Run from source with `PYTHONPATH=src` (PowerShell: `$env:PYTHONPATH="src"`).
The native CI runs the original unit/property suite, then the native closure
check on all matrix runners; the resource and risk checks run on the designated
Linux Python 3.12 job. These are real CLI processes and synthetic inputs,
not simulations of human users or spreadsheet behavior.

- `python scripts/check_original_acceptance.py native` compares actual CLI
  output after CRLF→LF normalization to the previously observed exact
  custom-comparator reference report (updating only tool_version to the
  running version), exercises a hardlink alias, closed stdout consumer and
  output open error, and on POSIX exercises OS-enforced partial output write failure
  and actual OS SIGINT delivered at a deterministic scan-entry synchronization
  point. Windows explicitly reports the POSIX-only checks as not applicable.
- `python scripts/check_original_acceptance.py resources` checks default cap
  -1, exact cap and cap +1 (16 MiB bytes, 100,000 rows, 256 columns, 1 million
  cells including header, 65,536 field characters, 1,048,576 record characters,
  64 KiB contract, contract-depth limit, 128 numeric characters and 1,000
  detail findings). Includes independently generated multi-MiB malformed
  quote/newline/delimiter inputs, fail-closed results, per-case timeout,
  source digest invariance and redacted outputs. Invalid deep contract schemas
  remain invalid even below the depth cap.
- `python scripts/check_original_acceptance.py risk` runs the original numeric
  prefix generator and its assertions, then measures the unchanged 200,000
  labelled risk cells, seed 20261229, against exact current classifier rules.
  No corpus or original harness edits. Precision and recall refer exclusively
  to these synthetic rule labels, not real spreadsheet conversions.

## Independent per-rule synthetic metric replay

The audit replayed the original generator sequence against the classifier's
pure functions, omitting the unrelated import used only by comparison
classification. All 200,000 rule-label vectors matched. The candidate CI
script independently exercises the actual imported modules and checks the
same expected support counts.

| Rule | Positive labels (TP) | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| SCAN_CONTROL | 41,749 | 0 | 0 | 100% | 100% |
| SCAN_DATE_LIKE | 24,845 | 0 | 0 | 100% | 100% |
| SCAN_FORMULA | 24,922 | 0 | 0 | 100% | 100% |
| SCAN_LEADING_ZERO | 24,926 | 0 | 0 | 100% | 100% |
| SCAN_LONG_NUMBER | 23,162 | 0 | 0 | 100% | 100% |
| SCAN_REPLACEMENT | 24,850 | 0 | 0 | 100% | 100% |
| SCAN_SCI_NOTATION | 24,916 | 0 | 0 | 100% | 100% |

True negatives are 200,000 minus the positive label count for each rule; labels
may overlap across rules. The original deferred mojibake heuristic is not
implemented or claimed. No inference of actual damage, actual conversion
cause, population precision or recall, or application safety follows.

## Hosted evidence

The exact first candidate source `0161444c730029b168ec6fc3ba5ac3a775cffbd1c0b71900f79f8a09e6949dcf`
passed all ten jobs in [run 52461236967](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52461236967).
[Observed structured records and timestamps](../evidence/M4-original-acceptance-closure-2026-12-29.json)
are copied from its actual job logs. All six native platform/version jobs
matched the common normalized 2,801-byte report SHA-256
`f983323229962f77a815e54d0119534bd14a8c83e1d7b9a4cdb54a342ab3a5f0`;
all hardlink aliases were refused and source bytes preserved. All five POSIX
native jobs passed the actual SIGINT and OS-enforced output-write failure.
The Linux Python 3.12 resource matrix passed 30 CLI cases and three numeric
boundaries; the 200,000 labelled risk cases matched the per-rule figures above.
Windows did not pretend to run POSIX-only signal/resource-limit checks.

The second exact candidate `61d6e9e56250b9922890935474d0254ecf0776c1939683cb6fdf3ccfa4b2395b`
passed all ten jobs in [run 52461508937](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52461508937).
[Actual packaging log evidence](../evidence/M4-source-archive-rebuild-2026-12-29.json)
records both locked and minimum-backend jobs, including all 21 identical
wheel entry payloads, two clean installed API/CLI checks and uninstall.

The packaging check now also rebuilds the wheel in a clean extraction of
the locally generated source archive, compares entry payloads, tests the
explicit public API and CLI from clean offline installations, and verifies
uninstall leaves the synthetic input files unchanged. The package dependency
inventory is empty at runtime (no Requires-Dist in the wheel). Build tooling
uses the locked and minimum hash-pinned environments in
`requirements/ci-package*.txt`; coverage and static tooling have separate
exact hash locks. This is a dependency inventory, not a software-audit seal.

## Closed stdout regression (dev13)

The exact original runtime's CLI entry point was independently exercised in
a Linux subprocess after closing its output pipe reader. Baseline: exit
120 from CPython's second shutdown flush, with a raw BrokenPipeError
diagnostic. Candidate: exit 3, empty stderr, no false positive report.
The versioned fix closes the unusable stream after an OSError. The native
CI acceptance and unit regression start the real CLI with a pipe whose read
end is already closed; no timing guess, arbitrary remote input or real data
is used. The dev12 stored report reference remains byte-identical; the
dev13 check substitutes exactly the tool_version field before comparison,
then checks native output against that expected byte stream.

## Outstanding gates and scope

Human demand/usability evidence remains missing: interview at least five
relevant volunteers, at least three with recurring workflow problems and at
least three unaided completion results; these are not automated test gates.
Real Excel observations are optional where available and remain unverified.
The original performance target was measured under actual resource ceilings
with documented hardware and software; a separate dedicated machine/VM
was not used. Stable release and registry approval remain separate decisions.
The security-reporting contact requires owner designation and is not
invented here. No private or personally identifying details are published.
MIT remains the owner-approved license; the historical draft Apache-2.0/CC0
proposal remains preserved. DataPreserve is still a working name: related
public usage by [GM Sectec](https://www.gmsectec.com/cyber-defense/managed-security-services/data-preserve/)
and [InfraonCloud](https://infraoncloud.com/) warrants independent name/rights
and registry diligence. No legal clearance or availability is claimed.

The original M6 GUI and M7 XLSX gates are deliberately deferred pending
actual demand and separate specifications, not absent CSV MVP functionality.
