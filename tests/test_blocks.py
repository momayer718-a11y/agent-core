"""Tests for one local block. All process races use real local files."""

import errno
import multiprocessing
import os
import signal
import stat
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from corework import blocks


class _Calls:
    """Intercept a chosen operation in this module only, using real I/O elsewhere."""

    def __init__(self, **calls):
        self.__dict__.update(calls)

    def __getattr__(self, attr):
        return getattr(os, attr)


def _send_at_link(pipe, path, data):
    def link(*args, **kwargs):
        pipe.send("ready")
        pipe.recv()
        return os.link(*args, **kwargs)

    with pipe, patch.object(blocks, "os", _Calls(link=link)):
        try:
            reply = blocks.install(path, data)
        except ValueError:
            reply = "conflict"
        pipe.send(reply)


def _watch(pipe, path, choices):
    def sample():
        try:
            return choices.index(path.read_bytes())
        except FileNotFoundError:
            return -1

    with pipe:
        seen = {sample()}
        pipe.send(sorted(seen))
        while not pipe.poll(0):
            seen.add(sample())
        pipe.recv()
        seen.add(sample())
        pipe.send(sorted(seen))


def _pause(pipe, path, payload, point):
    def stop():
        pipe.send("paused")
        pipe.recv()

    def write(fd, view):
        if point == "partial":
            os.write(fd, view[:7])
            stop()
        return os.write(fd, view)

    def sync(fd):
        os.fsync(fd)
        kind = "directory" if stat.S_ISDIR(os.fstat(fd).st_mode) else "file"
        if point == kind:
            stop()

    def link(*args, **kwargs):
        os.link(*args, **kwargs)
        if point == "linked":
            stop()

    with pipe, patch.object(blocks, "os", _Calls(write=write, fsync=sync, link=link)):
        blocks.install(path, payload)


def _restart(pipe, path, payload):
    with pipe:
        before = path.read_bytes() if path.exists() else None
        result = blocks.install(path, payload)
        pipe.send((before, result, path.read_bytes()))


@contextmanager
def _jobs(tasks):
    ctx = multiprocessing.get_context("spawn")
    group = []
    try:
        for target, *args in tasks:
            parent, child = ctx.Pipe()
            proc = ctx.Process(target=target, args=(child, *args))
            proc.start()
            child.close()
            group.append((proc, parent))
        yield group
    finally:
        for proc, pipe in group:
            if proc.is_alive():
                proc.kill()
            proc.join(15)
            pipe.close()
            proc.close()


class Local(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "段 #1?.bin"


class BlockTests(Local):
    def test_binary_roundtrip_and_conflicts(self):
        data = bytes(range(256)) * 4096 + b"\0"
        self.assertIs(blocks.install(self.path, data), True)
        first = self.path.stat()
        self.assertEqual(self.path.read_bytes(), data)
        self.assertIs(blocks.install(str(self.path), data), False)
        for bad in (data + b"!", data[:-1], data[:-1] + b"!"):
            with self.assertRaises(ValueError):
                blocks.install(self.path, bad)
        last = self.path.stat()
        self.assertEqual((first.st_ino, first.st_mtime_ns), (last.st_ino, last.st_mtime_ns))
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_existing_hard_links_and_empty_file(self):
        self.path.touch()
        with self.assertRaises(ValueError):
            blocks.install(self.path, b"x")
        self.assertEqual(self.path.read_bytes(), b"")
        self.path.write_bytes(b"other")
        peer = self.root / "peer"
        os.link(self.path, peer)
        self.assertIs(blocks.install(peer, b"other"), False)
        with self.assertRaises(ValueError):
            blocks.install(peer, b"wrong")
        self.assertTrue(peer.samefile(self.path))
        self.assertEqual(peer.read_bytes(), b"other")

    def test_bad_inputs_before_side_effects(self):
        for bad in ("", ".", "..", None, 17, b"name", "bad\0name",
                    str(self.path) + "/", str(self.path) + "/."):
            with self.assertRaises(ValueError):
                blocks.install(bad, b"x")
        for data in (None, b"", bytearray(b"x"), memoryview(b"x"), "x", 0, True, [1]):
            with self.assertRaises(ValueError):
                blocks.install(self.path, data)
        with self.assertRaises(OSError):
            blocks.install(self.root / "absent" / "part", b"x")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_special_files(self):
        dest = self.root / "dest"
        self.path.symlink_to(dest)
        with self.assertRaises(ValueError):
            blocks.install(self.path, b"x")
        self.assertFalse(dest.exists())
        dest.write_bytes(b"x")
        for data in (b"x", b"y"):
            with self.assertRaises(ValueError):
                blocks.install(self.path, data)
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(dest.read_bytes(), b"x")
        fifo = self.root / "pipe"
        os.mkfifo(fifo)
        for target in (self.root, fifo):
            with self.assertRaises(ValueError):
                blocks.install(target, b"abc")
        self.assertTrue(fifo.is_fifo())

    def test_symlink_arrives_during_staging(self):
        victim = self.root / "victim"
        victim.write_bytes(b"same")

        def insert_link(*args, **kwargs):
            self.path.symlink_to(victim)
            return os.link(*args, **kwargs)

        with patch.object(blocks, "os", _Calls(link=insert_link)):
            with self.assertRaises(ValueError):
                blocks.install(self.path, b"same")
        self.assertTrue(self.path.is_symlink())
        self.assertEqual(victim.read_bytes(), b"same")
        self.assertEqual(set(self.root.iterdir()), {victim, self.path})

    def test_short_writes_and_reads(self):
        data = bytes(range(120))
        calls = _Calls(write=lambda fd, buf: os.write(fd, buf[:3]),
                       read=lambda fd, n: os.read(fd, min(5, n)))
        with patch.object(blocks, "os", calls):
            self.assertIs(blocks.install(self.path, data), True)
            self.assertIs(blocks.install(self.path, data), False)
            with self.assertRaises(ValueError):
                blocks.install(self.path, data[:-1] + b"!")
        self.assertEqual(self.path.read_bytes(), data)

    def test_prepublication_failures(self):
        def fail(*args, **kwargs):
            raise OSError(errno.EIO, "injected fault")

        for calls in (_Calls(write=fail), _Calls(write=lambda *_: 0),
                      _Calls(fsync=fail), _Calls(link=fail)):
            with patch.object(blocks, "os", calls), self.assertRaises(OSError):
                blocks.install(self.path, b"nonempty")
            self.assertEqual(list(self.root.iterdir()), [])

    def test_directory_sync_and_ambiguous_error(self):
        log = []

        def sync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                log.append("parent")
                self.assertEqual(list(self.root.iterdir()), [self.path])
                raise OSError(errno.EIO, "directory sync failed")
            log.append("file")
            self.assertFalse(self.path.exists())
            os.fsync(fd)

        with patch.object(blocks, "os", _Calls(fsync=sync)), self.assertRaises(OSError):
            blocks.install(self.path, b"complete")
        self.assertEqual(log, ["file", "parent"])
        self.assertEqual(self.path.read_bytes(), b"complete")
        with patch.object(blocks, "os", _Calls(fsync=sync)), self.assertRaises(OSError):
            blocks.install(self.path, b"complete")
        self.assertEqual(log, ["file", "parent", "parent"])
        self.assertIs(blocks.install(self.path, b"complete"), False)

    def test_cleanup_failure_preserves_foreign_names(self):
        other = self.root / (".pending-" + "a" * 32)
        other.write_bytes(b"foreign")

        def fail(*args, **kwargs):
            raise PermissionError("cleanup denied")

        with patch.object(blocks, "os", _Calls(unlink=fail)), self.assertRaises(OSError):
            blocks.install(self.path, b"delivered")
        self.assertIs(blocks.install(self.path, b"delivered"), False)
        self.assertEqual(other.read_bytes(), b"foreign")
        self.assertEqual(self.path.read_bytes(), b"delivered")
        leftovers = set(self.root.iterdir()) - {self.path, other}
        self.assertEqual(len(leftovers), 1)
        self.assertTrue(leftovers.pop().samefile(self.path))

    def test_name_collisions(self):
        name = self.root / (".pending-" + "b" * 32)
        with patch.object(blocks.secrets, "token_hex", return_value="b" * 32):
            with self.assertRaises(FileExistsError):
                blocks.install(name, b"x")
            self.assertFalse(name.exists())
            name.write_bytes(b"owned")
            with self.assertRaises(FileExistsError):
                blocks.install(self.path, b"new")
        self.assertEqual(name.read_bytes(), b"owned")
        self.assertFalse(self.path.exists())


class ProcessTests(Local):
    def receive(self, pipe):
        self.assertTrue(pipe.poll(30), "child timed out")
        return pipe.recv()

    def finish(self, proc, code=0):
        proc.join(30)
        self.assertEqual(proc.exitcode, code)

    def race(self, values):
        choices = list(dict.fromkeys(values))
        tasks = [(_watch, self.path, choices)]
        tasks.extend((_send_at_link, self.path, data) for data in values)
        with _jobs(tasks) as jobs:
            reader, watch = jobs[0]
            self.assertEqual(self.receive(watch), [-1])
            for _, pipe in jobs[1:]:
                self.assertEqual(self.receive(pipe), "ready")
            self.assertFalse(self.path.exists())
            for _, pipe in jobs[1:]:
                pipe.send("go")
            answers = []
            for proc, pipe in jobs[1:]:
                answers.append(self.receive(pipe))
                self.finish(proc)
            watch.send("end")
            observed = self.receive(watch)
            self.finish(reader)
        saved = self.path.read_bytes()
        self.assertEqual(observed, [-1, choices.index(saved)])
        self.assertEqual(sum(reply is True for reply in answers), 1)
        for data, reply in zip(values, answers):
            if data == saved:
                self.assertIs(type(reply), bool)
            else:
                self.assertEqual(reply, "conflict")
        self.assertEqual(list(self.root.iterdir()), [self.path])

    def test_identical_writers_and_reader(self):
        self.race([b"a" * 262145] * 4)

    def test_mixed_writers_and_reader(self):
        self.race([b"a" * 262145, b"b" * 262145] * 2)

    def test_distinct_writers_and_reader(self):
        self.race([bytes([n]) * 262145 for n in range(4)])

    def test_kill_then_reopen(self):
        data = b"complete payload"
        for cut in ("partial", "file", "linked", "directory"):
            with self.subTest(cut=cut):
                path = self.root / cut
                visible = cut in ("linked", "directory")
                with _jobs([(_pause, path, data, cut)]) as jobs:
                    proc, pipe = jobs[0]
                    self.assertEqual(self.receive(pipe), "paused")
                    self.assertEqual(path.read_bytes() if path.exists() else None,
                                     data if visible else None)
                    proc.kill()
                    self.finish(proc, -signal.SIGKILL)
                old = path.stat().st_ino if visible else None
                with _jobs([(_restart, path, data)]) as jobs:
                    proc, pipe = jobs[0]
                    before, result, after = self.receive(pipe)
                    self.finish(proc)
                self.assertEqual(before, data if visible else None)
                self.assertIs(result, not visible)
                self.assertEqual(after, data)
                if visible:
                    self.assertEqual(path.stat().st_ino, old)


if __name__ == "__main__":
    unittest.main()
