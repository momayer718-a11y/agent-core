"""A clock, three material pipes, a writer, and independent jobs on two desks.

Only trusted local workers. The clock orders real file-lock attempts. Every
success has a packet on disk. Time is reported in logical ticks.
"""

from contextlib import contextmanager, ExitStack
import errno
import fcntl
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from unittest import TestCase

from learner import choose, view

T = TestCase()
ITEM = struct.Struct(">BBHHH")
PART = struct.Struct(">BBH")


def digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def acquire(desk, packet):
    try:
        fcntl.flock(desk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        T.assertIn(exc.errno, (errno.EAGAIN, errno.EWOULDBLOCK))
        return False
    T.assertEqual(desk.write(ITEM.pack(*packet)), ITEM.size)
    return True


def drop(desk):
    fcntl.flock(desk, fcntl.LOCK_UN)
    return True


class Writer:
    def __init__(self, primary, finish, wires):
        self.primary, self.finish, self.wires = primary, finish, wires

    def reset(self, policy, how):
        self.policy, self.how = policy, how
        self.history, self.inputs = [], []
        self.pending = False
        T.assertFalse(any(w.poll(0) for w in self.wires))
        return True

    def wake(self):
        T.assertFalse(self.pending)
        self.pending = True
        self.parts = {}
        self.flags = sum(1 << i for i, w in enumerate(self.wires) if w.poll(0))
        past = view(self.history, self.how)
        self.wait = choose(past, self.flags, self.policy, self.how)
        T.assertIn(self.wait, (0, 1))
        self.inputs.append([past, self.flags, self.wait])
        return self.flags, self.wait

    def bind(self, pair, mode):
        # The mechanical routing is specified only after this job's decision.
        T.assertTrue(self.pending)
        self.used = 0 if mode == "carry" and not (self.flags & pair) else pair
        self.delay = int(any(not pipe.poll(0) for i, pipe in enumerate(self.wires)
                             if self.used & (1 << i)))
        return self.used, self.delay

    def load(self, needed):
        for i, pipe in enumerate(self.wires):
            if i not in self.parts and needed & (1 << i):
                T.assertTrue(pipe.poll(30))
                wave, port, payload = PART.unpack(pipe.recv_bytes())
                T.assertEqual((wave, port), (len(self.history), i))
                self.parts[i] = payload

    def offer(self, start, when):
        self.load(self.used)
        first = start+self.delay+self.wait
        T.assertGreaterEqual(when, first)
        packet = (0, len(self.history), first, when, sum(self.parts.values()))
        if not acquire(self.primary, packet):
            return None
        T.assertTrue(drop(self.primary))
        self.receipt = (first-start, when+1-first)
        return packet

    def close_job(self, when, retain):
        self.load(7)
        T.assertEqual(len(self.parts), 3)
        packet = (3, len(self.history), when, when, sum(self.parts.values()))
        T.assertTrue(acquire(self.finish, packet))
        if not retain:
            drop(self.finish)
        self.history.append((self.flags, self.wait, *self.receipt))
        self.pending = False
        return packet

    def release(self):
        return drop(self.finish)

    def collect(self):
        T.assertFalse(self.pending)
        T.assertFalse(any(w.poll(0) for w in self.wires))
        T.assertEqual(len(self.history), 16)
        return self.history, digest(self.inputs)


class Other:
    def __init__(self, desk, role):
        self.desk, self.role = desk, role

    def post(self, k, due, tick, retain):
        packet = (self.role, k, due, tick, (k+1)*(20+self.role))
        if not acquire(self.desk, packet):
            return None
        if not retain:
            drop(self.desk)
        return packet

    def release(self):
        return drop(self.desk)


def serve(channel, role, root, wires):
    with ExitStack() as stack:
        stack.enter_context(channel)
        for wire in wires:
            stack.enter_context(wire)

        def opened(name):
            return stack.enter_context((root/name).open("ab", buffering=0))

        if role:
            worker = Other(opened("main" if role == 1 else "out"), role)
            allowed = ("post", "release")
        else:
            worker = Writer(opened("main"), opened("out"), wires)
            allowed = ("reset", "wake", "bind", "offer", "close_job", "release", "collect")
        calls = {key: getattr(worker, key) for key in allowed}
        while (message := channel.recv()) is not None:
            channel.send(calls[message[0]](*message[1:]))


@contextmanager
def launch(ctx, role, root, wires=()):
    local, remote = ctx.Pipe()
    process = ctx.Process(target=serve, args=(remote, role, root, wires))
    process.start()
    remote.close()

    def call(name, *args):
        local.send((name, *args))
        if not local.poll(60):
            raise TimeoutError("missing worker reply")
        return local.recv()

    try:
        yield call
        local.send(None)
        process.join(60)
        T.assertEqual(process.exitcode, 0)
    finally:
        if process.is_alive():
            process.kill()
        process.join(10)
        process.close()
        local.close()


@contextmanager
def workplace():
    ctx = multiprocessing.get_context("spawn")
    with TemporaryDirectory() as folder, ExitStack() as stack:
        root = Path(folder)
        files = [stack.enter_context((root/name).open("w+b", buffering=0)) for name in ("main", "out")]
        inputs, feeds = zip(*(ctx.Pipe(duplex=False) for _ in range(3)))
        for channel in inputs+feeds:
            stack.enter_context(channel)
        a = stack.enter_context(launch(ctx, 0, root, inputs))
        for channel in inputs:
            channel.close()
        b = stack.enter_context(launch(ctx, 1, root))
        c = stack.enter_context(launch(ctx, 2, root))
        yield a, b, c, feeds, files


def work(place, case, decision, how):
    a, b, c, feeds, files = place
    pair, mode, slot, period, retry, calendar = case
    T.assertEqual(len(calendar), 16)
    T.assertEqual(calendar[:4], "7777")
    T.assertTrue(a("reset", decision, how))
    marks = [f.seek(0, os.SEEK_END) for f in files]
    expected = [[], []]
    steps = []
    for k, ch in enumerate(calendar):
        mask = int(ch)
        start = 4+k*period
        downstream = start+(6 if k < 4 else slot)

        def supply(early):
            for i, pipe in enumerate(feeds):
                if bool(mask & (1 << i)) == early:
                    pipe.send_bytes(PART.pack(k, i, (k+1)*(i+2)))

        supply(True)
        flags, wait = a("wake")
        T.assertEqual(flags, mask)
        used, lag = a("bind", pair, mode)
        intended = start+lag+wait
        packet = b("post", k, start, start, intended == start)
        T.assertIsNotNone(packet)
        expected[0].append(packet)
        first = intended
        if first == start:
            T.assertIsNone(a("offer", start, first))
            T.assertTrue(b("release"))
            first += retry
        supply(False)
        final, last, posted = None, None, None
        due = downstream
        for tick in range(start+1, start+period):
            if first == tick:
                posted = a("offer", start, tick)
                T.assertIsNotNone(posted)
                T.assertEqual(posted[:4], (0, k, intended, tick))
                expected[0].append(posted)
                final = tick+1
            if tick == final:
                seal = a("close_job", tick, tick == due)
                T.assertEqual(seal, (3, k, tick, tick, (k+1)*9))
                expected[1].append(seal)
            if tick == due:
                other = c("post", k, downstream, tick, False)
                if tick == final:
                    T.assertIsNone(other)
                    T.assertTrue(a("release"))
                    due += retry
                else:
                    T.assertIsNotNone(other)
                    expected[1].append(other)
                    last = tick
        T.assertIsNotNone(posted)
        T.assertIsNotNone(last)
        T.assertLess(max(final, last)+1, start+period)
        steps.append([flags, wait, intended-start, first+1-intended, final+1-start,
                      1, last+1-downstream, used])
    history, evidence = a("collect")
    T.assertEqual([tuple(x[:4]) for x in steps], history)
    for file, offset, stream in zip(files, marks, expected):
        file.seek(offset)
        T.assertEqual(list(ITEM.iter_unpack(file.read())), stream)
        T.assertEqual(len(stream), 32)
        T.assertEqual(len({row[3] for row in stream}), 32)
    return [steps, evidence, digest(expected)]
