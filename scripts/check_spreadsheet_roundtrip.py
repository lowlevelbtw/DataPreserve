"""Optional synthetic CSV -> Calc XLSX -> CSV diagnostic; not a runtime dependency."""
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    "record_id,postal_code,large_integer,date_like,scientific,numeric_text,unicode_text\n"
    "r1,001234,9007199254740993,03/04/2025,1E5,1.2300,किताब\n"
    "r2,000007,12345678901234567890,12/31/2025,2E-4,0.000,नमस्ते\n"
).encode("utf-8")
FILTER = "Text - txt - csv (StarCalc):"
AUTO = "44,34,76,1,,1033,false,true,true,false,false,0,false,false,true"
TEXT = "44,34,76,1,1/2/2/2/3/2/4/2/5/2/6/2/7/2,1033,true,false,true,false,false,0,false,false,false"


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.reader(handle, strict=True))


def compare_original_and_export(original, exported, *, preserve):
    before, after = read_table(original), read_table(exported)
    assert before[0] == after[0] and len(before) == len(after)
    assert all(len(row) == len(before[0]) for row in before + after)
    assert [r[0] for r in before] == [r[0] for r in after]
    expected = {
        (i, j)
        for i, (a, b) in enumerate(zip(before, after), 1)
        for j, (x, y) in enumerate(zip(a, b), 1)
        if x != y
    }
    result = subprocess.run(
        [sys.executable, "-m", "datapreserve", "compare", str(original), str(exported),
         "--key", "record_id", "--format", "json"],
        cwd=ROOT, capture_output=True, text=True, timeout=30, check=False,
    )
    report = json.loads(result.stdout)
    assert result.returncode == (0 if preserve else 1)
    assert report["complete"] and report["contract_satisfied"] == preserve
    assert report["counts"]["changed_cells"] == len(expected)
    observed = {(f["record"], f["column"]) for f in report["findings"]
                if f["code"] == "CELL_CHANGED"}
    assert observed == expected and report["omitted_count"] == 0
    if preserve:
        assert not expected and report["table_equal"]
    else:
        assert (2, 2) in expected and (3, 2) in expected
        assert any("LEADING_ZERO_LOSS" in f["cause_tags"] for f in report["findings"])
        # If this actual external app changes date or exponent columns,
        # the new diagnostic hints must accompany the exact changed cells.
        for f in report["findings"]:
            if f["code"] != "CELL_CHANGED":
                continue
            if f["column"] == 4:
                assert "DATE_LIKE_CHANGE" in f["cause_tags"]
            if f["column"] == 5:
                assert set(f["cause_tags"]) & {"SCI_NOTATION_SHAPE_CHANGED", "SCI_NOTATION_TEXT_CHANGED"}
    return {
        "original_sha256": hashlib.sha256(original.read_bytes()).hexdigest(),
        "export_sha256": hashlib.sha256(exported.read_bytes()).hexdigest(),
        "independent_changed_cells": sorted(expected),
        "report": report,
    }


def main():
    soffice = shutil.which("soffice")
    if not soffice:
        raise SystemExit("LibreOffice soffice not available; diagnostic UNVERIFIED")
    version = subprocess.check_output([soffice, "--version"], text=True, timeout=30).strip()
    outcomes = {}
    with tempfile.TemporaryDirectory(prefix="datapreserve-calc-") as tmp:
        root = Path(tmp)
        original = root / "input.csv"
        original.write_bytes(SOURCE)
        for mode, params in (("automatic", AUTO), ("all_text", TEXT)):
            scratch = root / mode
            scratch.mkdir()
            xlsx = scratch / "xlsx"
            exported = scratch / "csv"
            xlsx.mkdir()
            exported.mkdir()
            profile = (scratch / "profile").as_uri()
            common = [soffice, "-env:UserInstallation=" + profile, "--headless", "--nologo"]
            subprocess.run([*common, "--infilter=" + FILTER + params, "--convert-to", "xlsx",
                            "--outdir", str(xlsx), str(original)], check=True, timeout=90)
            intermediate = xlsx / "input.xlsx"
            assert intermediate.is_file() and intermediate.stat().st_size > 0
            subprocess.run([*common, "--convert-to", "csv:" + FILTER + AUTO,
                            "--outdir", str(exported), str(intermediate)], check=True, timeout=90)
            outcome = compare_original_and_export(original, exported / "input.csv",
                                                  preserve=(mode == "all_text"))
            assert original.read_bytes() == SOURCE
            outcomes[mode] = outcome
    print(json.dumps({"scope": "synthetic external Calc diagnostic only; not Excel or human study",
                      "application_version": version, "outcomes": outcomes}, ensure_ascii=False))


if __name__ == "__main__":
    main()
