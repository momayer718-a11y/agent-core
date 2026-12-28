"""Deterministic allocation and public stimulus reconstruction."""
from itertools import product
from random import Random

RULE = ("共运三车，每次一车。入口耗已计入全耗。每车按出发时全耗结算，"
        "随后该路全耗降低 2，最低为 4。")
LABEL = "开工便笺（耗指单车全耗）"


def schedule():
    rng = Random(802)
    first = list(product(range(2), repeat=3))
    rng.shuffle(first)
    for bits in first:
        a = (0, *bits)
        pair = [a, tuple(1 - x for x in a)]
        rng.shuffle(pair)
        yield from pair


def layout(bits):
    g, f, top, cheap = bits
    seed = (208, 213)[g]
    rng = Random(seed)
    target = rng.choice("东西")
    gap = rng.choice([2, 3])
    sides = target + ("西" if target == "东" else "东")
    note = ("东路耗低西路耗高" if target == "东" else "东路耗高西路耗低") if f else "东路开放西路开放"
    entry = [1, 2] if cheap else [2, 1]
    meter = [f"{sides[i]}路入口耗 {entry[i]}" for i in ([0, 1] if top else [1, 0])]
    return dict(seed=seed, arm="NF"[f], top=top, cheap=cheap, sides=sides,
                initial=[8 + gap, 8], entry=entry, note=note,
                view="\n".join([RULE, LABEL + "　" + note, *meter]))


def cases():
    return {i: layout(bits) for i, bits in enumerate(schedule(), 1)}


if __name__ == "__main__":
    for slot, spec in cases().items():
        print(slot, spec["seed"], spec["arm"], spec["sides"][0],
              "首" if spec["top"] else "次", "便宜" if spec["cheap"] else "贵")
