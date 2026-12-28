# DataPreserve 0.1.0.dev7 development verification

Native suites independently verified 62/62 on Linux Python 3.12.16; local
Python 3.11.18 and system Python 3.13.5 also passed 62/62 each. Original
Phase0 manifest 99 entries matched, including root README. New end-to-end
workflow validates exact keyed identifier changes, unchanged control, no
source writes, deterministic JSON across 3 hash seeds and late ragged multiline
record coordinates. A separate parent clean wheel audit observed no outbound
socket events for the synthetic acceptance cases. This is not a proof of
universal network isolation.

Independent parent measurement on dev7: statement 1129/1217 (92.77%),
branch 395/448 (88.17%), coverage.py 7.6.12. Both exceed the declared gates.

Benchmark: installed dev7 wheel, synthetic 100,000 records, 2 columns, each
file 10,600,022 bytes. Two CPU affinity; Linux host with ~10 GiB memory,
not exact 4-GiB reference. Three scans 5.262–6.081 seconds, max 124,828 KiB
RSS, three keyed comparisons 9.114–11.565 seconds, max 182,436 KiB RSS.
Output SHA-256 was constant across samples for each operation. Exact timings,
fixture fingerprints and report hashes are in M4-performance.jsonl.
This measured workload falls within the specified time/RSS targets; it does
not establish performance for all valid workloads or reference hardware.

Package script built wheel and sdist, verified all original manifest files
inside sdist, inspected runtime wheel membership and zero dependencies,
installed offline in a fresh venv and passed scan/compare/unchanged control.
See M4-package.log; artifacts were generated in a temporary build directory.

GitHub action pins: official actions/checkout v4.2.2 ->
11bd71901bbe5b1630ceea73d27597364c9af683, actions/setup-python v5.6.0 ->
a26af69be951a213d495a4c3e4e4022e16d87065; resolved through GitHub commit
metadata. Draft workflow is not hosted-verified. Full action review,
dependency hashes, lint/type check, Windows/macOS/Python3.14, exact reference
runner, actual spreadsheet export behavior, 3/5 volunteer tests, licensing
approval and repository/public release gates remain open.
