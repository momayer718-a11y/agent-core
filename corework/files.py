"""Small point-in-time file observations under a trusted POSIX directory."""

import hashlib
import os
import re
import stat
from contextlib import ExitStack, contextmanager
from pathlib import Path

from .contract import DATABASE, RECEIPTS, identifier, parse, positive, require

MAX_JSON = 8 * 1024 * 1024


def load_json(path):
    with Path(path).open("rb") as source:
        return decode(source.read(MAX_JSON + 1))


def decode(raw):
    require(len(raw) <= MAX_JSON, "JSON input too large")
    return parse(raw)


def database(root):
    path = Path(root) / DATABASE
    for suffix in ("", "-journal", "-shm", "-wal"):
        candidate = path.with_name(path.name + suffix)
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe workspace database")
    return path


class AbsentFile(FileNotFoundError):
    """Only the final component was absent in an accessible parent."""


@contextmanager
def _file(root, relative, *, stage_pattern=None):
    """Only called with validated manifest paths or generated receipt names."""
    require(
        hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY"), "requires POSIX file access"
    )
    parts = relative.split("/")
    require(all(p not in ("", ".", "..") for p in parts), "invalid local path")
    directory = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
    with ExitStack() as stack:
        parent = os.open(root, directory)
        stack.callback(os.close, parent)
        for part in parts[:-1]:
            parent = os.open(part, directory, dir_fd=parent)
            stack.callback(os.close, parent)
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        try:
            fd = os.open(parts[-1], flags, dir_fd=parent)
        except FileNotFoundError as e:
            raise AbsentFile("missing final component") from e
        with os.fdopen(fd, "rb") as f:
            before = os.fstat(fd)
            aliases = 0
            if before.st_nlink > 1 and stage_pattern:
                for scratch in os.listdir(parent):
                    if re.fullmatch(stage_pattern, scratch):
                        other = os.stat(scratch, dir_fd=parent, follow_symlinks=False)
                        aliases += os.path.samestat(before, other)
            require(
                stat.S_ISREG(before.st_mode) and before.st_nlink == 1 + aliases,
                "file must be regular and unaliased",
            )
            yield f
            after = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
            require(
                (
                    before.st_dev,
                    before.st_ino,
                    before.st_size,
                    before.st_mtime_ns,
                    before.st_ctime_ns,
                )
                == (
                    after.st_dev,
                    after.st_ino,
                    after.st_size,
                    after.st_mtime_ns,
                    after.st_ctime_ns,
                ),
                "file changed while being read",
            )


def hash_file(root, relative):
    with _file(root, relative) as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def receipt_path(item, revision):
    return f"{RECEIPTS}/{identifier(item)}/{positive(revision)}.json"


def read_receipt(root, item, revision):
    with _file(root, receipt_path(item, revision)) as f:
        return decode(f.read(MAX_JSON + 1))


def receipt(workspace, ticket, name, revision, target, origin, received_file):
    """Prepare one receiver observation from the bytes in the caller's possession."""
    from .contract import digest

    file = Path(received_file)
    return {
        "workspace": identifier(workspace),
        "ticket": digest(ticket),
        "records": [
            {
                "id": identifier(name),
                "revision": positive(revision),
                "target": identifier(target),
                "origin": identifier(origin),
                "digest": hash_file(file.parent.resolve(), file.name),
            }
        ],
    }
