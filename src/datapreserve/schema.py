"""Independent schema checks on each parsed table."""
from __future__ import annotations
from .contract import is_valid_bounded_decimal,is_valid_bounded_integer
from .limits import Limits
from .model import Contract,Table
from .results import Collector,observation

def validate_schema(table: Table,contract: Contract,side: str,limits: Limits,collector: Collector) -> int:
    violations=0
    columns={name:i for i,name in enumerate(table.headers)}
    for name,spec in contract.columns.items():
        index=columns.get(name)
        if index is None:
            violations+=1
            collector.add(observation("SCHEMA_COLUMN_MISSING",side,row=table.header_record,severity="error",allowed=False,values=(name,)))
            continue
        for row in table.rows:
            value=row.cells[index]
            codes=[]
            if spec.required and value=="":
                codes.append("SCHEMA_REQUIRED")
            if spec.length is not None and len(value)!=spec.length:
                codes.append("SCHEMA_LENGTH")
            if spec.type=="integer" and not is_valid_bounded_integer(value,max_chars=limits.max_numeric_chars):
                codes.append("SCHEMA_INTEGER")
            if spec.type=="decimal" and not is_valid_bounded_decimal(value,max_chars=limits.max_numeric_chars):
                codes.append("SCHEMA_DECIMAL")
            for code in codes:
                violations+=1
                collector.add(observation(code,side,row=row,column=index+1,severity="error",allowed=False,values=(value,)))
    return violations
