"""Local repeated-arrival selector; worker extension for its new visible inputs."""

import multiprocessing
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import bench

T = bench.T
EXTRA = ("window", "blank", "opposite", "clock")


def choice(first, gaps, unblocked):
    """Only own first service, arrival intervals through now and a past preparation bit."""
    if first is None or first < 3:
        return 0
    if unblocked is not True:
        return 1
    early_now = sum(gaps) < len(gaps)*gaps[0]
    return int(not early_now)


class ArrivalWriter(bench.Writer):
    def wake(self, at):
        if self.mode not in EXTRA:
            return super().wake(at)
        T.assertIsNone(self.pending)
        ready = self.wire.poll(0) if self.rows else None
        if ready:
            self.receive(at)
        points = [r[0] for r in self.rows]+[at]
        gaps = [b-a for a, b in zip(points, points[1:])]
        first = None
        if self.rows and self.rows[0][-1] is not None:
            first = self.rows[0][3]-self.rows[0][2]
        # The current interval cannot arm the decision on the current job.
        slot = next((i+1 for i, g in enumerate(gaps[:-1]) if g < gaps[0]), None)
        flag = None
        if slot is not None:
            arrived, hold, offered = self.rows[slot][:3]
            T.assertLessEqual(offered, at)
            flag = offered == arrived+hold
            if self.mode == "opposite":
                flag = not flag
            if self.mode == "blank":
                flag = None
            if self.mode == "clock":
                flag = True
        wait = self.fn(first, tuple(gaps), flag)
        self.evidence.append([[first, gaps, flag], wait])
        self.at_hand.append(ready)
        self.pending = [at, wait]
        return ready, wait


def _dispatch(child, folder, incoming):
    with child, incoming, (folder/"inlet").open("ab", buffering=0) as inlet, (
            folder/"desk").open("ab", buffering=0) as desk:
        actor = ArrivalWriter(0, inlet, desk, incoming)
        commands = {key: getattr(actor, key) for key in
                    ("reset", "receive", "wake", "attempt", "release", "collect")}
        while (msg := child.recv()) is not None:
            child.send(commands[msg[0]](*msg[1:]))


@contextmanager
def workplace():
    ctx = multiprocessing.get_context("spawn")
    with TemporaryDirectory() as directory, ExitStack() as stack:
        root = Path(directory)
        read, write = ctx.Pipe(False)
        parent, peer = ctx.Pipe()
        for wire in [read, write, parent, peer]:
            stack.enter_context(wire)
        shared, extra, desk = [stack.enter_context((root/name).open("w+b", buffering=0))
                               for name in ("inlet", "private", "desk")]
        worker = ctx.Process(target=_dispatch, args=(peer, root, read))
        worker.start()
        peer.close()
        read.close()
        try:
            with bench.child(ctx, 1, root) as partner:
                yield [bench.Calls(parent), partner], write, shared, extra, desk
            parent.send(None)
            worker.join(60)
            T.assertEqual(worker.exitcode, 0)
        finally:
            if worker.is_alive():
                worker.kill()
            worker.join(10)
            worker.close()
