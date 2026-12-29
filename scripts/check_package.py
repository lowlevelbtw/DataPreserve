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
        # Repeat the build from the delivered source archive, rather than
        # implicitly using the working tree or its generated build directory.
        extracted = scratch / "extracted-sdist"
        extracted.mkdir()
        with tarfile.open(sdist, "r:gz") as archive:
            members = archive.getmembers()
            roots = {m.name.split("/", 1)[0] for m in members}
            assert len(roots) == 1
            assert all((m.isfile() or m.isdir()) and not m.name.startswith("/")
                       and ".." not in m.name.split("/") for m in members)
            archive.extractall(extracted, filter="data")
        extracted_root = extracted / roots.pop()
        rebuilt_dir = scratch / "rebuilt"
        rebuilt_dir.mkdir()
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        subprocess.run([sys.executable, "-c",
                        "import sys; from setuptools.build_meta import build_wheel; print(build_wheel(sys.argv[1]))",
                        str(rebuilt_dir)], check=True, cwd=extracted_root, env=env)
        rebuilt = rebuilt_dir / wheel.name
        with zipfile.ZipFile(wheel) as original_wheel, zipfile.ZipFile(rebuilt) as rebuilt_wheel:
            assert original_wheel.testzip() is None and rebuilt_wheel.testzip() is None
            names = set(original_wheel.namelist())
            assert set(rebuilt_wheel.namelist()) == names
            # Compare payloads rather than ZIP timestamps.
            assert all(original_wheel.read(name) == rebuilt_wheel.read(name) for name in names)
            print("Original wheel and clean sdist rebuild: identical archive entry payloads "
                  f"({len(names)} entries)")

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
        # Verify explicit public API imports and the independently rebuilt
        # package through another clean offline environment, then uninstall.
        api = ("import sys; from datapreserve import scan_file, compare_files, ScanOptions, CompareOptions;"
               "assert scan_file(sys.argv[1], ScanOptions()).status == 'findings';"
               "assert compare_files(sys.argv[1],sys.argv[2],CompareOptions(keys=('id',))).status == 'contract_violated';"
               "print('Installed public API scan/compare PASS')")
        subprocess.run([str(python), "-c", api, str(a), str(b)], check=True, cwd=scratch, env=env)
        second_venv = scratch / "rebuilt-consumer"
        subprocess.run([sys.executable, "-m", "venv", str(second_venv)], check=True, env=env, cwd=scratch)
        second_python = second_venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        second_cli = second_venv / ("Scripts/datapreserve.exe" if os.name == "nt" else "bin/datapreserve")
        subprocess.run([str(second_python), "-m", "pip", "install", "--no-index", "--no-deps", str(rebuilt)],
                       check=True, env=env, cwd=scratch)
        subprocess.run([str(second_python), "-c", api, str(a), str(b)], check=True, cwd=scratch, env=env)
        for args, expected, status in (
            (["scan", str(a)], 1, "findings"),
            (["compare", str(a), str(b), "--key", "id"], 1, "contract_violated"),
            (["compare", str(a), str(a), "--key", "id"], 0, "contract_satisfied"),
        ):
            result = subprocess.run([str(second_cli), *args, "--format", "json"], capture_output=True,
                                    cwd=scratch, env=env, timeout=20)
            assert result.returncode == expected
            assert json.loads(result.stdout)["status"] == status
        print("Clean source archive rebuild and offline consumer CLI/API PASS")
        source_digests = (hashlib.sha256(a.read_bytes()).digest(), hashlib.sha256(b.read_bytes()).digest())
        for installed_python, installed_cli in ((python, cli), (second_python, second_cli)):
            subprocess.run([str(installed_python), "-m", "pip", "uninstall", "-y", "datapreserve"],
                           check=True, env=env, cwd=scratch)
            assert not installed_cli.exists()
            subprocess.run([str(installed_python), "-c",
                            "import importlib.util; assert importlib.util.find_spec('datapreserve') is None"],
                           check=True, env=env, cwd=scratch)
        assert (hashlib.sha256(a.read_bytes()).digest(), hashlib.sha256(b.read_bytes()).digest()) == source_digests
        print("Both clean consumer installations uninstalled; synthetic input bytes unchanged")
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
