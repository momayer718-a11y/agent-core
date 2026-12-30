"""Two trusted processes and a return courier. POSIX advisory locks, real pipe returns."""

import errno
import fcntl
import hashlib
import json
import multiprocessing
import os
import struct
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from rules import opportunity

T = TestCase()
ITEM = struct.Struct(">BHHH")


def lock(file):
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        T.assertIn(exc.errno, (errno.EAGAIN, errno.EWOULDBLOCK))
        return False
    return True


def unlock(file):
    fcntl.flock(file, fcntl.LOCK_UN)


def seal(log):
    return hashlib.sha256(json.dumps(log, separators=(",", ":")).encode()).hexdigest()


class Writer:
    def __init__(self, side, inlet, desk, wire):
        self.side = side
        self.inlet, self.desk, self.wire = inlet, desk, wire

    def reset(self, fn, mode, cut):
        self.fn, self.mode, self.cut = fn, mode, cut
        self.rows, self.at_hand, self.evidence = [], [], []
        self.pending = None
        if not self.side:
            T.assertFalse(self.wire.poll())
        return True

    def enter(self, k, at):
        T.assertEqual((self.side, k), (1, len(self.rows)))
        T.assertTrue(lock(self.inlet))
        self.pending = [at, 0]
        return True

    def leave(self):
        unlock(self.inlet)
        return True

    def receive(self, tick):
        T.assertTrue(self.wire.poll(30))
        tag, sent, done = self.wire.recv()
        T.assertEqual(tag, len(self.rows)-1)
        T.assertEqual(self.rows[-1][2:], [sent, done, None])
        T.assertGreaterEqual(tick, done)
        self.rows[-1][-1] = tick
        return True

    def wake(self, at):
        T.assertEqual(self.side, 0)
        T.assertIsNone(self.pending)
        ready = self.wire.poll(0) if self.rows else None
        if ready:
            self.receive(at)
        past = []
        for j, row in enumerate(self.rows):
            gap = row[0]-self.rows[j-1][0] if j else None
            service = row[3]-row[2] if row[4] is not None else None
            past.append((gap, self.at_hand[j], service))
        if self.mode in ("mask", "swap"):
            idx = opportunity(past)
            if idx is not None:
                gap, bit, spent = past[idx]
                T.assertIs(type(bit), bool)
                past[idx] = (gap, None if self.mode == "mask" else not bit, spent)
        if self.mode == "direct" or (self.mode == "stop" and len(past) > self.cut):
            wait = 0
        else:
            wait = self.fn(tuple(past))
        T.assertIn(wait, (0, 1))
        self.evidence.append([past, wait])
        self.at_hand.append(ready)
        self.pending = [at, wait]
        return ready, wait

    def attempt(self, k, send, when):
        T.assertEqual(k, len(self.rows))
        T.assertIsNotNone(self.pending)
        T.assertLessEqual(sum(self.pending), send)
        T.assertLessEqual(send, when)
        if not lock(self.desk):
            return None
        buf = ITEM.pack(self.side, k, send, when)
        T.assertEqual(self.desk.write(buf), len(buf))
        row = self.pending + [send, when+1, when+1 if self.side else None]
        self.rows.append(row)
        self.pending = None
        return k, send, when+1

    def release(self):
        unlock(self.desk)
        return True

    def collect(self):
        T.assertIsNone(self.pending)
        T.assertEqual(len(self.rows), 12)
        T.assertTrue(all(row[-1] is not None for row in self.rows))
        result = [self.rows]
        if not self.side:
            T.assertFalse(self.wire.poll())
            result.extend([self.at_hand, seal(self.evidence)])
        return result


def _run(child, side, root, wire):
    with ExitStack() as resources:
        resources.enter_context(child)
        if wire is not None:
            resources.enter_context(wire)
        files = [resources.enter_context((root/name).open("ab", buffering=0)) for name in ("inlet", "desk")]
        owner = Writer(side, *files, wire)
        actions = {name: getattr(owner, name) for name in (
            "reset", "enter", "leave", "receive", "wake", "attempt", "release", "collect")}
        while (msg := child.recv()) is not None:
            child.send(actions[msg[0]](*msg[1:]))


class Calls:
    def __init__(self, link):
        self.link = link

    def __call__(self, *args):
        self.link.send(args)
        if not self.link.poll(60):
            raise TimeoutError("worker did not reply")
        return self.link.recv()


@contextmanager
def child(ctx, side, root, wire=None):
    parent, peer = ctx.Pipe()
    actor = ctx.Process(target=_run, args=(peer, side, root, wire))
    actor.start()
    peer.close()
    try:
        yield Calls(parent)
        parent.send(None)
        actor.join(60)
        T.assertEqual(actor.exitcode, 0)
    finally:
        if actor.is_alive():
            actor.kill()
        actor.join(10)
        actor.close()
        parent.close()


@contextmanager
def workplace():
    ctx = multiprocessing.get_context("spawn")
    with TemporaryDirectory() as folder, ExitStack() as stack:
        root = Path(folder)
        incoming, outgoing = ctx.Pipe(False)
        stack.enter_context(incoming)
        stack.enter_context(outgoing)
        shared, extra, desk = [stack.enter_context((root/name).open("w+b", buffering=0))
                               for name in ("inlet", "private", "desk")]
        actors = [stack.enter_context(child(ctx, 0, root, incoming)),
                  stack.enter_context(child(ctx, 1, root))]
        incoming.close()
        yield actors, outgoing, shared, extra, desk


def post(inlet, wire, envelope):
    if not lock(inlet):
        return False
    try:
        wire.send(envelope)
    finally:
        unlock(inlet)
    return True


def play(place, case, policy, mode="local"):
    actors, courier, inlet, private, desk = place
    a, b = actors
    world, transport, gated, priority, period, retry, advances = case
    T.assertEqual(len(advances), 12)
    cut = advances.index("1") if "1" in advances else 8
    T.assertTrue(a("reset", policy, mode, cut if mode == "stop" else None))
    T.assertTrue(b("reset", None, None, None))
    start = desk.seek(0, os.SEEK_END)
    receipts, losses = "", ""
    envelope = None
    readback = []

    def write_one(side, sent, when):
        result = actors[side]("attempt", k, sent, when)
        T.assertEqual(result, (k, sent, when+1))
        readback.append((side, k, sent, when))
        return result

    for k, early in enumerate(advances):
        t = 4+k*period
        at = t-int(early)
        entrance = t-1 if k < 6 or world == "stay" else t-3
        partner = t-2 if k >= 6 and world == "move" else t
        T.assertTrue(b("enter", k, entrance))
        if entrance < t-1:
            T.assertTrue(b("leave"))
        if partner < t-1:
            write_one(1, partner, partner)
            T.assertTrue(b("release"))

        queued = False
        if k:
            if transport == "batch":
                queued = True
                receipts += "b"
            else:
                channel = private if transport == "separate" else inlet
                queued = not post(channel, courier, envelope)
                receipts += "x" if queued else "r"
        if at == t-1:
            ready, hold = a("wake", at)
        if entrance == t-1:
            T.assertTrue(b("leave"))
        if queued:
            T.assertTrue(post(inlet, courier, envelope))
        if at == t:
            ready, hold = a("wake", at)
        if k:
            T.assertEqual(ready, not (queued and at < t))
            if not ready:
                T.assertTrue(a("receive", t))
        base = t if gated or queued else at
        submitted = base+hold
        losses += "."
        if partner < t-1 or submitted != partner:
            if t-1 <= partner < submitted:
                write_one(1, partner, partner)
                T.assertTrue(b("release"))
            envelope = write_one(0, submitted, submitted)
            T.assertTrue(a("release"))
            if partner > submitted:
                write_one(1, partner, partner)
                T.assertTrue(b("release"))
        else:
            first = 0 if priority == "A" and k >= 6 else 1
            other = 1-first
            receipt = write_one(first, submitted, submitted)
            T.assertIsNone(actors[other]("attempt", k, submitted, submitted))
            T.assertTrue(actors[first]("release"))
            second = write_one(other, submitted, submitted+retry)
            T.assertTrue(actors[other]("release"))
            envelope = second if other == 0 else receipt
            losses = losses[:-1] + str(other)
        T.assertLess(readback[-1][-1]+1, t+period-3)

    T.assertTrue(post(inlet, courier, envelope))
    T.assertTrue(a("receive", 4+len(advances)*period))
    a_rows, at_hand, digest = a("collect")
    b_rows, = b("collect")
    desk.seek(start)
    actual = list(ITEM.iter_unpack(desk.read()))
    T.assertEqual(actual, readback)
    T.assertEqual(len(set(v[3] for v in actual)), 24)
    T.assertEqual(len(actual), 24)
    for side, index, offered, time in actual:
        T.assertEqual((a_rows, b_rows)[side][index][2:4], [offered, time+1])
    return [a_rows, b_rows, at_hand, receipts, losses, digest]
