# Security and privacy

DataPreserve reads bounded local CSV inputs and explicit contract JSON. It
does not evaluate formulas or execute macros, and it has no runtime package
dependencies. It does not repair or modify input files itself. Existing
output destinations are refused; shell redirection can still truncate sources
before the tool starts.

Use only regular local files. Mutation checks are best effort, not atomic
snapshots or protection against hostile filesystem manipulation. Mapped drives,
mounts, ancestor symlinks, and platform-specific races remain limitations
described in docs/M1-security-boundaries.md. No universal network/filesystem
isolation or guarantee of semantic integrity is claimed.

Default reports redact values and paths; opt-in --show-values can expose
sensitive content even after escaping/truncation. Hashes are fingerprints,
not anonymization. Do not share logs or original data without review.

Security contact is pending owner designation. Do not disclose sensitive
material in public issues. Use synthetic minimal reproductions for ordinary
non-sensitive defects.
