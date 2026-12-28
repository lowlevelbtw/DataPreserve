# Development preview release gate checklist

This checkout is a public source development candidate, not a registry release.

- Native matrix: Linux Python 3.11/3.12/3.13 locally tested for dev6; dev7
  verification is recorded separately. Hosted Linux Python 3.11–3.14, Windows
  and macOS verification must run before claiming support. Windows ctime is
  creation time; POSIX same-size/restored-mtime test is platform-specific.
  Windows symlink privilege may be unavailable. A skip is not evidence of
  equivalent security behavior.
- Parsing, synthetic corpus, exact comparison, redaction, resource limits,
  deterministic outputs and coverage gates are specified in docs/05-verification.md.
- Coverage gate uses independent line and branch thresholds (90%/85%). CI
  actions are pinned to commit SHAs resolved for checkout v7.0.1 (SHA-256 repository support) and setup-python
  v5.6.0; CI tooling wheels for Linux x86_64 Python 3.12 are hash-pinned in requirements/ci-*.txt. The exact [dev10 runtime CI run](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52295764622) passed all nine jobs, including macOS; the later [evidence-only run](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52296073834) had eight successful jobs and a cancelled macOS job.
- Package inspection and isolated offline install must precede any release. Dev11 uses PEP 639 SPDX MIT metadata and distributions must include the exact approved LICENSE text. Runtime dependencies remain empty.
- The [hosted Calc diagnostic](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52267369039) on exact dev9 source commit `5f6495101718671ae66a72284f740bddf8fd6fbbcf743447f2d9e6af39b7a6c4` verified a real LibreOffice 7.3.7.2 CSV→XLSX→CSV conversion on two synthetic rows. Automatic import independently changed exactly 10 cell strings; DataPreserve reported all 10 coordinates, with no additional or omitted findings. All-text import returned byte-identical CSV and exit 0. [Redacted report evidence](https://github.com/lowlevelbtw/DataPreserve/blob/main/evidence/M4-calc-roundtrip-2026-12-28.json). This does not establish Excel behavior, direct XLSX support, or human usability.
- The usage walkthrough is synthetic, not captured Excel behavior. At least
  3 of 5 relevant volunteers must complete it without intervention; not yet done.
- License: owner approved MIT for original project source, synthetic fixtures
  and documentation. Earlier Apache-2.0/CC0 proposals remain historical.
  Verify the package name and release decision before registration.
- No GUI, XLSX or registry publication in the CSV MVP without the separate gates.

- See the [original acceptance follow-up](M4-original-acceptance-review.md) for the executed seeded parser counts, monitored offline CLI results, and pinned comparative workflow evidence. Original demand, volunteer and reference-hardware gates remain explicit.
