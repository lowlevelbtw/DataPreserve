"""Safe read-only regular-file snapshotting, hashing, and mutation detection."""

from __future__ import annotations

import errno
import hashlib
import os
import stat
from pathlib import Path
from typing import Callable

from .limits import DEFAULT_LIMITS, Limits
from .model import FileStatSignature, LimitExceededError, SourceError, SourceSnapshot

_CHUNK_SIZE = 65_536
_WINDOWS_STAT_CTIME_INCOMPATIBLE = os.name == "nt"
_URL_PREFIXES = ("http://", "https://", "ftp://", "file://", "s3://", "gs://")


def _sig_from_stat(st: os.stat_result) -> FileStatSignature:
    return FileStatSignature(
        size=st.st_size,
        mtime_ns=st.st_mtime_ns,
        ctime_ns=st.st_ctime_ns,
        ino=st.st_ino,
        dev=st.st_dev,
    )


def _path_matches_opened(
    path_before: FileStatSignature,
    path_after: FileStatSignature,
    opened: FileStatSignature,
) -> bool:
    if not _WINDOWS_STAT_CTIME_INCOMPATIBLE:
        return path_after == opened
    # Windows path and descriptor stat APIs can report different ctime
    # semantics (CPython issue #157671). Compare ctime using each API's
    # own before/after observations, never across the two APIs.
    # The descriptor's entire signature is independently compared above.
    return path_before == path_after and (
        path_after.size, path_after.mtime_ns, path_after.ino, path_after.dev
    ) == (opened.size, opened.mtime_ns, opened.ino, opened.dev)


def _validate_local_path(path: str | os.PathLike[str]) -> Path:
    raw = os.fspath(path)
    if not isinstance(raw, str):
        raise SourceError("invalid_path_type", "Source path must be a text path.")
    if raw == "" or "\x00" in raw:
        raise SourceError("invalid_path", "Source path is empty or contains NUL.")
    if raw.lower().startswith(_URL_PREFIXES):
        raise SourceError("unsupported_url_path", "URL paths are not supported.")
    # Normalize separators for prefix classification only without modifying local path (DP-M1-008).
    if raw[:2].replace("\\", "/") == "//":
        raise SourceError("unsupported_network_path", "UNC/network paths are not supported.")
    return Path(raw)


def read_source_snapshot(
    path: str | os.PathLike[str],
    *,
    max_bytes: int | None = None,
    limits: Limits = DEFAULT_LIMITS,
    _after_first_read_hook: Callable[[], None] | None = None,
) -> SourceSnapshot:
    """Read a local regular file once with strict bounds and best-effort mutation checks.

    Never writes to the source, rejects symlinks and non-regular files (directories,
    FIFOs, devices, sockets), rejects URL and UNC paths, enforces actual bytes read,
    and detects size/mtime/ctime/inode/device changes observed during reading.
    Mutation detection is best-effort, not an atomic filesystem snapshot guarantee.
    """
    cap = limits.max_file_bytes if max_bytes is None else max_bytes
    if type(cap) is not int or cap <= 0:
        raise LimitExceededError("invalid_limit_config", "max_bytes must be a positive integer.")

    local_path = _validate_local_path(path)

    # Pre-check symlink on platforms lacking O_NOFOLLOW; POSIX also enforces O_NOFOLLOW.
    try:
        lstat_before = os.lstat(local_path)
    except OSError as exc:
        raise SourceError("source_open_failed", "Unable to inspect source file.") from exc

    if stat.S_ISLNK(lstat_before.st_mode):
        raise SourceError("symlink_not_allowed", "Symlink inputs are rejected by default.")
    if not stat.S_ISREG(lstat_before.st_mode):
        raise SourceError("non_regular_file", "Source path must refer to a regular file.")

    flags = os.O_RDONLY
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)

    try:
        fd = os.open(local_path, flags)
    except OSError as exc:
        if exc.errno in (errno.ELOOP,):
            raise SourceError("symlink_not_allowed", "Symlink inputs are rejected by default.") from exc
        if exc.errno in (errno.EISDIR,):
            raise SourceError("non_regular_file", "Source path must refer to a regular file.") from exc
        raise SourceError("source_open_failed", "Unable to open source file read-only.") from exc

    try:
        st_before = os.fstat(fd)
        if not stat.S_ISREG(st_before.st_mode):
            raise SourceError("non_regular_file", "Opened descriptor is not a regular file.")
        sig_before = _sig_from_stat(st_before)
        if sig_before.ino != lstat_before.st_ino or sig_before.dev != lstat_before.st_dev:
            raise SourceError(
                "source_identity_changed",
                "Source file identity changed between inspection and open.",
            )
        if st_before.st_size > cap:
            raise LimitExceededError("file_byte_limit_exceeded", "Source file exceeds byte limit.")

        chunks: list[bytes] = []
        hasher = hashlib.sha256()
        total_read = 0
        hook_called = False

        while True:
            remaining = (cap + 1) - total_read
            chunk = os.read(fd, min(_CHUNK_SIZE, remaining))
            if not hook_called and _after_first_read_hook is not None:
                hook_called = True
                _after_first_read_hook()
            if not chunk:
                break
            total_read += len(chunk)
            if total_read > cap:
                raise LimitExceededError(
                    "file_byte_limit_exceeded",
                    "Source bytes read exceeded byte limit.",
                )
            hasher.update(chunk)
            chunks.append(chunk)

        st_after = os.fstat(fd)
        sig_after = _sig_from_stat(st_after)
    finally:
        os.close(fd)

    if sig_after != sig_before or total_read != sig_before.size:
        raise SourceError(
            "source_modified_during_read",
            "Source file metadata or size changed during read.",
        )

    try:
        lstat_after = os.lstat(local_path)
    except OSError as exc:
        raise SourceError(
            "source_modified_during_read",
            "Source path could not be re-verified after read.",
        ) from exc

    if not stat.S_ISREG(lstat_after.st_mode) or not _path_matches_opened(
        _sig_from_stat(lstat_before), _sig_from_stat(lstat_after), sig_before
    ):
        raise SourceError(
            "source_modified_during_read",
            "Source path metadata or identity changed during read.",
        )

    raw_bytes = b"".join(chunks)
    return SourceSnapshot(
        raw_bytes=raw_bytes,
        byte_count=total_read,
        sha256=hasher.hexdigest(),
        stat_before=sig_before,
        stat_after=sig_after,
    )
