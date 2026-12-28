"""Build wheel + sdist, inspect package membership, install and smoke offline."""
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile
import os

from setuptools.build_meta import build_sdist, build_wheel

ROOT = Path(__file__).resolve().parents[1]


def check_license_metadata(metadata):
    parsed = BytesParser().parsebytes(metadata)
    assert parsed.get_all("License-Expression") == ["MIT"]
    assert parsed.get_all("License-File") == ["LICENSE"]
    assert parsed.get_all("License") is None


def main():
    with tempfile.TemporaryDirectory() as tmpdir:
        scratch = Path(tmpdir)
        os.chdir(ROOT)
        sdist = scratch / build_sdist(str(scratch))
        wheel = scratch / build_wheel(str(scratch))
        with zipfile.ZipFile(wheel) as archive:
            assert archive.testzip() is None
            names = set(archive.namelist())
            assert {"datapreserve/cli.py", "datapreserve/__main__.py"} <= names
            assert not any(n.startswith(("tests/", "fixtures/", "evidence/")) for n in names)
            metadata = archive.read(next(n for n in names if n.endswith("/METADATA")))
            assert b"Requires-Dist:" not in metadata
            check_license_metadata(metadata)
            license_paths = [n for n in names if n.endswith(".dist-info/licenses/LICENSE")]
            assert len(license_paths) == 1
            assert archive.read(license_paths[0]) == (ROOT / "LICENSE").read_bytes()
        with tarfile.open(sdist, "r:gz") as archive:
            members = archive.getmembers()
            files = {m.name.split("/", 1)[1]: m for m in members if m.isfile()}
            license_file = archive.extractfile(files["LICENSE"])
            assert license_file is not None and license_file.read() == (ROOT / "LICENSE").read_bytes()
            package_info = archive.extractfile(files["PKG-INFO"])
            assert package_info is not None
            check_license_metadata(package_info.read())
            for line in (ROOT / "PHASE0_SHA256SUMS").read_text(encoding="utf-8").splitlines():
                digest, path = line.split("  ", 1)
                payload = archive.extractfile(files[path])
                assert payload is not None and hashlib.sha256(payload.read()).hexdigest() == digest
            assert ".github/README.md" in files
            assert "docs/M1-security-boundaries.md" in files
            assert "tests/unit/test_m4_workflow.py" in files
            assert not any(path.startswith(("evidence/", "build/")) for path in files)
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        venv = scratch / "fresh"
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, env=env, cwd=scratch)
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        cli = venv / ("Scripts/datapreserve.exe" if os.name == "nt" else "bin/datapreserve")
        subprocess.run([str(python), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel)],
                       check=True, env=env, cwd=scratch)
        subprocess.run([str(cli), "--version"], check=True, cwd=scratch, env=env)
        a, b = scratch / "original.csv", scratch / "exported.csv"
        a.write_bytes(b"id,postal\na,001234\n")
        b.write_bytes(b"id,postal\na,1234\n")
        for args, expected, status in (
            (["scan", str(a)], 1, "findings"),
            (["compare", str(a), str(b), "--key", "id"], 1, "contract_violated"),
            (["compare", str(a), str(a), "--key", "id"], 0, "contract_satisfied"),
        ):
            result = subprocess.run([str(cli), *args, "--format", "json"], capture_output=True,
                                    cwd=scratch, env=env, timeout=20)
            assert result.returncode == expected
            assert json.loads(result.stdout)["status"] == status
        hashes = []
        output = os.environ.get("PREVIEW_ARTIFACT_DIR")
        if output:
            destination = Path(output)
            if not destination.is_absolute():
                raise ValueError("PREVIEW_ARTIFACT_DIR must be an absolute new directory")
            destination.mkdir()
        for artifact in (wheel, sdist):
            payload = artifact.read_bytes()
            digest = hashlib.sha256(payload).hexdigest()
            hashes.append(f"{digest}  {artifact.name}\n")
            print(f"{artifact.name} SHA-256 {digest}")
            if output:
                with (destination / artifact.name).open("xb") as handle:
                    handle.write(payload)
        if output:
            with (destination / "SHA256SUMS.txt").open("x", encoding="ascii", newline="\n") as handle:
                handle.writelines(hashes)


if __name__ == "__main__":
    main()
