"""Controlled Windows stat API discrepancy; real Windows CI remains required."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import os

from datapreserve.model import SourceError
from datapreserve.source import _path_matches_opened, _sig_from_stat, read_source_snapshot


class WindowsStatConsistency(unittest.TestCase):
    def test_unchanged_file_with_consistent_path_ctime_offset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fresh.csv"
            data = b"id,value\n1,x\n"
            p.write_bytes(data)
            native_lstat = os.lstat
            def path_stat(path: object) -> SimpleNamespace:
                a = native_lstat(path)  # type: ignore[arg-type]
                return SimpleNamespace(
                    st_mode=a.st_mode, st_ino=a.st_ino, st_dev=a.st_dev,
                    st_size=a.st_size, st_mtime_ns=a.st_mtime_ns,
                    st_ctime_ns=a.st_ctime_ns + 1000,
                )
            with patch("datapreserve.source.os.lstat", side_effect=path_stat):
                with patch("datapreserve.source._WINDOWS_STAT_CTIME_INCOMPATIBLE", False):
                    with self.assertRaises(SourceError):
                        read_source_snapshot(p)
                with patch("datapreserve.source._WINDOWS_STAT_CTIME_INCOMPATIBLE", True):
                    self.assertEqual(read_source_snapshot(p).raw_bytes, data)

    def test_same_api_mutations_and_cross_identity_still_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fresh.csv"
            p.write_bytes(b"x")
            f = _sig_from_stat(os.stat(p))
            a = replace(f, ctime_ns=f.ctime_ns + 10)
            with patch("datapreserve.source._WINDOWS_STAT_CTIME_INCOMPATIBLE", True):
                self.assertTrue(_path_matches_opened(a, a, f))
                for field in ("ctime_ns", "mtime_ns", "size", "ino", "dev"):
                    changed = replace(a, **{field: getattr(a, field) + 1})
                    self.assertFalse(_path_matches_opened(a, changed, f), field)
                    if field != "ctime_ns":
                        self.assertFalse(_path_matches_opened(changed, changed, f), field)
            with patch("datapreserve.source._WINDOWS_STAT_CTIME_INCOMPATIBLE", False):
                self.assertFalse(_path_matches_opened(a, a, f))

    def test_timestamp_change_in_descriptor_still_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "fresh.csv"
            p.write_bytes(b"x")
            original_fstat = os.fstat
            calls = 0
            def descriptor_stat(fd: int) -> SimpleNamespace:
                nonlocal calls
                a = original_fstat(fd)
                calls += 1
                return SimpleNamespace(
                    st_mode=a.st_mode, st_ino=a.st_ino, st_dev=a.st_dev,
                    st_size=a.st_size, st_mtime_ns=a.st_mtime_ns,
                    st_ctime_ns=a.st_ctime_ns + (1000 if calls == 2 else 0),
                )
            with patch("datapreserve.source.os.fstat", side_effect=descriptor_stat):
                with patch("datapreserve.source._WINDOWS_STAT_CTIME_INCOMPATIBLE", True):
                    with self.assertRaises(SourceError) as error:
                        read_source_snapshot(p)
                    self.assertEqual(error.exception.code, "source_modified_during_read")
