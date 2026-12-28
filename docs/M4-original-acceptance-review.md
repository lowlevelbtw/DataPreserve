# Original v0.1 acceptance follow-up — December 28, 2026

The original [product specification](02-specification.md), [research decision](01-research.md), and [verification plan](05-verification.md) remain unchanged. This is a CSV-only public development preview; no XLSX input or automatic repair is introduced. The owner-approved original Phase 0 files remain preserved.

## Verified original gates

- Seeded grammar and physical line tests: 1,050 valid cases (seed 20261219) and 1,050 malformed/mutated cases (seed 20261220), plus an independent 3,500 valid and 2,000 malformed cases (seed 417628). The three actual property test groups passed locally; the exact prior dev9 implementation also passed all 65 native tests in [hosted CI 52269477585](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52269477585), including all four Linux Python versions, Windows, and macOS. Counts are executed generated cases, not unique user files.
- The [original monitored offline CLI gate](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52284383152/job/161692144486) ran on Ubuntu/Python 3.12 with strace 6.19. The positive unconnected-socket monitor control was observed; four actual CLI workflows (scan risk, changed, equal and invalid comparison) had zero observed network calls, redacted the synthetic private canaries, returned the expected status, and left input SHA-256 bytes unchanged. Local tracing was denied by the development environment, not silently substituted. This is bounded observation of those processes, not proof of all OS-level behavior.
- The [actual Calc conversion](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52267369039) detected all ten independently measured cell changes; the all-text control was byte-identical. Not Excel behavior or an XLSX-reading claim.
- Package integrity: the prior native CI passed Linux/Windows/macOS, exact package inspection, isolated offline installation, static and coverage gates. See the linked exact runs rather than equating a configured workflow with execution.

## Original competitive comparison requirement

[Raw synthetic comparison evidence](https://github.com/lowlevelbtw/DataPreserve/blob/main/evidence/M4-competitor-comparison-2026-12-28.json) contains 36 actual invocations, input bytes/hashes, commands, exit codes, stdout/stderr, elapsed time per invocation (not a performance benchmark), and the joint isolated competitor environment lock and wheel fingerprints. No original fixtures were replaced. All inputs stayed byte-identical.

The three original comparator tools were tested from pinned public sources: `csv-diff` 1.2 (PyPI wheel); `csv-preflight` exact commit `6ab1a6a13e60ed14b7e99e37e3633bdf562400ab`; and Frictionless 5.21.0 (PyPI wheel). DataPreserve used exact commit `2e5097cb938a47fcb80f3c6bb94b19750cf8352551a55bc9bb005819c5cf6563` on Linux/Python 3.12. We used an isolated environment for competitors, downloaded wheels before offline installation, and did not add any runtime dependency to DataPreserve. The installed joint competitor environment had 42 listed packages; this is not a per-tool dependency count. To reproduce, restore the synthetic `inputs` in the evidence to an isolated directory, install the pinned packages into a separate environment and verify the recorded wheel hashes, use the pinned csv-preflight script, then invoke each recorded command with relative file paths. Use the documented DataPreserve source or local wheel entry point.

| Synthetic outcome | Observed comparison |
|---|---|
| Leading-zero / precision change | `csv-diff` identified each changed value (exit 0, JSON contains the synthetic raw key); DataPreserve identified each and exited 1 with a redacted report. Both tools detected the real differences. |
| Duplicate key | `csv-diff` returned a change plus removal with exit 0; DataPreserve refused ambiguous alignment (exit 2). Frictionless rejected the explicit uniqueness constraint; csv-preflight reported no structural findings, consistent with its value-independent scope. |
| Requoting/record terminators | `csv-diff` found no changed rows; DataPreserve reported table equality/contract satisfied, despite byte inequality. |
| Ragged row | csv-preflight reported `CF004` and Frictionless `extra-cell`; DataPreserve refused the malformed input. csv-diff returned zero differences on this sample. |
| Bare quote in an unquoted field | csv-preflight and the tested Frictionless schema accepted the sample; DataPreserve refused it under its stricter declared grammar. csv-diff treated it as a changed field. This is a grammar-policy divergence, not a claim of an upstream security defect. |
| Explicit text length | Frictionless rejected the shortened value with `constraint-error`; DataPreserve reported one schema violation plus its independent preflight risk. Both reject the intended length violation. DataPreserve scan alone does not enforce uniqueness unless comparing by a key; Frictionless's declared schema does. |

The workflow differentiator is conservative alignment, interpretation and privacy combined with preflight and a preservation contract. The alternatives have valid, different purposes; for structural CSV checking or broad schema validation they may already suffice. No adoption, uniqueness or market preference is inferred from these synthetic observations.

## Original performance target under enforced resources

The exact dev12 source commit `93e55d83a151856b5e8e6ebf87aa0d947eecc1041adfc7dd3d55fb3263cf342e` passed the [one-shot hosted performance run 52309315995](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52309315995) (job 161775603250) in a resource-limited Linux container. The workflow branch commit `c8401939b5e11fddc3518592ccc90dd6dfc837523782cc93414630b6d456cda4` had no source or package configuration changes. The benchmark driver is [scripts/benchmark_container.py](../scripts/benchmark_container.py); the [exact executed workflow](../evidence/M4-performance-container-2026-12-28/original-performance.yml) is archived as inert evidence, not an active workflow.

This run used an official Python 3.12.16 linux/amd64 image by verified manifest digest `sha256:139b4d7d7a59d354cc889099e972f4b3e1652b71ee03209024e74c76660d8ac7`, on AMD EPYC 9V45, Linux 7.0.0-1024-azure. Docker was invoked with two pinned CPUs, two-CPU quota, 4 GiB memory, disabled swap, no network and read-only runtime source. The program asserted actual `cpu.max=200000 100000`, `cpuset.cpus.effective=0-1`, process affinity `[0,1]`, `memory.max=4294967296`, `memory.swap.max=0` before measurement. These are real enforced resource ceilings, not merely a process virtual-address limit; they do not establish execution on a separately provisioned 2-vCPU/4-GiB VM or a dedicated physical machine.

Each synthetic CSV contained exactly 10,485,760 bytes (10 MiB) and 100,000 data records; the second differs by exactly one byte in one cell. Independent in-memory regeneration reproduced both source hashes. Three runs per operation on hash seeds 0, 1 and 123 returned byte-identical JSON within each operation; source digests stayed unchanged. Scan returned complete `no_findings` (exit 0); keyed comparison returned complete `contract_violated` (exit 1), 100,000 matched rows, exactly one disallowed changed cell at record 54,323 column 2 on both sides, zero additions/removals and no raw values. Time is end-to-end CLI wall time, RSS is Linux child-process peak RSS, not whole-container peak memory.

| Operation | Median seconds | Worst seconds (limit) | Maximum RSS KiB (limit) | Gate |
|---|---:|---:|---:|---|
| Scan | 2.101895 | 2.126746 (10) | 133,572 (262,144) | PASS |
| Keyed comparison | 3.758775 | 3.796311 (20) | 189,144 (524,288) | PASS |

The [observed console JSONL](../evidence/M4-performance-container-2026-12-28/container.stdout.jsonl) records the actual environment, each invocation and summary. The [hosted raw artifact](https://github.com/lowlevelbtw/DataPreserve/actions/runs/52309315995/artifacts/18055014323) was 12,229 bytes (25 entries), SHA-256 `47edb3aa1397ed14f9df3659ef312ba11ad1f3f404ab55571e5d0ca2f7bdd8be`; its CRC and all 24 listed entry checksums were independently verified. All 25 original text entries (including empty stderr files) are preserved unchanged in the [evidence directory](../evidence/M4-performance-container-2026-12-28/); run `sha256sum -c SHA256SUMS.txt` from that directory to verify the original artifact members. The directory additionally archives the executed workflow, which is not an artifact member. No extrapolation to slower or faster hardware is implied.

## Competing GUI observations and custom synthetic fixture

An interactive review of [Calamo's free browser comparison](https://calamo.io/) loaded its built-in 5,000-to-5,069 record sample and observed the visible result: 120 added, 51 removed, 86 changed, 4,863 unchanged rows. Its public page describes key matching, file controls, optional equivalence normalization and client-local processing; locality is the provider's claim, not independently network-monitored here. The custom-file attempt on Calamo was blocked by the browser/file-input environment and did not complete. This remains a limited observation of the built-in sample.

A second, **actual browser GUI comparison with custom synthetic data** on December 28, 2026 completed in cloud Chrome using [ExtendsClass CSV compare](https://extendsclass.com/csv-diff.html). The live UI links to [the public WebCSVDiff repository](https://github.com/cyrilbois/WebCSVDiff); its public source HEAD at review was [`8551aff65111656df91c94d2079e5fe41fd63bfd`](https://github.com/cyrilbois/WebCSVDiff/commit/8551aff65111656df91c94d2079e5fe41fd63bfd), but the deployed build ID was not exposed or verified. The site's guide defines a positional, sorted-input row/field comparison and states that comparison happens in the browser. No independent network monitoring was performed. No account, payment, real data or external communication was used.

Both visible editors were replaced through actual paste with these strings (LF-separated, no final newline).

**Before:**

```csv
id,postal,amount,description
A,00123,1234567890123456,"red, large"
B,00042,1.00,"blue, small"
C,12345,8.50,same
D,00009,30.00,unchanged
```

**After:**

```csv
id,postal,amount,description
A,123,1234567890123450,"red, large"
B,00042,1,"blue, small"
C,12345,8.50,same
D,00009,30.00,unchanged
```

Independent expected result from inspection: exactly 3 changed cell strings in 2 data rows (A: postal and amount; B: amount), 2 unchanged data rows (C and D), no added or removed rows and 4 columns. The quoted comma descriptions must remain one field each. This is exact-string comparison, not a decimal-equivalence policy or proof of an actual spreadsheet conversion.

After clicking **Compare**, the GUI's selected **Diff only** mode visibly displayed both of these rows and their differences:

| Physical row | Field 1 | Field 2 | Field 3 | Field 4 |
|---|---|---|---|---|
| 2 | A | 00123 != 123 | 1234567890123456 != 1234567890123450 | "red, large" |
| 3 | B | 00042 | 1.00 != 1 | "blue, small" |

Switching the visible selector to **ALL Rows** displayed the unchanged header as row 1, both changed rows above, row 4 `C 12345 8.50 same`, and row 5 `D 00009 30.00 unchanged`. The result uses generic Field 1–4 headings; the quoted comma descriptions remained individual cells. The observed GUI output matched the independent expectation for this bounded fixture. A separate same-input DataPreserve CLI comparison was actually executed on Linux/Python 3.12.16 using an exact clone of main commit `68975182b38f174cd63777e7a106e22d93beb4ef1f259dfd098159787a88c4ce` (dev12). The command, run from the source checkout with the two fixture files, was:

```sh
PYTHONPATH=src python -m datapreserve compare before.csv after.csv --key id --format json
```

Observed exit **1**, complete status `contract_violated`, 4 matched data rows, 3 changed and disallowed cells, 0 row or column additions/removals, no schema violations, no row/column reorder, and no stderr. The three emitted redacted `CELL_CHANGED` records match the independent expectation at physical records/columns (2, 2), (2, 3), (3, 3), with cause tags:

| Physical record | Column | Observed cause tags |
|---|---|---|
| 2 | 2 | LEADING_ZERO_LOSS, DECIMAL_REPRESENTATION |
| 2 | 3 | PRECISION_LOSS_PATTERN |
| 3 | 3 | DECIMAL_REPRESENTATION |

These tags identify patterns in the actual differences; they are not proof of the responsible spreadsheet or transformation. Report output did not contain raw cell values. The before input (135 bytes) SHA-256 was `6b47dac58571eb13b9673d285ddc89d125a76de303a3ef7c6c30e8b6694ae2c2`; the after input (130 bytes) SHA-256 was `e529359f3526c894e721f8abaad5d4971d60937e24a5700d4aa9f738f0ad6d68`. Both hashes remained unchanged after invocation.

The [exact redacted CLI report](../evidence/M4-custom-gui-cli-2026-12-28.json), 2,801 UTF-8 bytes including its final LF, was preserved byte-for-byte; SHA-256 `f983323229962f77a815e54d0119534bd14a8c83e1d7b9a4cdb54a342ab3a5f0`. This confirms both tools locate the same three exact changed cells in the controlled fixture. The DataPreserve comparison additionally evaluates the declared key contract, redacts raw values, and reports pattern tags; the competing GUI displays raw synthetic values and positional alignment. No speed comparison is implied.

This comparator documents positional row and field alignment. It is not advertised as a keyed comparator, so no reorder, composite-key, duplicate-key or separate key-quality result is attributed to it. This sample does not establish full parser conformance, upstream defects, comparative performance, network locality, human usability, user demand or product adoption. The original requirement to perform a direct competing GUI comparison with custom synthetic content is now technically exercised, rather than inferred from a built-in sample. A prior attempt to open Nifkit CSV Diff at [its public tool page](https://nifkit.com/en/csv-diff/) showed page text but no interactive editors in the cloud browser; no result from that alternative is claimed.

## Still open under the original specification

- A real study with at least five relevant volunteers, three successful unaided walkthroughs and evidence of recurring workflow demand. The [public testing request](https://github.com/lowlevelbtw/DataPreserve/issues/1) is open; no responses have been received. The custom synthetic-input GUI comparison above is verified for one positional comparator; Calamo custom-file and Excel observations remain unverified. Headless Calc and agent-driven comparator testing are not human GUI usability studies.
- The original numeric performance target is verified with enforced 2-CPU/4-GiB/no-swap Linux container resources as above. A separately provisioned reference VM or dedicated physical machine remains unverified.
- User demand and comparative workflow preference, human feedback, registry name/rights clearance and the original release signoff remain separate gates. The public development preview does not claim stable release completion.
