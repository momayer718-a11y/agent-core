"""Synthetic only. Run from repository root with -m."""
import json
import multiprocessing as mp
from tempfile import TemporaryDirectory
from agent_core import Store, Halt
from demo import SPEC, REQUEST, work


def start(root):
    s = Store(root)
    s.create("b", SPEC)
    s.change("b", "start")
    return s


def claim(s, req=REQUEST, model="local"):
    return s.claim("b", SPEC, req, model, 4)


def outcome(fn):
    try:
        return fn()
    except (Halt, ValueError) as exc:
        return str(exc)


def writer(root, gate, queue):
    s = Store(root)
    gate.wait(20)
    try:
        a, _ = claim(s)
        queue.put("won" if a else "cached")
    except Halt as exc:
        queue.put(str(exc))


def finish(root):
    s = Store(root)
    a, _ = claim(s)
    body = work(a, REQUEST)
    if not s.settle("b", a, body) or s.settle("b", a, body):
        raise RuntimeError("unexpected replay")


def child(fn, *args, code=0):
    p = mp.get_context("spawn").Process(target=fn, args=args)
    p.start()
    p.join(35)
    if p.exitcode != code:
        p.kill()
        raise RuntimeError(p.exitcode)


def measure():
    with TemporaryDirectory() as d:
        start(d)
        child(finish, d)
        s = Store(d)
        normal = [claim(s), s.get("b")["used"], s.get("b")["held"],
                  outcome(lambda: claim(s, dict(REQUEST, text="new"))),
                  outcome(lambda: claim(s, model="other"))]
    with TemporaryDirectory() as d:
        s = start(d)
        ctx = mp.get_context("spawn")
        gate, queue = ctx.Barrier(4), ctx.Queue()
        ps = [ctx.Process(target=writer, args=(d, gate, queue)) for _ in range(4)]
        for p in ps:
            p.start()
        for p in ps:
            p.join(35)
            if p.exitcode != 0:
                raise RuntimeError(p.exitcode)
        race = [sorted(queue.get(timeout=5) for p in ps),
                len(s.pending("b")), s.get("b")["held"]]
    return dict(reopen=normal, race=race)


if __name__ == "__main__":
    print(json.dumps(measure()))
