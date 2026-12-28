"""Original M4 performance gate in a cgroup-limited Linux container."""
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import tempfile
import time

SIZE = 10 * 1024 * 1024
ROWS = 100_000
CHANGE = 54_321
SEEDS = (0, 1, 123)
OUTPUT = Path("/evidence")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def constraints():
    cg = Path("/sys/fs/cgroup")
    result = {name: (cg / name).read_text().strip() for name in
              ("cpu.max", "memory.max", "memory.swap.max", "cpuset.cpus.effective")}
    result["affinity"] = sorted(os.sched_getaffinity(0))
    quota, period = (int(n) for n in result["cpu.max"].split())
    assert quota == 2 * period, result
    assert int(result["memory.max"]) == 4 * 1024**3, result
    assert result["memory.swap.max"] == "0", result
    assert len(result["affinity"]) == 2, result
    # CPU list representation (a,b or a-b) must agree with actual affinity.
    cpus = set()
    for item in result["cpuset.cpus.effective"].split(","):
        first, *last = item.split("-")
        cpus.update(range(int(first), int(last[0]) + 1) if last else [int(first)])
    assert cpus == set(result["affinity"]), result
    return result


def create_csv(path, changed):
    # All ASCII: exact 10 MiB including LF terminators and 100,000 data rows.
    # Base 104 bytes per row (8-byte key, 2 separators, 24-byte text, 70 letters).
    extra = SIZE - len(b"record_id,description\n") - ROWS * 104
    assert 0 <= extra <= ROWS
    with path.open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("record_id", "description"))
        for i in range(ROWS):
            char = "y" if changed and i == CHANGE else "x"
            writer.writerow((f"row{i:05d}", "ordinary synthetic text " +
                             char + "x" * (69 + int(i < extra))))
    assert path.stat().st_size == SIZE


def worker(op, seed, before, after):
    constraints()
    args = ["scan", before, "--format", "json"] if op == "scan" else [
        "compare", before, after, "--key", "record_id", "--format", "json"]
    command = [sys.executable, "-m", "datapreserve", *args]
    env = dict(os.environ, PYTHONHASHSEED=seed)
    start = time.perf_counter()
    done = subprocess.run(command, env=env, capture_output=True, timeout=90)
    elapsed = time.perf_counter() - start
    rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    stem = OUTPUT / f"{op}-seed{seed}"
    stem.with_suffix(".json").write_bytes(done.stdout)
    stem.with_suffix(".stderr").write_bytes(done.stderr)
    report = json.loads(done.stdout)
    expected_code, expected_status = ((0, "no_findings") if op == "scan" else
                                      (1, "contract_violated"))
    assert done.returncode == expected_code and report["status"] == expected_status
    assert report["complete"] is True
    if op == "scan":
        assert report["findings"] == []
        assert all(info["data_records"] == ROWS for info in report["interpretation"].values())
    else:
        counts = report["counts"]
        assert counts["matched_rows"] == ROWS
        assert counts["changed_cells"] == counts["disallowed_cell_changes"] == 1
        assert counts["added_rows"] == counts["removed_rows"] == 0
        assert counts["added_columns"] == counts["removed_columns"] == 0
        assert report["byte_equal"] is report["table_equal"] is report["contract_satisfied"] is False
        assert report["finding_totals"] == {"CELL_CHANGED": 1}
        finding, = report["findings"]
        assert finding["record"] == finding["after_record"] == CHANGE + 2
        assert finding["physical_start_line"] == finding["physical_end_line"] == CHANGE + 2
        assert finding["after_physical_start_line"] == finding["after_physical_end_line"] == CHANGE + 2
        assert finding["column"] == finding["after_column"] == 2
        assert finding["allowed"] is False and "values" not in finding
    print(json.dumps({"operation":op,"seed":int(seed),"command":command,
                      "seconds":elapsed,"peak_rss_kib":rss,
                      "exit_code":done.returncode,"status":expected_status,
                      "stdout_sha256":digest(done.stdout),"stderr_sha256":digest(done.stderr)},
                     sort_keys=True))


def main():
    info = {"constraints":constraints(),"python":sys.version,"platform":platform.platform(),
            "source_base":os.environ["BENCHMARK_SOURCE_BASE"],"workflow_commit":os.environ["BENCHMARK_COMMIT"],
            "image_digest":os.environ["BENCHMARK_IMAGE"],
            "monotonic_clock":str(time.get_clock_info("perf_counter")),
            "cpu_model":next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("model name")),
            "workload_data_rows":ROWS,"workload_bytes_each":SIZE,"mutation_index_zero_based":CHANGE,
            "rss_units":"Linux ru_maxrss KiB","samples_per_operation":len(SEEDS)}
    assert platform.system() == "Linux"
    # Disk-backed writable mount, not tmpfs; repository source is mounted read-only.
    with tempfile.TemporaryDirectory(dir=OUTPUT) as tmp:
        before, after = Path(tmp)/"before.csv", Path(tmp)/"after.csv"
        create_csv(before,False)
        create_csv(after,True)
        b, a = before.read_bytes(), after.read_bytes()
        assert len(b) == len(a) == SIZE and sum(x != y for x,y in zip(b,a)) == 1
        info["fixtures"] = [{"name":p.name,"bytes":p.stat().st_size,"sha256":digest(p.read_bytes())}
                            for p in (before,after)]
        del b,a
        (OUTPUT/"environment.json").write_text(json.dumps(info,sort_keys=True,indent=2)+"\n")
        print(json.dumps(info,sort_keys=True),flush=True)
        results = []
        for seed in SEEDS:
            for operation in ("scan","compare"):
                sample = subprocess.run([sys.executable,__file__,"_worker",operation,str(seed),
                                         str(before),str(after)],capture_output=True,text=True,timeout=100)
                if sample.returncode:
                    (OUTPUT/f"{operation}-seed{seed}-worker-error.txt").write_text(sample.stdout+sample.stderr)
                    sample.check_returncode()
                record = json.loads(sample.stdout)
                results.append(record)
                print(json.dumps(record,sort_keys=True),flush=True)
                with (OUTPUT/"measurements.jsonl").open("a") as stream:
                    stream.write(json.dumps(record,sort_keys=True)+"\n")
        assert [digest(p.read_bytes()) for p in (before,after)] == [f["sha256"] for f in info["fixtures"]]
    overall = {}
    for op, time_limit, rss_limit in (("scan",10,256*1024),("compare",20,512*1024)):
        samples = [r for r in results if r["operation"] == op]
        overall[op] = {"median_seconds":statistics.median(r["seconds"] for r in samples),
                       "worst_seconds":max(r["seconds"] for r in samples),
                       "max_rss_kib":max(r["peak_rss_kib"] for r in samples),
                       "deterministic":len({r["stdout_sha256"] for r in samples}) == 1,
                       "time_limit_seconds":time_limit,"rss_limit_kib":rss_limit}
        item = overall[op]
        item["passed"] = item["deterministic"] and item["worst_seconds"] <= time_limit and item["max_rss_kib"] <= rss_limit
    overall["pass"] = all(overall[op]["passed"] for op in ("scan","compare"))
    (OUTPUT/"summary.json").write_text(json.dumps(overall,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"summary":overall},sort_keys=True),flush=True)
    assert overall["pass"], overall


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "_worker":
        worker(*sys.argv[2:])
    else:
        main()
