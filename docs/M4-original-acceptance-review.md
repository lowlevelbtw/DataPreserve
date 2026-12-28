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

## Limited competing local GUI observation

An interactive review of [Calamo's free browser comparison](https://calamo.io/) loaded its built-in 5,000-to-5,069 record sample and observed the visible result: 120 added, 51 removed, 86 changed, 4,863 unchanged rows. Its public page describes key matching, file controls, optional equivalence normalization and client-local processing; locality is the provider's claim, not independently network-monitored here. A later custom-file attempt was blocked by the browser/file-input environment and did not complete. This is a limited manual GUI observation, not a verified custom-fixture correctness comparison, timing benchmark, native desktop test or independent volunteer study.

## Still open under the original specification

- A real study with at least five relevant volunteers, three successful unaided walkthroughs and evidence of recurring workflow demand. The [public testing request](https://github.com/lowlevelbtw/DataPreserve/issues/1) is open; no responses have been received. The limited browser GUI sample above is observed; independent custom-file GUI and Excel observations remain unverified. Headless Calc is not a GUI usability study.
- The original numeric performance target is verified with enforced 2-CPU/4-GiB/no-swap Linux container resources as above. A separately provisioned reference VM or dedicated physical machine remains unverified.
- User demand and comparative workflow preference, human feedback, registry name/rights clearance and the original release signoff remain separate gates. The public development preview does not claim stable release completion.
