"""Controlled workloads. The observer constructs calendars, never a local selector."""

from itertools import product

from bench import T, play, workplace
from rules import early, envelope, habit

WORLDS = ("stay", "move", "buffer")
CHANNELS = ("shared", "separate", "batch")
FIRST = {"single": envelope}
ZERO = "0"*12


def one(k):
    return "".join(str(int(i == k)) for i in range(12))


def development():
    for world, channel, gate, k in product(WORLDS, CHANNELS, (0, 1), (-1, 6, 8, 11)):
        yield [world, channel, gate, "B", 12, 2, one(k)]


def execute(place, case, variants):
    keep = play(place, case, habit)
    control = play(place, case[:-1]+[ZERO], habit) if case[-1] != ZERO else keep
    arms = dict(direct=play(place, case, None, "direct"), keep=keep,
                stop=play(place, case, habit, "stop"), gap=play(place, case, early))
    for name, local in variants.items():
        arms[name] = play(place, case, local)
        for mode in ("mask", "swap"):
            arms[name+"_"+mode] = play(place, case, local, mode)
    return dict(case=case, arms=arms, calm=control)


def measure(cases, variants=FIRST, progress=None):
    out = []
    with workplace() as place:
        for case in cases:
            T.assertEqual(len(case[-1]), 12)
            T.assertEqual(case[-1][:6], ZERO[:6])
            out.append(execute(place, case, variants))
            if progress is not None:
                progress(len(out))
    return out
