"""Observe real CLI network syscalls on Linux; no claims about other processes."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def observe(tracer, trace, command):
    return subprocess.run([tracer, "-qq", "-f", "-e", "trace=network", "-o", str(trace), *command],
                          cwd=ROOT, capture_output=True, timeout=30, check=False)


def main():
    tracer = shutil.which("strace")
    if not tracer:
        raise SystemExit("strace unavailable; network-observation gate UNVERIFIED")
    version = subprocess.check_output([tracer, "--version"], text=True, timeout=10).splitlines()[0]
    with tempfile.TemporaryDirectory(prefix="datapreserve-offline-") as tmp:
        root = Path(tmp)
        original = root / "PRIVATE_CANARY_SOURCE.csv"
        changed = root / "PRIVATE_CANARY_EXPORTED.csv"
        invalid = root / "PRIVATE_CANARY_INVALID.csv"
        original.write_bytes(b"record_id,PRIVATE_CANARY_HEADER\nPRIVATE_CANARY_KEY,001234\n")
        changed.write_bytes(b"record_id,PRIVATE_CANARY_HEADER\nPRIVATE_CANARY_KEY,1234\n")
        invalid.write_bytes(b'record_id,PRIVATE_CANARY_HEADER\nPRIVATE_CANARY_KEY,"PRIVATE_CANARY_VALUE\n')
        hashes = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (original, changed, invalid)}
        control_trace = root / "socket-control.trace"
        # Positive monitor control: open and close an unconnected local socket.
        # No destination, connection or payload is used.
        control = observe(tracer, control_trace, [sys.executable, "-c",
                          "import socket; s=socket.socket(); s.close()"])
        if control.returncode != 0 or not control_trace.is_file() or b"socket(" not in control_trace.read_bytes():
            raise SystemExit("strace did not observe control socket; gate UNVERIFIED")
        cases = (
            ("scan-risk", ["scan", str(original)], 1, "findings"),
            ("compare-changed", ["compare", str(original), str(changed), "--key", "record_id"], 1, "contract_violated"),
            ("compare-equal", ["compare", str(original), str(original), "--key", "record_id"], 0, "contract_satisfied"),
            ("compare-invalid", ["compare", str(original), str(invalid), "--key", "record_id"], 2, "incomplete"),
        )
        evidence = []
        for name, args, expected, status in cases:
            trace = root / (name + ".trace")
            result = observe(tracer, trace, [sys.executable, "-m", "datapreserve", *args, "--format", "json"])
            assert result.returncode == expected, name
            report = json.loads(result.stdout)
            assert report["status"] == status and report["complete"] == (expected != 2), name
            assert trace.is_file() and not trace.read_bytes().strip(), f"network syscalls observed: {name}"
            assert b"PRIVATE_CANARY" not in result.stdout + result.stderr, name
            assert all(hashlib.sha256(p.read_bytes()).hexdigest() == digest for p, digest in hashes.items())
            evidence.append({"case": name, "exit": expected, "status": status,
                             "network_syscalls": 0, "canary_redacted": True, "inputs_unchanged": True})
        assert set(root.iterdir()) == set(hashes) | {control_trace} | {root / (case[0] + ".trace") for case in cases}
        print(json.dumps({"scope": "observed Linux CLI subprocesses only; not universal OS isolation",
                          "monitor": version, "positive_control_observed": True, "cases": evidence}))


if __name__ == "__main__":
    main()
