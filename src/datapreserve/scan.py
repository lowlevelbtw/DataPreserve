"""Pure hazard scan and public file entry point."""
from __future__ import annotations
import os
from itertools import chain
from .classify import risk_codes
from .csv_reader import load_csv_file
from .model import IncompleteError,Table
from .results import DEFAULT_CONTRACT,Collector,ScanOptions,ScanResult,incomplete,interpretation,observation
from .schema import validate_schema

def scan_table(table: Table,options: ScanOptions=ScanOptions()) -> ScanResult:
    policy=options.contract or DEFAULT_CONTRACT
    collector=Collector(options.limits.max_detail_findings)
    for group in table.case_fold_header_collisions:
        for index in group:
            collector.add(observation("HEADER_CASE_FOLD_COLLISION","before",row=table.header_record,column=index+1,severity="warning",evidence_kind="risk",values=(table.headers[index],)))
    if len(set(table.line_terminators))>1:
        collector.add(observation("MIXED_LINE_TERMINATORS","before",severity="info"))
    risks=sum(len(group) for group in table.case_fold_header_collisions)
    for row in chain((table.header_record,),table.rows):
        for col,value in enumerate(row.cells,1):
            for code in risk_codes(value):
                risks+=1
                collector.add(observation(code,"before",row=row,column=col,evidence_kind="risk",values=(value,)))
    violations=validate_schema(table,policy,"before",options.limits,collector)
    return collector.report("scan","findings" if risks or violations else "no_findings",{"before":interpretation(table)},
                            {"risk_findings":risks,"schema_violations":violations},policy=policy)

def scan_file(path: str|os.PathLike[str],options: ScanOptions=ScanOptions()) -> ScanResult:
    try:
        table=load_csv_file(path,encoding=options.file.encoding,delimiter=options.file.delimiter,
                            delimiter_explicit=options.file.delimiter_explicit,limits=options.limits)
    except IncompleteError as exc:
        return incomplete("scan",exc.code,options.limits,policy=options.contract or DEFAULT_CONTRACT,location=exc.location)
    return scan_table(table,options)
