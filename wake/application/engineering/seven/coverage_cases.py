"""Finite support checks with synthetic histories. These are not measured trials."""

from collections import Counter
from itertools import permutations, product

from neutral import ALL

PLANTS = list(product((3, 5, 6), ("bind", "carry")))


def delay(plant, mask):
    pair, kind = plant
    present = (pair & mask).bit_count()
    return int(present == 1 or (present == 0 and kind == "bind"))


def transformations():
    for p in permutations(range(3)):
        for inversion in range(8):
            yield [inversion ^ sum(1 << p[j] for j in range(3) if v & (1 << j)) for v in range(8)]


def answer(past, mask):
    return "".join(str(fn(past, mask)) for fn in ALL.values())


def stats(rows):
    totals = {}
    for pair, kind, subset, mask, delay_now, condition, acts in rows:
        first = mask != 7 and not (subset & (1 << mask))
        for group in (("all", "novel", kind) if first else ("all",)):
            table = totals.setdefault(group, {})
            for name, hold in zip(ALL, acts):
                direct = hold == "0"
                table.setdefault(name, Counter()).update(
                    count=1, possible=delay_now, certain=int(condition == "1"), mixed=int(condition == "01"),
                    used=int(direct), hit=int(direct and delay_now), wrong=int(direct and not delay_now),
                    missed=int(not direct and delay_now), guaranteed=int(direct and condition == "1"),
                    uncertain_use=int(direct and condition == "01"),
                    avoidable_miss=int(not direct and condition == "1"))
    return totals


def evaluate():
    transforms = list(transformations())
    cases, mismatches = [], []
    for plant, subset in product(PLANTS, range(128)):
        old = [7]+[x for x in range(7) if subset & (1 << x)]
        possible = [p for p in PLANTS if all(delay(p, s) == delay(plant, s) for s in old)]
        past = ((7, 0, 0, 3),)+((7, 1, 1, 1),)*3
        past += tuple((s, 1, 1+delay(plant, s), 1) for s in old[1:])
        answers = [answer(past, now) for now in range(8)]
        for now in range(8):
            condition = "".join(map(str, sorted({delay(p, now) for p in possible})))
            cases.append([*plant, subset, now, delay(plant, now), condition, answers[now]])
        for i, order in enumerate(transforms):
            changed = tuple((order[m], h, s, d) for m, h, s, d in past)
            for now, baseline in enumerate(answers):
                received = answer(changed, order[now])
                if received != baseline:
                    mismatches.append([*plant, subset, now, i, baseline, received])
    return dict(rows=cases, counts=stats(cases), changes=mismatches,
                relabeled=len(cases)*len(ALL)*len(transforms))
