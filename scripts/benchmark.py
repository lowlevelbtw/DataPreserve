"""Synthetic CLI benchmark. Linux resource figures; one worker per sample."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import time


def worker(operation, cli, before, after):
    if operation == "scan":
        args = ["scan", before, "--format", "json"]
    else:
        args = ["compare", before, after, "--key", "record_id", "--format", "json"]
    start = time.perf_counter()
    completed = subprocess.run([cli, *args], capture_output=True, timeout=90)
    elapsed = time.perf_counter() - start
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = json.loads(completed.stdout)
    expected = "no_findings" if operation == "scan" else "contract_violated"
    assert completed.returncode == (0 if operation == "scan" else 1)
    assert report["status"] == expected and report["complete"]
    if operation == "compare":
        assert report["counts"]["matched_rows"] == 100000
        assert report["counts"]["changed_cells"] == 1
    print(json.dumps({"operation": operation, "seconds": elapsed,
                      "peak_rss_kib": usage.ru_maxrss, "status": expected,
                      "output_sha256": hashlib.sha256(completed.stdout).hexdigest()}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", required=True)
    parser.add_argument("--samples", type=int, default=3)
    options = parser.parse_args()
    if platform.system() != "Linux":
        parser.error("this benchmark reports Linux-specific resource units")
    if options.samples < 1:
        parser.error("samples must be positive")
    cli = str(Path(options.cli).resolve())
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp) / name for name in ("before.csv", "after.csv")]
        for path, changed in zip(paths, (False, True)):
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(("record_id", "description"))
                for i in range(100000):
                    char = "y" if changed and i == 54321 else "x"
                    writer.writerow((f"row{i:05d}", "ordinary synthetic text " + char * 72))
        print(json.dumps({"python": platform.python_version(), "os": platform.platform(),
                          "cpus": sorted(os.sched_getaffinity(0)),
                          "address_space_limit": resource.getrlimit(resource.RLIMIT_AS),
                          "fixtures": [{"name": p.name, "bytes": p.stat().st_size,
                                        "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                                       for p in paths]}), flush=True)
        for _ in range(options.samples):
            for operation in ("scan", "compare"):
                subprocess.run([sys.executable, __file__, "_worker", operation, cli,
                                *map(str, paths)], check=True)


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "_worker":
        worker(*sys.argv[2:])
    else:
        main()
