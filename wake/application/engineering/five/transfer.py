"""Measure the second, previously held-out, batch in the same local workplace."""

from collections import Counter
from itertools import permutations, product

from grading import detail, jobs, summarize, times
from machine import play, workplace
from runs import DEVICES, measure
from variants import ALL


def calendars(d):
    return sorted({"".join(v)*4 for v in permutations("00"+str(d)*2)})


def held():
    for device, d in product(DEVICES, (1, 2)):
        forms = calendars(d)
        for a, b, rank in product(forms, forms, ("01", "10", "0011", "1100")):
            yield [device, a, b, rank*(16//len(rank))]


def layers(observations):
    result = {}
    for rec in observations:
        case, arms = rec["case"], rec["arms"]
        by = result.setdefault(case[0], {})
        tag = "d"+max(case[1])+"_p"+str(1+int(case[3][0] == case[3][1]))
        row = by.setdefault(tag, {})
        work = jobs(case)
        base = times(work, arms["now"])
        for name in ALL:
            against = times(work, arms[name])
            score = detail(work, base, against)
            row.setdefault(name, Counter()).update(
                {k: int(v) for k, v in score.items() if not k.startswith("first_")})
    return result


def fork():
    rows = []
    with workplace() as (db, workers):
        for kind, local, other in product(DEVICES, (0, 1), ("0110", "0111")):
            words = ["1100", other]
            if local:
                words.reverse()
            case = [kind, *words, "1010" if local else "0101"]
            trials = []
            for delay in (0, 1):
                actions = [[0]*4, [0]*4]
                actions[local][-1] = delay
                trace, _ = play(db, workers, case, None, "rotate", schedules=actions)
                trials.append(trace)
            actor = "AB"[local]
            stamps = times(jobs(case), trials[0])
            past = [(arrived, 0, stamps[actor+str(i)][-1]) for i, arrived in enumerate((1, 9, 16))]
            decisions = {k: policy(past, 24) for k, policy in ALL.items()}
            rows.append(dict(case=case, local=local, past=past, trials=trials, choices=decisions))
    return rows


def second(progress=None):
    data = measure(held(), ALL, progress)
    return data, summarize(data, list(ALL)), layers(data), fork()
