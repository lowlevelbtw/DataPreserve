"""Deterministic redacted reports."""
from __future__ import annotations
from dataclasses import asdict,fields
import json
from .results import Finding,Result

MAX_VALUE_CHARS=160
REPORT_VERSION=1

def _display(value: str) -> dict[str,str|bool]:
    return {"display":json.dumps(value[:MAX_VALUE_CHARS],ensure_ascii=True),"truncated":len(value)>MAX_VALUE_CHARS}

def _finding_dict(finding: Finding,show_values: bool) -> dict[str,object]:
    result={item.name:getattr(finding,item.name) for item in fields(finding) if item.name!="values"}
    result["cause_tags"]=list(finding.cause_tags)
    if show_values and finding.values:
        result["values"]=[_display(v) for v in finding.values]
    return result

def to_dict(result: Result,*,show_values: bool=False) -> dict[str,object]:
    from . import __version__
    return {"tool_version":__version__,"report_version":REPORT_VERSION,"operation":result.operation,"status":result.status,
            "complete":result.complete,"interpretation":{side:{**asdict(entry),"line_terminators":list(entry.line_terminators)} for side,entry in result.interpretation.items()},
            "counts":dict(result.counts),"match_mode":result.match_mode,"policy_fingerprint":result.policy_fingerprint,
            "byte_equal":result.byte_equal,"table_equal":result.table_equal,"contract_satisfied":result.contract_satisfied,
            "findings":[_finding_dict(f,show_values) for f in result.findings],"finding_totals":dict(result.finding_totals),
            "emitted_count":result.emitted_count,"omitted_count":result.omitted_count}

def to_json(result: Result,*,show_values: bool=False) -> str:
    return json.dumps(to_dict(result,show_values=show_values),ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False)+"\n"

_GUIDANCE={
    "SCAN_LEADING_ZERO":"Import identifier columns as text; check retained leading zeros.",
    "SCAN_LONG_NUMBER":"Import long identifiers as text; compare the exported digits.",
    "SCAN_SCI_NOTATION":"Check the intended literal value rather than assuming a number.",
    "SCAN_DATE_LIKE":"Check whether text was interpreted as a date; import as text if needed.",
    "SCAN_FORMULA":"Use a deliberate text-import workflow; never evaluate untrusted cells.",
    "SCAN_REPLACEMENT":"Check encoding and compare against the original export.",
    "SCAN_CONTROL":"Review the unusual characters; no characters were removed.",
    "HEADER_CASE_FOLD_COLLISION":"Check that column names remain distinct in downstream tools.",
    "MIXED_LINE_TERMINATORS":"Mixed record separators were observed; no normalization was applied.",
    "SCHEMA_COLUMN_MISSING":"Check the declared column name against the headers.",
    "SCHEMA_REQUIRED":"A required cell is empty; verify the source record.",
    "SCHEMA_LENGTH":"The exact decoded character count disagrees with the contract.",
    "SCHEMA_INTEGER":"The cell does not match the bounded ASCII integer grammar.",
    "SCHEMA_DECIMAL":"The cell does not match the bounded ASCII decimal grammar.",
    "CELL_CHANGED":"Matched cell strings differ; pattern tags are hypotheses only.",
    "ROW_ADDED":"An unmatched row is present in the exported table.",
    "ROW_REMOVED":"An original row has no match.",
    "COLUMN_ADDED":"An unmatched exported column is present.",
    "COLUMN_REMOVED":"An original column has no exact name match.",
    "ROW_ORDER_CHANGED":"Relative order of common keys differs.",
    "COLUMN_ORDER_CHANGED":"Relative order of common column names differs.",
    "BYTES_CHANGED_TABLE_EQUAL":"Read bytes differ, but ordered decoded cells are equal.",
    "source_open_failed":"Check that the file exists and is readable; use its local path.",
    "source_modified_during_read":"Wait for the other application to finish saving, then retry.",
    "source_identity_changed":"The selected file changed during access; select a stable local copy and retry.",
    "symlink_not_allowed":"Select the actual local file rather than a symbolic link.",
    "non_regular_file":"Choose a regular CSV or contract file, not a directory or special file.",
    "unsupported_url_path":"Save a local copy before running DataPreserve; URLs are not supported.",
    "unsupported_network_path":"Use a supported local file path; UNC paths are not supported.",
    "file_byte_limit_exceeded":"Use a smaller source within the documented byte limit; do not infer a partial result.",
    "record_limit_exceeded":"Use a smaller source within the documented row limit.",
    "column_limit_exceeded":"Use a source or contract within the documented column limit.",
    "cell_limit_exceeded":"Use a smaller source within the documented total cell limit.",
    "invalid_contract_json":"Check the local contract JSON syntax; do not include private values in support reports.",
    "missing_contract_version":"Set the contract version to integer 1.",
    "missing_key_column":"Declare an exact header name present in both CSV files.",
    "duplicate_key":"Choose a unique key or composite key; the reported record repeats an earlier key. No ambiguous records were paired.",
    "empty_key":"Choose a key whose cells are all nonempty; the reported key field is empty or whitespace only.",
    "duplicate_key_column":"Specify each key column once.",
    "invalid_match_mode":"Choose either exact key columns or explicit positional matching.",
    "decimal_equivalent_not_allowed_on_key":"Use exact comparison for every key column.",
    "ambiguous_delimiter_confirmation_required":"Specify comma, semicolon, tab, or pipe explicitly.",
    "strict_decode_failed":"Select the source encoding explicitly if known, or obtain a correctly encoded export.",
    "unsupported_encoding":"Use UTF-8, UTF-16 LE/BE, or Windows-1252 as documented.",
    "encoding_bom_conflict":"The explicit encoding conflicts with the recognized BOM.",
    "duplicate_header":"Obtain a CSV with unique exact header names; the reported column repeats an earlier header.",
    "invalid_header":"Obtain a CSV with nonempty header names; the reported header is empty or whitespace only.",
    "ragged_record":"Obtain a CSV with the same field count in every record.",
    "blank_line":"A physically blank record is ambiguous; obtain a structurally valid export.",
    "empty_input":"A CSV header record is required.",
    "unterminated_quoted_field":"Obtain a CSV with correctly terminated quoted fields.",
    "trailing_chars_after_quote":"Obtain a CSV with valid quoted-field syntax.",
}

def _assessment(value: bool | None) -> str:
    return "not assessed" if value is None else ("yes" if value else "no")


def to_text(result: Result,*,show_values: bool=False) -> str:
    lines=[f"DataPreserve {result.operation}: {result.status}",f"Analysis complete: {'yes' if result.complete else 'no'}"]
    for side,info in result.interpretation.items():
        delimiter=info.delimiter+(" (explicit)" if info.delimiter_explicit else " (default)")
        lines += [f"{side}: {info.encoding}, delimiter {delimiter}, BOM {info.bom or 'none'}",
                  f"  records {info.data_records}, columns {info.columns}, bytes {info.byte_count}",
                  f"  SHA-256 {info.sha256}",f"  record terminators: {', '.join(info.line_terminators) or 'none'}"]
    if result.policy_fingerprint is not None:
        lines.append(f"Policy SHA-256: {result.policy_fingerprint}")
    if result.operation=="compare":
        lines.extend([f"Matching mode: {result.match_mode or 'undetermined'}",f"Byte equality: {_assessment(result.byte_equal)}",
                      f"Ordered decoded table equality: {_assessment(result.table_equal)}",f"Contract satisfied: {_assessment(result.contract_satisfied)}"])
        if result.match_mode=="position":
            lines.append("Positional matching pairs row numbers, not identities across edits.")
        elif result.match_mode=="key":
            lines.append("Key matching uses exact declared tuples; changed keys may appear as removals/additions.")
        lines.append("Compare does not run preflight risk rules; scan separately.")
    lines.extend(f"{k.replace('_',' ')}: {v}" for k,v in result.counts.items())
    if result.finding_totals:
        lines.append("Findings by code:")
        lines.extend(f"  {code}: {count}" for code,count in sorted(result.finding_totals.items()))
    for f in result.findings:
        coords=f.side
        if f.record is not None:
            coords+=f", record {f.record}, physical lines {f.physical_start_line}-{f.physical_end_line}"
        if f.column is not None:
            coords+=f", column {f.column}"
        if f.after_record is not None:
            coords+=f" -> after record {f.after_record}, physical lines {f.after_physical_start_line}-{f.after_physical_end_line}, column {f.after_column}"
        lines.append(f"[{f.severity}] {f.code} ({coords})")
        if f.allowed is not None:
            lines.append(f"  Allowed by contract: {'yes' if f.allowed else 'no'}")
        if f.cause_tags:
            lines.append(f"  Suspected pattern(s): {', '.join(f.cause_tags)}")
        if f.code in _GUIDANCE:
            lines.append("  "+_GUIDANCE[f.code])
        if show_values:
            for value in f.values:
                d=_display(value)
                lines.append(f"  Value: {d['display']}"+(" (truncated)" if d["truncated"] else ""))
    lines.append(f"Details emitted: {result.emitted_count}; omitted: {result.omitted_count}. Counts include omitted details.")
    if not result.complete:
        lines.append("No complete conclusion: correct the input/interpretation/configuration or operational error.")
    lines.extend(["Scope: local CSV snapshots interpreted with stated settings. No spreadsheet execution,",
                  "automatic repair, or proof of provenance, correctness, or absence of all corruption.",
                  "Hashes are fingerprints, not authenticity guarantees or anonymization.",
                  "Values are escaped/truncated and explicitly included." if show_values else
                  "Values, header names, key strings and paths are omitted. Do not treat hashes as anonymous."])
    return "\n".join(lines)+"\n"
