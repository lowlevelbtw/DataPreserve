# Threat model, privacy and safety
Assets: original file bytes, cell values, identifiers, file paths, schema, fingerprints and audit integrity. Trust boundary: files/config are untrusted, machine and caller may be compromised, developer/CI supply chain separate. No remote resources in MVP.

| Threat | Required control / negative test |
|---|---|
| Formula execution | No spreadsheet engine, eval, shell, formula parser or external URL fetch. Flag possible formula markers in headers/cells; never auto-escape or promise CSV safe to open. Benign arithmetic text may flag. |
| Terminal escape, bidi spoofing, newline injection | Default reports omit all user strings; explicit show-values escaped incl ANSI/C0/C1/bidi, bounded; filenames/config error text never raw; override argparse default error formatting so rejected arguments are not echoed. Test malicious header/path/value. |
| Encoding loss | Strict decoder, explicit encoding, no silent replacement or fallback; literal U+FFFD is a distinct heuristic. |
| Incorrect key pairing | Exact tuples, no concatenation delimiter collision, duplicates/empty keys stop comparison; no normalized or fuzzy keys. |
| Resource exhaustion | Actual byte count + record/field/cell/row caps, bounded numeric grammar, no user regex; detail cap with exact totals; stress and fuzz tests. |
| File clobber / path alias | Read-only input, no repair, no temp writes, exclusive new report path only; reject nonregular inputs and validate opened descriptor; verify source hashes and alias tests. Shell redirection is outside application control. |
| Concurrent source edits | Metadata checks before/after read and bounded snapshot; fail if change observed. No transactional filesystem guarantees. |
| Report exfiltration | Default redacted JSON/text; no analytics, crash reporter, network, clipboard, hidden file outputs. Report counts/coordinates and hashes still sensitive and fingerprintable. No cell hashes. |
| Config smuggling | Local JSON only, reject duplicate/unknown keys and invalid types, cap depth/bytes before expensive processing; no YAML, URLs, imports or code. |
| Supply chain | No runtime dependencies; lock dev/build tool versions and hashes, review transitive deps, pinned CI actions, least permissions, no untrusted PR secrets, offline execution tests. |

Privacy claim allowed only after tests: “DataPreserve processes the supported files locally, does not require a network connection, and does not intentionally transmit file contents or write back to input files. Default reports omit raw cell values and source paths.” Verify network denied environment and syscall/connection monitoring where supported, inspect imports and dependency inventory, compare source hashes before/after and output directory allowlist. This does not prevent OS swap, crash dumps, malware, screen capture, cloud-synced folders, shell history, logs by callers, network-mounted files, package installation traffic or disclosure by user sharing reports. No absolute privacy claim. No cryptographic signing or proof of authenticity. Files should be local; network filesystem detection is not portable and no guarantee of isolation from it. No automatic opening of input or report in spreadsheet applications.

Report vulnerability privately via owner-approved contact (TBD before publication); no promise of response SLA. Do not submit real sensitive CSVs; request minimized synthetic reproduction. Security review includes runtime code, test fixtures, build scripts and distribution artifact contents. Security findings unresolved = release blocked if critical/high or compromises core integrity/privacy.
