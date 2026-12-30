"""Ordinary progress, delayed delivery, and a separate admission control pipe."""

import os
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from channel import child
from move_policy import MODES
from workshop import release, take

STOPS = ("waiting", "permitted", "gap", "reported")
EXITS = ("before", "inside", "released")


def _person(pipe, root, kind, port, cut, depart):
    with pipe:
        pipe.send(("start", port))
        permit = pipe.recv()
        if permit is None:
            return
        if permit != "enter":
            raise ValueError("missing admission")
        fd = None
        if cut not in ("before", "permitted"):
            fd = take(root / port, kind)
            if fd is None:
                raise RuntimeError("setup collision")
        if cut in ("reported", "inside", "released"):
            pipe.send(("progress", port))
        if cut == "released":
            release(root / port, kind, fd)
            fd = None
        if depart:
            os._exit(73)
        # A testing rendezvous, never supplied to the predictor.
        pipe.send(("paused", port))
        if pipe.recv() is not None:
            raise RuntimeError("unexpected second admission")
        if fd is not None:
            release(root / port, kind, fd)


def _receive(worker, slot, departing):
    notes = []
    while True:
        try:
            signal, port = worker.take()
        except EOFError:
            if not departing:
                raise RuntimeError("lost a worker") from None
            break
        if port != slot:
            raise ValueError("wrong sender")
        if signal == "paused" and not departing:
            break
        if signal != "progress" or notes:
            raise ValueError("unexpected worker mail")
        notes.append(port)
    return notes


def _views(starts, exits, sent, closed):
    live, = set(starts) - set(exits)
    gone, = exits
    withheld = {"all": [], "delay_both": [live, gone],
                "delay_live": [live], "delay_gone": [gone]}
    return {
        mode: {"starts": starts, "exited": exits, "closed": closed,
               "sent_live": sent.count(live),
               "arrived": sorted(p for p in sent if p not in withheld[mode])}
        for mode in MODES
    }


@contextmanager
def fixture(kind, live, gone, stop, exit_cut):
    """Only projected views enter the writer. The holder stays parked through the batch."""
    if stop not in STOPS or exit_cut not in EXITS or live == gone:
        raise ValueError("invalid setup")
    with TemporaryDirectory() as name, ExitStack() as stack:
        folder = Path(name)
        starts, people, granted = [], {}, []
        for port in sorted([live, gone]):
            cut = stop if port == live else exit_cut
            actor = stack.enter_context(child(_person, folder, kind, port, cut, port == gone))
            if actor.take() != ("start", port):
                raise RuntimeError("missing work intent")
            starts.append(port)
            people[port] = actor

        def admit(p):
            if p in granted:
                raise RuntimeError("duplicate admission")
            people[p].pipe.send("enter")
            granted.append(p)
            if p == gone:
                people[p].expect_exit(73)
            return _receive(people[p], p, p == gone)

        sent = admit(gone)
        if stop != "waiting":
            sent.extend(admit(live))
        exits = [p for p in starts if not people[p].process.is_alive()]
        if exits != [gone]:
            raise RuntimeError("wrong exit record")
        views = _views(starts, exits, sent, live not in granted)

        def break_gate():
            if live in granted:
                raise RuntimeError("invalid late admission")
            new_records = admit(live)
            if new_records:
                raise RuntimeError("late worker announced progress before the first attempt")

        yield folder, views, break_gate, sorted(sent)
        if not people[live].process.is_alive():
            raise RuntimeError("holder lost before batch ended")
