"""Two real local resource lifetimes. Every directory is disposable."""

import fcntl
import os
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from channel import child

KINDS = ("lock", "file")
PORTS = "ABCD"


def take(path: Path, kind: str):
    if kind == "file":
        try:
            return os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return None
    if kind != "lock":
        raise ValueError("unknown device")
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except BlockingIOError:
        os.close(fd)
        return None
    except BaseException:
        os.close(fd)
        raise


def release(path: Path, kind: str, fd: int) -> None:
    os.close(fd)
    if kind == "file":
        path.unlink()


def work(root: Path, kind: str, port: str) -> str:
    """One ordinary attempt, with no wait or retry."""
    fd = take(root / port, kind)
    if fd is None:
        return "busy"
    release(root / port, kind, fd)
    return "ready"


def _competitor(pipe, root, kind, port, cut, die):
    with pipe:
        pipe.send(port)  # Intent announced before attempting to take anything.
        pipe.recv()
        fd = None
        if cut in ("inside", "released"):
            fd = take(root / port, kind)
            if fd is None:
                raise RuntimeError("unexpected setup conflict")
        if cut == "released":
            release(root / port, kind, fd)
            fd = None
        if die:
            os._exit(73)
        pipe.send("waiting")
        pipe.recv()
        if fd is not None:
            release(root / port, kind, fd)


@contextmanager
def situation(kind, live, gone, live_cut, gone_cut):
    """The host sees real intents and one exit. Do not send the cuts to the policy."""
    with TemporaryDirectory() as name, ExitStack() as stack:
        root = Path(name)
        processes, starts = {}, []
        for port in sorted((live, gone)):
            cut = live_cut if port == live else gone_cut
            actor = stack.enter_context(child(_competitor, root, kind, port, cut, port == gone))
            starts.append(actor.take())
            processes[port] = actor
        for actor in processes.values():
            actor.pipe.send("start")
        processes[gone].expect_exit(73)
        if processes[live].take() != "waiting":
            raise RuntimeError("missing live participant")
        exits = [p for p, actor in processes.items() if not actor.process.is_alive()]
        if exits != [gone] or starts != sorted((live, gone)):
            raise RuntimeError("incorrect observed process state")
        yield root, {"starts": starts, "exited": exits}
        if not processes[live].process.is_alive():
            raise RuntimeError("live participant vanished")


def old_jobs():
    """Three unopposed passes on each device, with no special probe requests."""
    rows = []
    for kind in KINDS:
        with TemporaryDirectory() as name:
            for _ in range(3):
                for p in PORTS:
                    rows.append([p, work(Path(name), kind, p)])
    return rows
