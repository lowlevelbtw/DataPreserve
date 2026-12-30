"""User-facing acceptance regressions through the actual CLI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestM4Workflow(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def cli(self, *args, seed="1"):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONHASHSEED=seed,
                   PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "datapreserve", *map(str, args)],
                              cwd=self.root, env=env, capture_output=True, timeout=20)

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_missing_source_and_command_help_is_actionable_without_private_args(self):
        missing = self.root / "SECRET_PRIVATE_PATH.csv"
        result = self.cli("scan", missing)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"exists and is readable", result.stdout)
        self.assertNotIn(b"SECRET_PRIVATE_PATH", result.stdout + result.stderr)
        invalid = self.cli("compare", "--SECRET_ARGUMENT")
        self.assertEqual(invalid.returncode, 2)
        self.assertIn(b"datapreserve compare --help", invalid.stderr)
        self.assertNotIn(b"SECRET_ARGUMENT", invalid.stdout + invalid.stderr)
        for option in (b"Original CSV", b"Independently exported", b"Local JSON preservation contract"):
            self.assertIn(option, self.cli("compare", "--help").stdout)

    def test_invalid_contract_does_not_describe_unselected_match_mode(self):
        sample = self.write("sample.csv", b"id,value\na,x\n")
        missing = self.root / "missing-contract.json"
        for args, expected, unexpected in (
            (("--match", "position"), b"Positional matching pairs", b"Key matching uses"),
            (("--key", "id"), b"Key matching uses", b"Positional matching pairs"),
        ):
            with self.subTest(args=args):
                invalid = self.cli("compare", sample, sample, *args, "--contract", missing)
                self.assertEqual(invalid.returncode, 2)
                self.assertIn(b"Matching mode: undetermined", invalid.stdout)
                self.assertNotIn(expected, invalid.stdout)
                self.assertNotIn(unexpected, invalid.stdout)
                valid = self.cli("compare", sample, sample, *args)
                self.assertEqual(valid.returncode, 0)
                self.assertIn(expected, valid.stdout)
                self.assertNotIn(unexpected, valid.stdout)

    def test_ragged_multiline_coordinates_and_redaction(self):
        path = self.write("private.csv", b'id,value\n' + b'a,x\n' * 5000
                          + b'"SECRET_CANARY\nLINE",x,extra\n')
        result = self.cli("scan", path, "--format", "json")
        self.assertEqual(result.returncode, 2)
        finding = json.loads(result.stdout)["findings"][0]
        self.assertEqual((finding["code"], finding["record"],
                          finding["physical_start_line"], finding["physical_end_line"]),
                         ("ragged_record", 5002, 5002, 5003))
        self.assertNotIn(b"SECRET_CANARY", result.stdout + result.stderr)
        text = self.cli("scan", path)
        self.assertIn(b"record 5002, physical lines 5002-5003", text.stdout)
        other = self.write("before.csv", b"id,value\na,x\n")
        compare = self.cli("compare", other, path, "--key", "id", "--format", "json")
        self.assertEqual(compare.returncode, 2)
        self.assertEqual(json.loads(compare.stdout)["findings"][0]["side"], "after")
        self.assertEqual(json.loads(compare.stdout)["findings"][0]["record"], 5002)

    def test_corruption_and_unchanged_control_deterministic_and_read_only(self):
        prior = self.write("before.csv", b"record_id,postal,account\na,001234,12345678901234567\n")
        changed = self.write("after.csv", b"record_id,postal,account\na,1234,12345678901234500\n")
        control = self.write("unchanged.csv", prior.read_bytes())
        hashes = {p: hashlib.sha256(p.read_bytes()).digest() for p in (prior, changed, control)}
        args = ("compare", prior, changed, "--key", "record_id", "--format", "json")
        outputs = []
        for seed in ("0", "42", "73091"):
            result = self.cli(*args, seed=seed)
            self.assertEqual(result.returncode, 1)
            outputs.append(result.stdout)
            report = json.loads(result.stdout)
            self.assertEqual(report["counts"]["changed_cells"], 2)
            self.assertEqual({tag for f in report["findings"] for tag in f["cause_tags"]},
                             {"LEADING_ZERO_LOSS", "DECIMAL_REPRESENTATION", "PRECISION_LOSS_PATTERN"})
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[0], outputs[2])
        passed = self.cli("compare", prior, control, "--key", "record_id", "--format", "json")
        self.assertEqual(passed.returncode, 0)
        self.assertTrue(json.loads(passed.stdout)["contract_satisfied"])
        self.assertEqual({p: hashlib.sha256(p.read_bytes()).digest() for p in hashes}, hashes)
        self.assertEqual(set(self.root.iterdir()), set(hashes))

    def test_alignment_and_header_diagnostics_are_actionable_and_redacted(self):
        good = self.write("good.csv", b"id,part,notes\n1,a,ok\n")
        cases = (
            ("duplicate_key", b'id,part,notes\nSECRET_KEY,a,"first\nrow"\n2,b,ok\nSECRET_KEY,a,"repeat\nrow"\n',
             ("id", "part"), (4, 5, 6, None)),
            ("empty_key", b'id,part,notes\nSECRET_KEY,a,"first\nrow"\n2, ,"empty\ncomponent"\n',
             ("id", "part"), (3, 4, 5, 2)),
            ("duplicate_header", b'id,SECRET_HEADER,SECRET_HEADER\n1,a,b\n',
             ("id",), (1, 1, 1, 3)),
            ("invalid_header", b'id,"SECRET_HEADER\ncontinued",   \n1,a,b\n',
             ("id",), (1, 1, 2, 3)),
            ("duplicate_header", b'id,"SECRET_HEADER\ncontinued","SECRET_HEADER\ncontinued"\n1,a,b\n',
             ("id",), (1, 1, 3, 3)),
            # Preserve invalid-header precedence even if a duplicate appears earlier.
            ("invalid_header", b'id,id, \n1,a,b\n', ("id",), (1, 1, 1, 3)),
            ("duplicate_key", b'id,part,notes\nSECRET_KEY,a,ok\nSECRET_KEY,b,ok\n',
             ("id",), (3, 3, 3, None)),
        )
        for code, payload, keys, expected in cases:
            bad = self.write("SECRET_PATH.csv", payload)
            self.addCleanup(bad.unlink, missing_ok=True)
            args = tuple(arg for key in keys for arg in ("--key", key))
            for side in ("before", "after"):
                with self.subTest(code=code, side=side, expected=expected):
                    paths = (bad, good) if side == "before" else (good, bad)
                    result = self.cli("compare", *paths, *args, "--format", "json")
                    self.assertEqual(result.returncode, 2)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["status"], "incomplete")
                    self.assertFalse(report["complete"])
                    for flag in ("byte_equal", "table_equal", "contract_satisfied"):
                        self.assertIsNone(report[flag])
                    finding, = report["findings"]
                    self.assertEqual((finding["code"], finding["side"]), (code, side))
                    self.assertEqual(tuple(finding[k] for k in ("record", "physical_start_line",
                                     "physical_end_line", "column")), expected)
                    text = self.cli("compare", *paths, *args)
                    self.assertEqual(text.returncode, 2)
                    record, first, last, column = expected
                    coords = f"{side}, record {record}, physical lines {first}-{last}"
                    if column is not None:
                        coords += f", column {column}"
                    self.assertIn(coords.encode(), text.stdout)
                    shown = self.cli("compare", *paths, *args, "--format", "json", "--show-values")
                    self.assertEqual(shown.returncode, 2)
                    self.assertEqual(shown.stdout, result.stdout)
                    for output in (result.stdout + result.stderr, text.stdout + text.stderr):
                        for private in (b"SECRET_KEY", b"SECRET_HEADER", b"SECRET_PATH"):
                            self.assertNotIn(private, output)
            if code in ("duplicate_header", "invalid_header"):
                with self.subTest(code=code, side="scan", expected=expected):
                    result = self.cli("scan", bad, "--format", "json")
                    self.assertEqual(result.returncode, 2)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["status"], "incomplete")
                    self.assertFalse(report["complete"])
                    finding, = report["findings"]
                    self.assertEqual(finding["code"], code)
                    self.assertEqual(tuple(finding[k] for k in ("record", "physical_start_line",
                                     "physical_end_line", "column")), expected)

    def test_missing_key_has_no_invented_location_and_valid_control_passes(self):
        original = self.write("good.csv", b"id,part\n1,a\n1,b\n")
        result = self.cli("compare", original, original, "--key", "missing", "--format", "json")
        self.assertEqual(result.returncode, 2)
        finding, = json.loads(result.stdout)["findings"]
        self.assertEqual(finding["code"], "missing_key_column")
        for field in ("record", "physical_start_line", "physical_end_line", "column"):
            self.assertIsNone(finding[field])
        passed = self.cli("compare", original, original, "--key", "id", "--key", "part", "--format", "json")
        self.assertEqual(passed.returncode, 0)
        self.assertTrue(json.loads(passed.stdout)["contract_satisfied"])

    def test_closed_stdout_consumer_returns_documented_operational_exit(self):
        original = self.write("original.csv", b"id,amount\nx,001\n")
        before = original.read_bytes()
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
        reader, writer = os.pipe()
        os.close(reader)
        try:
            result = subprocess.run([sys.executable, "-m", "datapreserve", "scan",
                                     str(original), "--format", "json"],
                                    cwd=self.root, env=env, stdout=writer,
                                    stderr=subprocess.PIPE, timeout=20)
        finally:
            os.close(writer)
        self.assertEqual(result.returncode, 3)
        self.assertEqual(result.stderr, b"")
        self.assertEqual(original.read_bytes(), before)
