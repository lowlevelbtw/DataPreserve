"""Exact key or positional comparison; never guesses record identity."""
from __future__ import annotations
import os
from collections.abc import Iterator
from .classify import cause_tags
from .contract import decimals_equivalent,validate_contract_for_keys
from .csv_reader import parse_csv_snapshot
from .model import Contract,IncompleteError,ParseError,Record,Table,SourceSnapshot
from .results import DEFAULT_CONTRACT,Collector,CompareOptions,CompareResult,FileOptions,incomplete,interpretation,observation
from .schema import validate_schema
from .source import read_source_snapshot

def _match_mode(options: CompareOptions,policy: Contract) -> str:
    if bool(options.keys)==options.match_position:
        raise ParseError("invalid_match_mode","Use keys or explicit positional matching.")
    if any(not isinstance(k,str) or not k or not k.strip() for k in options.keys):
        raise ParseError("invalid_key_column","Key column names must be nonempty.")
    if len(set(options.keys))!=len(options.keys):
        raise ParseError("duplicate_key_column","Repeated key column.")
    validate_contract_for_keys(policy,options.keys)
    return "key" if options.keys else "position"

def _index(table: Table,keys: tuple[str,...]) -> dict[tuple[str,...],Record]:
    header_indices={name:i for i,name in enumerate(table.headers)}
    try:
        indices=tuple(header_indices[k] for k in keys)
    except KeyError as exc:
        raise ParseError("missing_key_column","A key column is missing.") from exc
    result={}
    for row in table.rows:
        key=tuple(row.cells[i] for i in indices)
        for index,item in zip(indices,key):
            if not item.strip():
                raise ParseError("empty_key","A record key is empty or whitespace only.",
                                 location=(row.record_number,row.physical_start_line,row.physical_end_line,index+1))
        if key in result:
            raise ParseError("duplicate_key","A record key is not unique.",
                             location=(row.record_number,row.physical_start_line,row.physical_end_line,None))
        result[key]=row
    return result

def _metadata_warnings(table: Table,side: str,collector: Collector) -> None:
    for group in table.case_fold_header_collisions:
        for i in group:
            collector.add(observation("HEADER_CASE_FOLD_COLLISION",side,row=table.header_record,column=i+1,evidence_kind="risk",values=(table.headers[i],)))
    if len(set(table.line_terminators))>1:
        collector.add(observation("MIXED_LINE_TERMINATORS",side,severity="info"))

def _equal_tables(before: Table,after: Table) -> bool:
    return before.headers==after.headers and len(before.rows)==len(after.rows) and all(left.cells==right.cells for left,right in zip(before.rows,after.rows))

def compare_tables(before: Table,after: Table,options: CompareOptions,*,byte_equal: bool|None=None) -> CompareResult:
    """Compare parsed tables; byte equality unknown unless actual comparison supplied."""
    policy=options.contract or DEFAULT_CONTRACT
    files={"before":interpretation(before),"after":interpretation(after)}
    try:
        mode=_match_mode(options,policy)
    except IncompleteError as exc:
        return incomplete("compare",exc.code,options.limits,files=files,side="pair",policy=policy,location=exc.location)
    removed: Iterator[Record]
    added: Iterator[Record]
    pairs: Iterator[tuple[Record,Record]]
    if mode=="key":
        try:
            left_keys=_index(before,options.keys)
        except IncompleteError as exc:
            return incomplete("compare",exc.code,options.limits,files=files,side="before",mode=mode,policy=policy,location=exc.location)
        try:
            right_keys=_index(after,options.keys)
        except IncompleteError as exc:
            return incomplete("compare",exc.code,options.limits,files=files,side="after",mode=mode,policy=policy,location=exc.location)
        left_common=tuple(k for k in left_keys if k in right_keys)
        right_common=tuple(k for k in right_keys if k in left_keys)
        row_order_changed=left_common!=right_common
        removed=(r for k,r in left_keys.items() if k not in right_keys)
        added=(r for k,r in right_keys.items() if k not in left_keys)
        pairs=((left_keys[k],right_keys[k]) for k in left_common)
    else:
        row_order_changed=False
        removed=iter(before.rows[len(after.rows):])
        added=iter(after.rows[len(before.rows):])
        pairs=zip(before.rows,after.rows)
    collector=Collector(options.limits.max_detail_findings)
    _metadata_warnings(before,"before",collector)
    _metadata_warnings(after,"after",collector)
    schema_violations=validate_schema(before,policy,"before",options.limits,collector)+validate_schema(after,policy,"after",options.limits,collector)
    old_columns={name:i for i,name in enumerate(before.headers)}
    new_columns={name:i for i,name in enumerate(after.headers)}
    old_common=tuple(name for name in before.headers if name in new_columns)
    new_common=tuple(name for name in after.headers if name in old_columns)
    column_order_changed=old_common!=new_common
    counts={"matched_rows":0,"added_rows":0,"removed_rows":0,"added_columns":0,
            "removed_columns":0,"changed_cells":0,"allowed_cell_changes":0,
            "disallowed_cell_changes":0,"row_order_changed":row_order_changed,
            "column_order_changed":column_order_changed,"schema_violations":schema_violations}
    for name,i in old_columns.items():
        if name not in new_columns:
            counts["removed_columns"]+=1
            collector.add(observation("COLUMN_REMOVED","before",row=before.header_record,column=i+1,severity="error",allowed=False,values=(name,)))
    for name,i in new_columns.items():
        if name not in old_columns:
            counts["added_columns"]+=1
            collector.add(observation("COLUMN_ADDED","after",row=after.header_record,column=i+1,severity="error",allowed=False,values=(name,)))
    for row in removed:
        counts["removed_rows"]+=1
        collector.add(observation("ROW_REMOVED","before",row=row,severity="error",allowed=False))
    for row in added:
        counts["added_rows"]+=1
        collector.add(observation("ROW_ADDED","after",row=row,severity="error",allowed=False))
    if row_order_changed:
        collector.add(observation("ROW_ORDER_CHANGED","pair",allowed=policy.allow_row_reorder,severity="info" if policy.allow_row_reorder else "error"))
    if column_order_changed:
        collector.add(observation("COLUMN_ORDER_CHANGED","pair",allowed=policy.allow_column_reorder,severity="info" if policy.allow_column_reorder else "error"))
    common_columns=tuple((old_columns[name],new_columns[name],policy.columns.get(name)) for name in old_common)
    for old_row,new_row in pairs:
        counts["matched_rows"]+=1
        for left,right,spec in common_columns:
            old,new=old_row.cells[left],new_row.cells[right]
            if old==new:
                continue
            allowed=bool(spec is not None and spec.comparison=="decimal-equivalent" and decimals_equivalent(old,new,max_chars=options.limits.max_numeric_chars))
            counts["changed_cells"]+=1
            counts["allowed_cell_changes" if allowed else "disallowed_cell_changes"]+=1
            collector.add(observation("CELL_CHANGED","pair",row=old_row,column=left+1,after_row=new_row,after_column=right+1,
                                      severity="info" if allowed else "error",allowed=allowed,
                                      cause_tags=cause_tags(old,new,max_numeric_chars=options.limits.max_numeric_chars),values=(old,new)))
    satisfied=not(schema_violations or counts["added_rows"] or counts["removed_rows"] or counts["added_columns"] or counts["removed_columns"]
                  or counts["disallowed_cell_changes"] or row_order_changed and not policy.allow_row_reorder
                  or column_order_changed and not policy.allow_column_reorder)
    table_equal=_equal_tables(before,after)
    if byte_equal is False and table_equal:
        collector.add(observation("BYTES_CHANGED_TABLE_EQUAL","pair",severity="info",allowed=True))
    return collector.report("compare","contract_satisfied" if satisfied else "contract_violated",files,counts,mode=mode,policy=policy,
                            byte_equal=byte_equal,table_equal=table_equal,contract_satisfied=satisfied)

def _parse(snapshot: SourceSnapshot,file: FileOptions,options: CompareOptions) -> Table:
    return parse_csv_snapshot(snapshot,encoding=file.encoding,delimiter=file.delimiter,delimiter_explicit=file.delimiter_explicit,limits=options.limits)

def compare_files(before: str|os.PathLike[str],after: str|os.PathLike[str],options: CompareOptions) -> CompareResult:
    policy=options.contract or DEFAULT_CONTRACT
    try:
        mode=_match_mode(options,policy)
    except IncompleteError as exc:
        return incomplete("compare",exc.code,options.limits,side="pair",policy=policy,location=exc.location)
    try:
        old_snapshot=read_source_snapshot(before,max_bytes=options.limits.max_file_bytes,limits=options.limits)
        old_table=_parse(old_snapshot,options.before,options)
    except IncompleteError as exc:
        return incomplete("compare",exc.code,options.limits,side="before",policy=policy,mode=mode,location=exc.location)
    try:
        new_snapshot=read_source_snapshot(after,max_bytes=options.limits.max_file_bytes,limits=options.limits)
        new_table=_parse(new_snapshot,options.after,options)
    except IncompleteError as exc:
        return incomplete("compare",exc.code,options.limits,side="after",policy=policy,mode=mode,files={"before":interpretation(old_table)},location=exc.location)
    return compare_tables(old_table,new_table,options,byte_equal=old_snapshot.raw_bytes==new_snapshot.raw_bytes)
