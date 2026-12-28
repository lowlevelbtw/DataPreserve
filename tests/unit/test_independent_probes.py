"""Independent M1 review. Run against extracted r02: PYTHONPATH=src python /path/independent_probes.py.
The two failing budget tests and mixed-path lexical test reproduce outstanding findings.
No source code of the submitted project is changed.
"""
import csv
import hashlib
import io
import random
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path, PureWindowsPath
from types import MappingProxyType

from datapreserve import (
    DEFAULT_LIMITS, Delimiter, Contract, ColumnSpec, IncompleteError,
    ContractError, LimitExceededError, SourceError, decode_bytes,
    parse_csv_text, parse_csv_snapshot, read_source_snapshot, load_csv_file,
    is_valid_bounded_integer, is_valid_bounded_decimal, decimals_equivalent,
    parse_contract_bytes,
)
from datapreserve.source import _validate_local_path

class IndependentReview(unittest.TestCase):
    def test_generated_corpus(self):
        r = random.Random(417628)
        def parse(text, d):
            raw = text.encode("utf-8")
            return parse_csv_text(decode_bytes(raw), byte_count=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(), delimiter=d,
                delimiter_explicit=True)
        for i in range(3500):
            d = r.choice(list(Delimiter))
            headers = ["h" + str(j) for j in range(r.randrange(1, 8))]
            alphabet = 'a b\r\n"' + d.value + '\t𐐷é\u0301\u2028'
            table = [headers] + [
                ["".join(r.choices(alphabet, k=r.randrange(22))) for _ in headers]
                for _ in range(r.randrange(6))]
            def quote(s):
                return '"' + s.replace('"', '""') + '"'
            text = "".join(d.value.join(map(quote,row)) +
                (r.choice(["\n","\r","\r\n"]) if j < len(table)-1 or r.choice([True,False]) else "")
                for j,row in enumerate(table))
            with self.subTest(valid=i):
                t = parse(text,d)
                self.assertEqual([t.headers,*[x.cells for x in t.rows]], [tuple(x) for x in table])
                self.assertEqual(list(csv.reader(io.StringIO(text,newline=""),delimiter=d.value,strict=True)),table)
        for i in range(2000):
            d = r.choice(list(Delimiter))
            sep = d.value
            pre = "".join(r.choices("abcdef012345é",k=r.randrange(1,25)))
            invalid = r.choice([pre+'"x','"'+pre,'"'+pre+'"x',
                pre+sep+'x'+sep+'extra',pre+sep+'"unterminated'])
            text = "id"+sep+"value\n"+(invalid if invalid.count(sep)>=2 else "id"+sep+invalid)
            with self.subTest(malformed=i):
                with self.assertRaises(IncompleteError):
                    parse(text,d)
    def test_prior_regressions(self):
        for w in ['\n','\r','\r\n','\t','\v','\f','\u00a0','\u2028','\u2029','\x00',' ','\u2003','\u200b']:
            for v in ('1'+w,w+'1','1'+w+'2'):
                self.assertFalse(is_valid_bounded_integer(v))
                self.assertFalse(is_valid_bounded_decimal(v))
                self.assertFalse(decimals_equivalent(v,'1'))
        for val in [
            b'{"version":1,"columns":{"a":{"type":"text","length":null}}}',
            b'{"version":1,"columns":{"\\ud800":{"type":"text"}}}',
            b'{"version":1,"columns":{"a\\u0000b":{"type":"text"}}}',
            b'{"version":1,"columns":{"a":{"type":"text","length":0,"required":true}}}'
        ]:
            with self.assertRaises(ContractError):
                parse_contract_bytes(val)
        backing = {}
        c = Contract(1,MappingProxyType(backing),False,False,'')
        backing['a'] = ColumnSpec('text')
        self.assertFalse(c.columns)
    def test_snapshot_respects_smaller_budget(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'input.csv'
            p.write_bytes(b'id,value\nabc,hello\n')
            snapshot = read_source_snapshot(p)
            tiny = replace(DEFAULT_LIMITS,max_file_bytes=8)
            with self.assertRaises(LimitExceededError):
                load_csv_file(p,limits=tiny)
            with self.assertRaises(LimitExceededError):
                parse_csv_snapshot(snapshot,limits=tiny)
    def test_text_respects_smaller_budget(self):
        raw = b'id,value\nabc,hello\n'
        tiny = replace(DEFAULT_LIMITS,max_file_bytes=8)
        with self.assertRaises(LimitExceededError):
            parse_csv_text(decode_bytes(raw),byte_count=len(raw),sha256=hashlib.sha256(raw).hexdigest(),limits=tiny)
    def test_unc_mixed_slashes_lexical_only(self):
        for path in ["/\\server/share/x","\\/server/share/x"]:
            with self.subTest(path=path):
                self.assertTrue(PureWindowsPath(path).drive.startswith("\\\\"))
                with self.assertRaises(SourceError):
                    _validate_local_path(path)
if __name__ == "__main__":
    unittest.main(verbosity=2)
