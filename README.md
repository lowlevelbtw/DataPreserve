# DataPreserve — Phase 0 engineering handoff
17 December 2026 | Draft specification, not implemented software

**Decision:** conditional go for a CSV-only prototype. No repository creation, publication, package registration or remote changes authorized. The name is provisional. Read `docs/01-research.md` before implementing, then `docs/02-specification.md`, `docs/03-architecture.md`, `docs/04-security.md`, `docs/05-verification.md`, `docs/06-governance.md`, and `prompts/GEMINI.md` in order.

Purpose: inspect an original CSV, compare an independently exported CSV and report exactly what changed under a declared preservation contract. Never infer that a valid CSV is semantically correct. Never reconstruct missing identifiers without evidence. No app-specific simulation is claimed in this phase.

`fixtures/index.json` is a human-authored expectation manifest for synthetic examples. It is an initial corpus, not test results or captured spreadsheet behavior. All fixture content is synthetic and intended for CC0-1.0 dedication subject to owner approval; no third-party corpus copied. `SHA256SUMS` covers the handoff files (excluding itself). The project owner must approve licensing and implementation; no executable product is included.
