"""Content-addressed, write-once storage for original uploads (REQ-007, REQ-032, REQ-033).

The client-supplied filename is never used to build a path.
"""

from __future__ import annotations

import hashlib
import os
import stat
from pathlib import Path

ALLOWED_EXTENSIONS = {"json", "csv"}


class UnsupportedFile(ValueError):
    pass


def detect_format(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedFile("only .json and .csv files are supported")
    return ext


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def store_original(uploads_dir: Path, data: bytes, fmt: str) -> tuple[str, Path]:
    """Write bytes as <sha256>.<fmt>. Never overwrites; marks the file read-only."""
    if fmt not in ALLOWED_EXTENSIONS:
        raise UnsupportedFile(fmt)
    digest = sha256_hex(data)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    path = uploads_dir / f"{digest}.{fmt}"
    if not path.exists():
        tmp = path.with_suffix(f".{fmt}.tmp{os.getpid()}")
        tmp.write_bytes(data)
        os.replace(tmp, path)
        path.chmod(stat.S_IREAD)
    return digest, path
