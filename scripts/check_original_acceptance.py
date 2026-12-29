"""Reproducible original v0.1 acceptance gates; synthetic local data only."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import time

from datapreserve import __version__, DEFAULT_LIMITS, is_valid_bounded_decimal, is_valid_bounded_integer
import simulate_properties as simulation

ROOT = Path(__file__).resolve().parents[1]
CANARY = b"PRIVATE_ORIGINAL_ACCEPTANCE"
ENV = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "20261229"}
PREFIX = [sys.executable, "-m", "datapreserve"]


def log(**record):
    print(json.dumps(record, sort_keys=True), flush=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def run_cli(root, args, prefix=None):
    return subprocess.run((prefix or PREFIX) + [str(x) for x in args], cwd=root, env=ENV,
                          capture_output=True, timeout=120)


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def native(root):
    # The original custom comparator's observed exact report is an independent
    # cross-platform common byte reference. Normalize only terminal newlines.
    before = root / "before.csv"
    after = root / "after.csv"
    before.write_bytes(b'id,postal,amount,description\nA,00123,1234567890123456,"red, large"\nB,00042,1.00,"blue, small"\nC,12345,8.50,same\nD,00009,30.00,unchanged')
    after.write_bytes(b'id,postal,amount,description\nA,123,1234567890123450,"red, large"\nB,00042,1,"blue, small"\nC,12345,8.50,same\nD,00009,30.00,unchanged')
    report = run_cli(root, ["compare", before, after, "--key", "id", "--format", "json"])
    normalized = report.stdout.replace(b"\r\n", b"\n")
    expected = (ROOT / "evidence/M4-custom-gui-cli-2026-12-28.json").read_bytes()
    old_version = b'"tool_version": "0.1.0.dev12"'
    require(expected.count(old_version) == 1, "reference version field")
    expected = expected.replace(old_version, f'"tool_version": "{__version__}"'.encode())
    require(report.returncode == 1 and not report.stderr and normalized == expected,
            ("cross_platform_reference", report.returncode, digest(normalized), digest(expected)))
    log(case="cross_platform_reference", sha256=digest(normalized), bytes=len(normalized), platform=sys.platform)

    original = root / "original.csv"
    original.write_bytes(b"id,amount\nx,001\n")
    original_hash = digest(original.read_bytes())
    alias = root / "alias.csv"
    try:
        os.link(original, alias)
    except (OSError, NotImplementedError) as exc:
        raise AssertionError(f"Hardlink test unavailable on {sys.platform}: {type(exc).__name__}") from exc
    r = run_cli(root, ["scan", original, "--output", alias])
    require(r.returncode == 2 and not r.stdout and b"already exists" in r.stderr
            and digest(alias.read_bytes()) == original_hash and original.read_bytes() == alias.read_bytes(),
            "hardlink alias output")
    log(case="hardlink_output_alias", exit=r.returncode, inputs_unchanged=True)

    unavailable = root / "missing-parent" / "report.json"
    r = run_cli(root, ["scan", original, "--output", unavailable])
    require(r.returncode == 3 and not r.stdout and b"could not be written completely" in r.stderr
            and not unavailable.exists(), "output open failure")
    log(case="output_open_failure", exit=r.returncode, report_absent=True)

    # The reader is closed before process creation, so the actual report
    # write cannot race with closing of the consumer pipe.
    read_fd, write_fd = os.pipe()
    os.close(read_fd)
    try:
        closed_pipe = subprocess.run(PREFIX+["scan", str(original), "--format", "json"],
                                     stdout=write_fd, stderr=subprocess.PIPE, cwd=root,
                                     env=ENV, timeout=20)
    finally:
        os.close(write_fd)
    require(closed_pipe.returncode == 3 and not closed_pipe.stderr,
            ("closed_stdout_consumer", closed_pipe.returncode, closed_pipe.stderr))
    log(case="closed_stdout_consumer", exit=closed_pipe.returncode, raw_exception_absent=True)

    if os.name == "posix":
        # Genuine OS-enforced write error, rather than a mocked stream.
        child = ("import resource,runpy,signal;"
                 "signal.signal(signal.SIGXFSZ,signal.SIG_IGN);"
                 "resource.setrlimit(resource.RLIMIT_FSIZE,(64,64));"
                 "runpy.run_module('datapreserve',run_name='__main__')")
        partial = root / "partial.json"
        r = run_cli(root, ["scan", original, "--format", "json", "--output", partial],
                    [sys.executable, "-c", child])
        require(r.returncode == 3 and not r.stdout and b"could not be written completely" in r.stderr
                and partial.stat().st_size <= 64, "output write failure")
        log(case="os_enforced_output_write_failure", exit=r.returncode,
            partial_bytes=partial.stat().st_size, enforced_file_limit=64)

        # An explicit trace synchronization point eliminates startup timing races.
        # The real CLI enters its real scan_file function, then the operating
        # system delivers SIGINT while it is stopped at that line.
        code = ("import runpy,signal,sys\n"
                "def trace(frame,event,arg):\n"
                " if event=='call' and frame.f_code.co_name=='scan_file' and frame.f_code.co_filename.endswith('datapreserve/scan.py'):\n"
                "  sys.settrace(None);sys.stderr.write('SCAN_ENTERED\\n');sys.stderr.flush();signal.pause()\n"
                " return trace\n"
                "sys.settrace(trace)\n"
                "runpy.run_module('datapreserve',run_name='__main__')\n")
        child_proc = subprocess.Popen([sys.executable, "-c", code, "scan", str(original)],
                                      cwd=root, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            require(child_proc.stderr is not None, "SIGINT pipe")
            ready, _, _ = select.select([child_proc.stderr], [], [], 15)
            require(bool(ready) and child_proc.stderr.readline() == b"SCAN_ENTERED\n", "SIGINT synchronization")
            child_proc.send_signal(signal.SIGINT)
            stdout, stderr = child_proc.communicate(timeout=15)
            require(child_proc.returncode == 130 and not stdout and stderr == b"Analysis cancelled.\n",
                    ("SIGINT result", child_proc.returncode, stdout, stderr))
            log(case="actual_SIGINT_in_scan", exit=child_proc.returncode, report_absent=True)
        finally:
            if child_proc.poll() is None:
                child_proc.kill()
                child_proc.communicate()
    else:
        log(case="OS_write_limit_and_SIGINT", status="not_applicable", reason="POSIX-specific signals/resource limits")
    require(digest(original.read_bytes()) == original_hash, "original was modified")


def resources(root):
    limits = DEFAULT_LIMITS
    counter = 0

    def csv_case(name, payload, exit_code, finding=None, contract=None, expected_count=None):
        nonlocal counter
        counter += 1
        path = root / "resource.csv"
        path.write_bytes(payload)
        input_hash = digest(payload)
        opts = ["scan", path, "--format", "json"]
        contract_path = root / "contract.json"
        if contract is not None:
            contract_path.write_bytes(contract)
            opts += ["--contract", contract_path]
        started = time.monotonic()
        result = run_cli(root, opts)
        elapsed = time.monotonic()-started
        require(result.returncode == exit_code and not result.stderr,
                (name, exit_code, result.returncode, result.stderr[:200]))
        report = json.loads(result.stdout)
        if exit_code == 2:
            require(report["status"] == "incomplete" and not report["complete"],
                    (name, report["status"]))
        else:
            require(report["complete"] and report["status"] == ("findings" if exit_code == 1 else "no_findings"),
                    (name, report["status"]))
        if finding:
            require(finding in report["finding_totals"], (name, finding, report["finding_totals"]))
        if expected_count is not None:
            require(report["finding_totals"]["SCAN_LEADING_ZERO"] == expected_count
                    and report["emitted_count"] == min(expected_count, limits.max_detail_findings)
                    and report["omitted_count"] == max(0, expected_count-limits.max_detail_findings), name)
        require(digest(path.read_bytes()) == input_hash and CANARY not in result.stdout, (name, "integrity/privacy"))
        log(case=name, bytes=len(payload), exit=result.returncode, elapsed_seconds=round(elapsed, 3),
            expected_finding=finding, input_sha256=input_hash)
        path.unlink()
        if contract_path.exists():
            require(contract_path.read_bytes() == contract, name+" contract modified")
            contract_path.unlink()

    def sized_file(n):
        remaining = n-2
        full, rem = divmod(remaining, limits.max_field_chars+1)
        tail = b"" if rem == 0 else b"x" if rem == 1 else b"x"*(rem-1)+b"\n"
        return b"h\n"+(b"x"*limits.max_field_chars+b"\n")*full+tail

    for delta in (-1, 0, 1):
        label = ("below", "at", "above")[delta+1]
        fail = 2 if delta > 0 else 0
        csv_case(f"file_bytes_{label}", sized_file(limits.max_file_bytes+delta),
                 fail, "file_byte_limit_exceeded" if fail else None)
        csv_case(f"rows_{label}", b"h\n"+b"x\n"*(limits.max_data_records+delta),
                 fail, "record_limit_exceeded" if fail else None)
        n = limits.max_columns+delta
        csv_case(f"columns_{label}", b",".join(f"c{i}".encode() for i in range(n))+b"\n",
                 fail, "column_limit_exceeded" if fail else None)
        csv_case(f"field_chars_{label}", b"h\n"+b"x"*(limits.max_field_chars+delta)+b"\n",
                 fail, "field_length_limit_exceeded" if fail else None)
        columns = 17
        amount = limits.max_record_chars+delta-(columns-1)
        fields = []
        for _ in range(columns):
            size = min(amount, limits.max_field_chars)
            fields.append(b"x"*size)
            amount -= size
        require(amount == 0, "record size generator")
        csv_case(f"record_chars_{label}", b",".join(f"c{i}".encode() for i in range(columns))+b"\n"+b",".join(fields)+b"\n",
                 fail, "record_length_limit_exceeded" if fail else None)
        # Choose exact divisors so cells INCLUDING the header attain cap +/- 1.
        column_count = {-1:33, 0:250, 1:101}[delta]
        total_records, rem = divmod(limits.max_cells+delta, column_count)
        require(rem == 0, "cell generator")
        csv_case(f"cells_{label}", b",".join(f"c{i}".encode() for i in range(column_count))+b"\n"
                 + (b",".join([b"x"]*column_count)+b"\n")*(total_records-1),
                 fail, "cell_limit_exceeded" if fail else None)
        raw = b'{"version":1}'
        csv_case(f"contract_bytes_{label}", b"h\nx\n", fail,
                 "file_byte_limit_exceeded" if fail else None,
                 contract=raw+b" "*(limits.max_contract_bytes+delta-len(raw)))
        depth = limits.max_contract_depth+delta
        raw = b'{"version":1,"unknown":'+b"["*(depth-1)+b"0"+b"]"*(depth-1)+b"}"
        csv_case(f"contract_depth_{label}", b"h\nx\n", 2,
                 "contract_depth_limit_exceeded" if delta > 0 else "unknown_contract_key", contract=raw)
        number = "1"*(limits.max_numeric_chars+delta)
        require(is_valid_bounded_decimal(number) == (delta <= 0) and
                is_valid_bounded_integer(number) == (delta <= 0), f"numeric_chars_{label}")
        log(case=f"numeric_chars_{label}", chars=len(number), accepted=delta<=0)
        count = limits.max_detail_findings+delta
        csv_case(f"detail_findings_{label}", b"h\n"+b"001\n"*count,
                 1, "SCAN_LEADING_ZERO", expected_count=count)

    size = 3*1024*1024
    for name, payload, finding in (
        ("malformed_quote_multi_mib", b'h\n"'+CANARY+b"x"*size, "field_length_limit_exceeded"),
        ("malformed_newline_multi_mib", b"h\n"+b"\n"*size, "blank_line"),
        ("malformed_delimiter_multi_mib", b"h\n"+b","*size, "column_limit_exceeded"),
    ):
        csv_case(name, payload, 2, finding)
    log(resource_cli_cases=counter, numeric_boundary_cases=3, result="PASS")


def risk_metrics():
    # This is the unchanged simulation generator and exact PRNG sequence.
    # Run the numeric prefix to reach the original labelled risk corpus;
    # preserve the original simulation harness and historical evidence bytes.
    simulation.RNG.seed(20261229)
    simulation.numeric_cases(700000)
    tp, fp, fn = Counter(), Counter(), Counter()
    count = 0

    def measure(group, value, actual, expected):
        nonlocal count
        require(group == "risk_cells", "unexpected corpus group")
        tp.update(actual & expected)
        fp.update(actual - expected)
        fn.update(expected - actual)
        count += 1
        require(actual == expected, (group, count, value, actual, expected))

    simulation.check = measure
    simulation.risk_cases(200000)
    expected_support = {"SCAN_CONTROL":41749, "SCAN_DATE_LIKE":24845,
                        "SCAN_FORMULA":24922, "SCAN_LEADING_ZERO":24926,
                        "SCAN_LONG_NUMBER":23162, "SCAN_REPLACEMENT":24850,
                        "SCAN_SCI_NOTATION":24916}
    require(count == 200000 and dict(tp) == expected_support and not fp and not fn,
            "label corpus support or mismatch")
    log(case="labelled_risk_metrics", seed=20261229, numeric_prefix_cases=700000, labelled_cases=count,
        metrics={name:{"tp":tp[name], "fp":fp[name], "fn":fn[name],
                       "tn":count-tp[name]-fp[name]-fn[name],
                       "precision":tp[name]/(tp[name]+fp[name]), "recall":tp[name]/(tp[name]+fn[name])}
                 for name in sorted(expected_support)},
        scope="Synthetic rule labels only; no actual spreadsheet or population estimate.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["native", "resources", "risk"])
    mode = parser.parse_args().mode
    if mode == "risk":
        risk_metrics()
    else:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (native if mode == "native" else resources)(root)
    log(mode=mode, result="PASS", python=sys.version.split()[0], platform=sys.platform)


if __name__ == "__main__":
    main()
