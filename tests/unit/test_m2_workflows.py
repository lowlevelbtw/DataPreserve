"""M2 regression and historical fixture expectations."""
from dataclasses import replace
from contextlib import redirect_stdout,redirect_stderr
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from datapreserve import CompareOptions,FileOptions,Delimiter,Limits,ScanOptions,compare_files,compare_tables,scan_file,load_csv_file,parse_contract_bytes
from datapreserve.cli import main
from datapreserve.classify import cause_tags,risk_codes
from datapreserve.report import to_dict,to_json,to_text
ROOT=Path(__file__).resolve().parents[2]
FIXTURES=ROOT/"fixtures"

class TestM2Fixtures(unittest.TestCase):
    def test_all_58(self):
        cases=json.loads((FIXTURES/"index.json").read_text())["cases"]
        self.assertEqual(len(cases),58)
        counters={
            "C01_zero":{"changed_cells":1,"allowed_cell_changes":0},
            "C02_precision":{"changed_cells":1},
            "C03_quote":{"changed_cells":0},
            "C04_delete":{"removed_rows":1,"changed_cells":0},
            "C06_keychange":{"removed_rows":1,"added_rows":1,"changed_cells":0},
            "C07_headeronly":{"matched_rows":0},
            "C08_reorder":{"row_order_changed":True,"changed_cells":0},
            "C09_unicode":{"changed_cells":1},
            "C10_emptyquote":{"changed_cells":0},
            "C11_decimal":{"changed_cells":1,"allowed_cell_changes":1},
            "C12_decimalstrict":{"changed_cells":1,"disallowed_cell_changes":1},
            "C15_encoding":{"changed_cells":0},
            "C16_whitespace":{"changed_cells":1},
            "C17_composite":{"changed_cells":0},
            "C20_columnreorder":{"column_order_changed":True,"changed_cells":0},
            "K08_invalid_equal":{"schema_violations":2,"changed_cells":0},
            "K09_reorder_allowed":{"row_order_changed":True,"changed_cells":0},
            "K01_length":{"schema_violations":1,"risk_findings":1},
            "K02_required":{"schema_violations":2},
            "K03_integer":{"schema_violations":1},
            "K07_missingcolumn":{"schema_violations":1},
        }
        tags={"C01_zero":"LEADING_ZERO_LOSS","C02_precision":"PRECISION_LOSS_PATTERN","C13_date":"DATE_LIKE_CHANGE","C14_exponent":"SCI_NOTATION_SHAPE_CHANGED"}
        for case in cases:
            with self.subTest(case=case["id"]):
                argv=[case["operation"],str(FIXTURES/case["before"])]
                if case["operation"]=="compare":
                    argv.append(str(FIXTURES/case["after"]))
                for key,value in case["options"].items():
                    flag="--"+key.replace("_","-")
                    if key=="contract":
                        argv += [flag,str(FIXTURES/value)]
                    elif isinstance(value,list):
                        for item in value:
                            argv += [flag,item]
                    else:
                        argv += [flag,value]
                out,err=io.StringIO(),io.StringIO()
                with redirect_stdout(out),redirect_stderr(err):
                    code=main(argv+["--format","json"])
                self.assertEqual(err.getvalue(),"")
                report=json.loads(out.getvalue())
                self.assertEqual(report["status"],case["expected_status"])
                expected={"no_findings":0,"findings":1,"contract_satisfied":0,"contract_violated":1,"incomplete":2}[case["expected_status"]]
                self.assertEqual(code,expected)
                self.assertEqual(report["complete"],expected!=2)
                self.assertTrue(set(case["required_codes"]).issubset(report["finding_totals"]))
                for key,value in counters.get(case["id"],{}).items():
                    self.assertEqual(report["counts"][key],value)
                if case["id"] in tags:
                    self.assertTrue(any(tags[case["id"]] in f["cause_tags"] for f in report["findings"]))
                if case["id"] in {"C03_quote","C10_emptyquote","C15_encoding"}:
                    self.assertFalse(report["byte_equal"])
                    self.assertTrue(report["table_equal"])
                if case["id"]=="K08_invalid_equal":
                    self.assertTrue(report["table_equal"])
                    self.assertFalse(report["contract_satisfied"])
                if expected==2:
                    self.assertIsNone(report["table_equal"])
                    self.assertIsNone(report["contract_satisfied"])

class TestM2Functional(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def write(self,name,raw):
        path=self.root/name
        path.write_bytes(raw)
        return path

    def test_relative_common_order(self):
        a=self.write("a.csv",b"id,left,right\na,1,A\nb,2,B\nc,3,C\n")
        b=self.write("b.csv",b"new,id,right,left\nX,d,D,4\nX,a,A,1\nX,c,C,3\n")
        r=compare_files(a,b,CompareOptions(keys=("id",)))
        self.assertEqual((r.counts["changed_cells"],r.counts["removed_rows"],r.counts["added_rows"],r.counts["added_columns"]),(0,1,1,1))
        self.assertFalse(r.counts["row_order_changed"])
        self.assertTrue(r.counts["column_order_changed"])

    def test_position(self):
        a=self.write("a.csv",b"id,value\na,x\nb,y\n")
        b=self.write("b.csv",b"id,value\nb,y\na,x\n")
        r=compare_files(a,b,CompareOptions(match_position=True))
        self.assertEqual(r.counts["changed_cells"],4)
        self.assertFalse(r.counts["row_order_changed"])
        self.assertIn("not identities",to_text(r))
        self.assertIsNone(compare_files(a,b,CompareOptions()).contract_satisfied)
        self.assertIsNone(compare_files(a,b,CompareOptions(keys=("id",),match_position=True)).contract_satisfied)

    def test_composite(self):
        a=self.write("a.csv",b"left,right,value\na|b,c,x\na,b|c,y\n")
        b=self.write("b.csv",b"right,left,value\nc,a|b,x\nb|c,a,y\n")
        policy=parse_contract_bytes(b'{"version":1,"allow_column_reorder":true}')
        r=compare_files(a,b,CompareOptions(keys=("left","right"),contract=policy))
        self.assertTrue(r.contract_satisfied)
        self.assertEqual(r.counts["matched_rows"],2)
        self.assertEqual(r.counts["changed_cells"],0)
        self.assertFalse(r.table_equal)

    def test_whitespace_key(self):
        a=self.write("a.csv",b"id,value\n a,x\na,y\n")
        self.assertTrue(compare_files(a,a,CompareOptions(keys=("id",))).contract_satisfied)
        b=self.write("b.csv",b"id,value\n  ,x\n")
        self.assertEqual(compare_files(b,a,CompareOptions(keys=("id",))).status,"incomplete")

    def test_schema_and_decimal(self):
        a=self.write("a.csv",b"id,value\na,-0.00\nb,12345678901234567890.00\n")
        b=self.write("b.csv",b"id,value\na,+0\nb,12345678901234567890\n")
        p=parse_contract_bytes(b'{"version":1,"columns":{"value":{"type":"decimal","comparison":"decimal-equivalent"}}}')
        r=compare_files(a,b,CompareOptions(keys=("id",),contract=p))
        self.assertTrue(r.contract_satisfied)
        self.assertEqual(r.counts["allowed_cell_changes"],2)
        self.assertFalse(r.table_equal)
        c=self.write("c.csv",b"id,value\na,\n")
        self.assertEqual(scan_file(c,ScanOptions(contract=p)).counts["schema_violations"],1)

    def test_coordinates(self):
        a=self.write("a.csv",b"ID,id,value\n1,2,\"part\nline\"\n2,3,001\n")
        r=scan_file(a)
        self.assertEqual([(f.column,f.values) for f in r.findings if f.code=="HEADER_CASE_FOLD_COLLISION"],[(1,("ID",)),(2,("id",))])
        z=next(f for f in r.findings if f.code=="SCAN_LEADING_ZERO")
        self.assertEqual((z.record,z.physical_start_line,z.physical_end_line,z.column),(3,4,4,3))
        b=self.write("b.csv",b"id,name\na,old\nb,y\n")
        c=self.write("c.csv",b"name,id\ny,b\nnew,a\n")
        d=next(f for f in compare_files(b,c,CompareOptions(keys=("id",))).findings if f.code=="CELL_CHANGED")
        self.assertEqual((d.record,d.column,d.after_record,d.after_column),(2,2,3,1))

    def test_truncation(self):
        a=self.write("a.csv",b"id,value\n"+b"".join(f"r{i},001\n".encode() for i in range(1500)))
        r=scan_file(a,ScanOptions(limits=replace(Limits(),max_detail_findings=17)))
        self.assertEqual((r.emitted_count,r.omitted_count,r.finding_totals["SCAN_LEADING_ZERO"]),(17,1483,1500))
        self.assertEqual([f.record for f in r.findings],list(range(2,19)))
        self.assertEqual(r.exit_code,1)

    def test_redacted_and_value_display(self):
        marker="PRIVATE_MARKER"
        a=self.write("secret-file.csv",f"{marker},data\nkey,\"{marker}\r\"\n".encode())
        b=self.write("b.csv",f"{marker},data\nkey,new\n".encode())
        r=compare_files(a,b,CompareOptions(match_position=True))
        for report in (to_json(r),to_text(r)):
            self.assertNotIn(marker,report)
            self.assertNotIn("secret-file",report)
        d=next(f for f in to_dict(r,show_values=True)["findings"] if f["code"]=="CELL_CHANGED")
        self.assertIn(marker,d["values"][0]["display"])
        self.assertNotIn("\r",d["values"][0]["display"])

    def test_risks_and_patterns(self):
        for v in ("0","1.5","NA","a1","१२३"):
            self.assertEqual(risk_codes(v),())
        for v in ("SEP1","SEPT1","1-September","1/2","2025-12-31"):
            self.assertIn("SCAN_DATE_LIKE",risk_codes(v))
        self.assertNotIn("SCAN_LONG_NUMBER",risk_codes("0000000000000001"))
        self.assertIn("SCAN_LONG_NUMBER",risk_codes("-0001234567890123456"))
        for v in ("=1"," +1"," \ttext","＠text"):
            self.assertIn("SCAN_FORMULA",risk_codes(v))
        self.assertIn("SCAN_CONTROL",risk_codes("x\u200fy"))
        self.assertIn("SCAN_REPLACEMENT",risk_codes("x\ufffd"))
        self.assertIn("LEADING_ZERO_LOSS",cause_tags("000","0"))
        self.assertIn("PRECISION_LOSS_PATTERN",cause_tags("1234567890123456","1234567890123450"))
        self.assertIn("DECIMAL_REPRESENTATION",cause_tags("-0.00","0"))
        self.assertIn("REPLACEMENT_APPEARED",cause_tags("x","x\ufffd"))
        self.assertEqual(cause_tags("a","b"),("UNCLASSIFIED",))

    def test_mixed_and_pure_equality(self):
        a=self.write("a.csv",b"id,value\r\na,x\nb,y\r")
        r=scan_file(a)
        self.assertEqual(r.status,"no_findings")
        self.assertIn("MIXED_LINE_TERMINATORS",r.finding_totals)
        t=load_csv_file(a)
        r=compare_tables(t,t,CompareOptions(keys=("id",)))
        self.assertIsNone(r.byte_equal)
        self.assertTrue(r.table_equal)

    def test_cli_exclusive_output(self):
        a=self.write("a.csv",b"id,value\na,001\n")
        raw=a.read_bytes()
        out=self.root/"report.json"
        command=[sys.executable,"-m","datapreserve","scan",str(a),"--format","json"]
        env={**os.environ,"PYTHONPATH":str(ROOT/"src")}
        def run(*args):
            return subprocess.run(command+list(args),capture_output=True,env=env,text=True)
        first=run("--output",str(out))
        self.assertEqual(first.returncode,1)
        self.assertEqual(first.stdout,"")
        self.assertEqual(json.loads(out.read_text())["status"],"findings")
        self.assertEqual(run("--output",str(out)).returncode,2)
        self.assertEqual(run("--output",str(a)).returncode,2)
        self.assertEqual(a.read_bytes(),raw)
        bad=run("--PRIVATE_MARKER")
        self.assertEqual(bad.returncode,2)
        self.assertNotIn("PRIVATE_MARKER",bad.stderr)

    def test_encoding_delimiter(self):
        a=self.write("a.csv",b"id;value\na;test\n")
        self.assertEqual(scan_file(a).status,"incomplete")
        f=FileOptions(delimiter=Delimiter.SEMICOLON,delimiter_explicit=True)
        self.assertEqual(scan_file(a,ScanOptions(file=f)).status,"no_findings")
        b=self.write("b.csv","id,value\na,test\n".encode("utf-16"))
        r=compare_files(a,b,CompareOptions(before=f,keys=("id",)))
        self.assertTrue(r.contract_satisfied)
        self.assertTrue(r.table_equal)
        self.assertFalse(r.byte_equal)
