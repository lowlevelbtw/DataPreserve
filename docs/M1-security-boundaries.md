# DataPreserve M1 — Security & Platform Boundaries

Date: 2026-12-19 | Applies to: M1 Foundation r03 (`0.1.0.dev3`)

## 1. Concurrent File Mutation Detection (`DP-M1-005`)
- `source.read_source_snapshot` captures `FileStatSignature(size, mtime_ns, ctime_ns, ino, dev)` before opening (`os.lstat`), on the opened descriptor before reading (`os.fstat`), on the opened descriptor after reading (`os.fstat`), and on the path after closing (`os.lstat`).
- Including `ctime_ns` catches same-size in-place overwrites even when a writer restores `mtime` via `os.utime` on POSIX filesystems when separated by more than one kernel timer tick.
- **Explicit boundary**: This is **best-effort** mutation detection, **not** an atomic filesystem snapshot guarantee. Experimentally verified on Linux that a same-size write + `os.utime` within the same ~4ms coarse kernel timer tick as file creation does not advance `st_ctime_ns`.
- **SHA-256 boundary**: The reported SHA-256 is a byte fingerprint of the exact bytes read into memory, **not** cryptographic proof of file authenticity, origin, or post-read immutability.

## 2. Platform-Specific File Access (`DP-M1-006`, `DP-M1-008`)
- **Implemented protections**:
  - Rejects URL schemes (`http://`, `https://`, `ftp://`, `file://`, `s3://`, `gs://`).
  - Rejects all four UNC/network prefix forms (`\\`, `//`, `/\`, `\/`) by normalizing separators for 2-character prefix classification only, without modifying local paths.
  - Rejects empty paths and paths containing NUL (`\x00`).
  - Opens read-only (`os.O_RDONLY`) with `O_NOFOLLOW` and `O_NONBLOCK` where supported by the OS, plus pre-open `os.lstat` and post-open `os.fstat` verification that the target is a regular file (`stat.S_ISREG`) and not a symlink, directory, FIFO, device, or socket.
- **Platform-dependent limitations & unverified environments**:
  - **Parent-directory symlinks**: `O_NOFOLLOW` applies only to the final path component; symlinked ancestor directories are not traversal-checked in M1.
  - **Windows**: Windows reparse points, directory junctions, drive-letter mapped network shares, and `O_NOFOLLOW` absence are **not yet tested on Windows** (UNC prefix tests are lexical-only on Linux).
  - **macOS**: Not yet tested on macOS.
  - **Network filesystems**: Local mount points backed by NFS/SMB/FUSE cannot be reliably distinguished portably without OS-specific filesystem sandboxing, so physical local-storage isolation is not claimed.

## 3. Public Helper & Model Trust Boundaries (`DP-M1-004`, `DP-M1-007`)
- `Contract.__post_init__` unconditionally copies `columns` into a new `MappingProxyType(dict(self.columns))`, preventing mutation through either an original `dict` or a caller-held `MappingProxyType` backing dict.
- `load_csv_file(path, ..., limits=...)` and `parse_csv_snapshot(snapshot, ..., limits=...)` enforce `len(raw_bytes) <= limits.max_file_bytes` directly on actual bytes before decoding, and `parse_csv_snapshot` also rejects inconsistent `snapshot.byte_count != len(snapshot.raw_bytes)`.
- `read_source_snapshot(path, max_bytes=...)` accepts an explicit `max_bytes` override for trusted callers (e.g., contract loading at 64 KiB); passing a larger snapshot into `parse_csv_snapshot(..., limits=smaller)` still fails closed against `smaller.max_file_bytes`.
- `parse_csv_text(decoded, *, byte_count, sha256, ..., limits=...)` is retained as a public helper for already-decoded text and enforces `type(byte_count) is int`, `byte_count >= 0`, and `byte_count <= limits.max_file_bytes`. Because original raw bytes are absent, `parse_csv_text` **cannot** independently re-derive or verify `byte_count` or `sha256`; callers needing raw-byte verification must use `load_csv_file` or `parse_csv_snapshot`.
- Other public models (`FileStatSignature`, `SourceSnapshot`, `DecodedText`, `Record`, `Table`, `ColumnSpec`, `Limits`) are `frozen=True, slots=True` dataclasses with immutable typed fields (`tuple`, `bytes`, `str`, `int`, `bool`, `Enum`).
