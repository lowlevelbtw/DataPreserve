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

## Still open under the original specification

- A real study with at least five relevant volunteers, three successful unaided walkthroughs and evidence of recurring workflow demand. The [public testing request](https://github.com/lowlevelbtw/DataPreserve/issues/1) is open; no responses have been received. Actual local GUI manual review and Excel observations are unverified; headless Calc is not a GUI usability study.
- The exact physical 2-vCPU/4-GiB performance reference hardware remains unverified. The constrained earlier Linux run met the proposed time/RSS targets under two-core affinity and a 4-GiB address-space cap, which is not an assertion about an exact physical reference runner.
- User demand and comparative workflow preference, human feedback, registry name/rights clearance and the original release signoff remain separate gates. The public development preview does not claim stable release completion.
