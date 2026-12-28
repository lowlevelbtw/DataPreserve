# DataPreserve 0.1.0.dev8 development verification

Dev8 builds on the independently verified immutable dev7 source archive
(SHA-256 55a7ff6092681c08299b73833ae5e07987d6c3fd98790514dd10dfdd09919ea7).
The exact runtime/test diff is M4-dev8-runtime-tests.diff. Runtime modifications
are version metadata, type narrowing/annotation and local variable naming.
Test modifications only split existing statements/imports.

Local native suites: 62/62 each on Linux Python 3.11.18, 3.12.16 and 3.13.5.
All original Phase0 99 files and all 9 active product local-links pass.
Ruff 0.11.13 and mypy 1.16.1 pass; see M4-dev8-static.log.
Hash-pinned tool wheels independently downloaded and rehashed; all nine
packages installed together offline from local wheelhouse with
--only-binary=:all: --require-hashes, and pip check passed. Five static-wheel
hashes independently agreed with the reviewer. CI Linux x86_64 CPython 3.12
tooling locks are in requirements/ci-*.txt, not universal platform locks.

Coverage.py 7.6.12: 1131/1219 statements (92.78%), 395/448 branches (88.17%).
Separate thresholds 90% and 85% met; raw report M4-dev8-coverage.json.

Clean package script independently built wheel/sdist, inspected contents and
immutable fixtures, installed the wheel into a fresh offline environment and
passed real entry-point smoke checks; see M4-dev8-package.log. Wheel
SHA-256 83021e7807f139e838ee65574159752f600fe038c015b9912be3c0eaff89f6a5;
sdist e4a733af0bc0bcdcd940f22d4470701e3e525905be2d30b9fb0b62130012cd1f.
Build artifacts were temporary. Build is not a public release.

M4-performance.jsonl is historical dev7 evidence, not a dev8 measurement.
Hosted Windows/macOS/Python3.14, reference-hardware benchmark, actual
spreadsheet export behavior, volunteer workflow study, repository availability,
full action review and owner license/release approval remain open.
