"""Install one authorized, immutable evidence block in a trusted local directory.

Requires local POSIX directory descriptors, hard links and directory fsync.
Callers own path policy. Cooperating writers never edit or remove a final name.
For example, install(path, b"part") returns True once and False on a retry.
"""

import errno
import os
import secrets
import stat
from pathlib import Path

__all__ = ["install"]

_CHUNK = 128 * 1024


def _existing(directory: int, name: str, payload: bytes) -> bool:
    """Return False only for an absent name. Never follow a final symlink."""
    try:
        entry = os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(entry.st_mode):
        raise ValueError("evidence target is not a regular file")
    if entry.st_size != len(payload):
        raise ValueError("different evidence at target")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(entry, opened):
            raise ValueError("evidence target changed")
        view = memoryview(payload)
        while view:
            data = os.read(fd, min(len(view), _CHUNK))
            if not data or data != view[:len(data)]:
                raise ValueError("different evidence at target")
            view = view[len(data):]
        if os.read(fd, 1):
            raise ValueError("different evidence at target")
        return True
    finally:
        os.close(fd)


def _stage(directory: int, target: str) -> tuple[str, int]:
    """Own exactly one fresh name. Do not collect other processes' leftovers."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    for _ in range(32):
        name = ".pending-" + secrets.token_hex(16)
        if name == target.casefold():
            continue
        try:
            return name, os.open(name, flags, 0o600, dir_fd=directory)
        except FileExistsError:
            continue
    raise FileExistsError(errno.EEXIST, "cannot allocate temporary name")


def _write(fd: int, payload: bytes) -> None:
    try:
        view = memoryview(payload)
        while view:
            size = os.write(fd, view[:_CHUNK])
            if size <= 0:
                raise OSError(errno.EIO, "write made no progress")
            view = view[size:]
        os.fsync(fd)
    finally:
        os.close(fd)


def install(path: str | Path, payload: bytes) -> bool:
    """Publish once. Return True for this writer or False for identical bytes.

    Invalid inputs, nonregular targets and different contents raise ValueError.
    OSError can occur even after publication. Recheck the exact target with the
    same bytes. A killed process can leave a hidden temporary name. Only final
    names supplied by the caller count as evidence.
    """
    if not isinstance(path, (str, Path)) or "\0" in str(path):
        raise ValueError("expected a file path")
    if os.path.basename(path) in ("", ".", "..") or type(payload) is not bytes or not payload:
        raise ValueError("expected a file name and nonempty bytes")
    if os.name != "posix":
        raise OSError(errno.ENOTSUP, "requires POSIX directory operations")

    target = Path(path)
    directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        if _existing(directory, target.name, payload):
            # Another publisher may have stopped just after linking.
            os.fsync(directory)
            return False
        temporary, fd = _stage(directory, target.name)
        try:
            _write(fd, payload)
            try:
                # This operation atomically creates an absent final name.
                os.link(temporary, target.name, src_dir_fd=directory,
                        dst_dir_fd=directory, follow_symlinks=False)
            except FileExistsError:
                if not _existing(directory, target.name, payload):
                    raise
                return False
            return True
        finally:
            try:
                os.unlink(temporary, dir_fd=directory)
            finally:
                os.fsync(directory)
    finally:
        os.close(directory)
