# Public development preview

DataPreserve 0.1.0.dev10. The owner previously approved the public source preview and MIT licensing on 2026-12-28. The executable implementation is described in [START-HERE](START-HERE.md) and [usage](docs/USAGE.md); the root Phase 0 README and its original 99 handoff payloads are historical, not current release instructions. All original Phase 0 checksums remain unchanged.

Verified dev8 pre-publication candidate: 62/62 native tests on Linux Python 3.11, 3.12 and 3.13; Ruff/mypy passed, 92.78% statement and 88.17% branch coverage; clean wheel/sdist and offline CLI smoke passed. See the preserved development evidence. These measurements precede the metadata and documentation-only public-source integration; hosted CI, exact reference performance hardware, actual volunteer testing, support claims and package release remain pending. CSV only; not a spreadsheet conversion or repair engine.

Dev9: CPython Windows path/descriptor ctime mismatch (python/cpython#157671) is handled by independent same-API before/after checks, while identity, size and mtime are still cross-checked. Windows hosted dev8 exposed the false-incomplete defect. Controlled old-fail/new-pass, metadata and identity change rejection, and Linux 3.12 65/65 native tests passed. Fresh hosted Windows/macOS and package verification remain required.

Public follow-up: [exact prior dev9 CI](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52269477585) passed all nine jobs, including macOS. The original monitored offline CLI gate and pinned competitive comparison are recorded in [the original acceptance follow-up](docs/M4-original-acceptance-review.md). All 99 original Phase 0 files remain intact. Real volunteer feedback and exact reference hardware remain outstanding.

Dev10 development follow-up: expand textual date-like risks and distinguish changed exponent-shaped strings, motivated by observed synthetic Calc conversions. All original Phase 0 files remain preserved; numeric/calendar inference and automatic repair remain out of scope. New runtime behavior requires fresh tests and package verification.
