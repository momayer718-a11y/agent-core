"""Post-hoc test of a persistent selector and a pre-existing bank of cards."""
from collections import Counter
import json
from pathlib import Path
import tempfile

from dynamics import (View, card, decode, erase, footprint, layout, parameters,
                      place, predict, read, replace)
from run import classify, pack, sha


class Reserve:
    """The twelve future cards are fixed before the first read."""
    def __init__(self, initial):
        self.initial = initial
        self.selected = None
        self.bank = tuple(tuple(card("Q", v, t, 0) for v in range(4)) for t in (1, 2, 3))

    def accept(self, readout):
        if self.selected is None and readout != self.initial:
            self.selected = readout

    def expose(self, age):
        index = self.initial if self.selected is None else self.selected
        return self.bank[age-1][index]


def sequence(program, r, a, b, inputs=None, sever=False):
    addresses = layout(a, b)
    tray = [None]*4
    place(tray, addresses[0], card("R", r, 0, 0))
    state = Reserve(r) if program == "Q" else None
    holes, views, reads = (), [], []
    for t in (1, 2, 3):
        used, c = read(tray, True)
        v = decode(program, c, t-1, holes)
        if inputs and t in inputs:
            v = inputs[t]
        reads.append(v)
        # Intervention is performed by the host, outside the selector.
        if state:
            if sever and t == 2:
                state.selected = None
            else:
                state.accept(v)
            next_card = state.expose(t)
        else:
            next_card = card("R", v, t, 0)
        holes += (erase(tray, used),)
        tray = [None]*4
        place(tray, addresses[t], next_card)
        views.append(replace(footprint(holes), cargo=next_card))
    return views, reads


def answer(program, views, guess):
    return [(t + predict(program, t, v, guess, None)) % 4 for t, v in enumerate(views, 1)]


def observations(program, params):
    r, a, b, g = params
    def drive(x, *args):
        return sequence(program, x, a, b, *args)
    main, _ = drive(r)
    foreign, d = drive((r+1) % 4)
    _, e = drive((r+2) % 4)
    blank = [footprint(v.holes) for v in main]
    dummy = [(i,) for i in (b, a, (a+2*b+1) % 4)]
    unrelated = [footprint(tuple(dummy[:t])) for t in (1, 2, 3)]
    empty = [View()]*3
    panels = dict(base=main, off=main, donor=foreign, hidden=[View(cargo=v.cargo) for v in main],
                  blank=blank, naked=empty, count=[View(remaining=v.remaining) for v in main],
                  skeleton=empty, shuffled=unrelated, sham=unrelated,
                  cargo=[replace(x, cargo=y.cargo) for x, y in zip(main, foreign, strict=True)],
                  foreign=[footprint(v.holes) for v in foreign], reopen=empty, block=blank)
    for t in range(1, 4):
        panels[f"splice{t}"] = drive(r, {t: d[t-1]})[0]
    outcomes = {k: answer(program, v, g) for k, v in panels.items()}
    two = answer(program, drive(r, {1: d[0], 2: e[1]})[0], g)
    severed = answer(program, drive(r, {1: d[0]}, True)[0], g)
    return outcomes, two, severed


def test(rows, room):
    base = {tuple(row["params"]): row["answers"] for row in rows if row["mechanism"] == "R"}
    assert len(base) == 256
    counts, calls, details = Counter(), [], []
    for v in parameters():
        r = v[0]
        relay, update_r, sever_r = observations("R", v)
        bank, update_q, sever_q = observations("Q", v)
        assert relay == base[v]
        calls.append(bank)
        counts["identical"] += int(bank == relay)
        counts["two_donors_split"] += int(update_r != update_q)
        counts["selector_cut_split"] += int(sever_r != sever_q)
        item = dict(params=list(v), baseline_sha256=sha(pack(bank).encode()),
                    double_R=update_r, double_Q=update_q, sever_R=sever_r, sever_Q=sever_q)
        details.append(item)
        normalize = lambda y: [(x-t-r) % 4 for t, x in enumerate(y, 1)]
        assert normalize(update_r) == [1, 2, 2] and normalize(update_q) == [1, 1, 1]
        assert normalize(sever_r) == [1, 1, 1] and normalize(sever_q) == [1, 0, 0]
    preds = classify(room, calls)
    assert preds == classify(room, calls, reverse=True)
    counts["false_relay"] = sum(out["path"] for out in preds)
    assert all(v == 256 for v in counts.values())
    return dict(n=len(calls), counts=counts, rows=details)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    file = Path(__file__).with_name("batch1.jsonl")
    with tempfile.TemporaryDirectory() as scratch:
        result = test([json.loads(line) for line in file.read_bytes().splitlines()], Path(scratch))
        print(json.dumps(result, indent=2))
