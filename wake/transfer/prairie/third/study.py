"""Generate calibration and holdout tables. P = preemption, B = batching."""
import csv
import itertools
import math
import random
from multiprocessing import Pool

MODES = ("P", "-", "PB", "B")
TRAIN = range(1000, 1096)
TEST = range(5000, 5256)
RULES = [w for w in itertools.product(range(-2, 3), repeat=4) if math.gcd(*w) == 1]
FIFO = (0, 0, -1, 0)


def orders(seed):
    rng = random.Random(seed)
    return [tuple(rng.randint(0, m-1) + (j == 1)
                  for j, m in enumerate((80, 8, 21, 4))) for _ in range(32)]


def simulate(jobs, mode, rule, trace=None):
    a, b, c, d = rule
    preempt, batch = "P" in mode, "B" in mode
    arrival, work, slack, color = map(list, zip(*jobs))
    due = [r+p+s for r, p, s, _ in jobs]
    fixed = [b*u-c*r for u, r in zip(due, arrival)]
    queue = sorted(range(len(jobs)), key=arrival.__getitem__, reverse=True)
    ready = []
    counts = [0]*4
    t = loss = 0
    while queue or ready:
        if not ready:
            t = max(t, arrival[queue[-1]])
        while queue and arrival[queue[-1]] <= t:
            i = queue.pop()
            ready.append(i)
            counts[color[i]] += 1
        ranking = sorted((a*work[i]+fixed[i]+d*counts[color[i]], i) for i in ready)
        first = ranking[0][1]
        group = [first]
        if batch:
            for _, i in ranking[1:]:
                if color[i] == color[first]:
                    group.append(i)
                    if len(group) == 3:
                        break
        step = 1 if preempt else max(work[i] for i in group)
        if trace is not None:
            trace.append([t, t+step, group])
        t += step
        for i in group:
            work[i] -= step
            if work[i] <= 0:
                loss += max(0, t-due[i])
                counts[color[i]] -= 1
                ready.remove(i)
    return loss


def calibrate(rule):
    return [sum(simulate(jobs, m, rule) for jobs in SAMPLES) for m in MODES]


SAMPLES = list(map(orders, TRAIN))


def generate():
    with Pool(4) as pool:
        totals = pool.map(calibrate, RULES)
    with open("fit.csv", "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["a", "b", "c", "d", *MODES])
        writer.writerows(w+tuple(t) for w, t in zip(RULES, totals))
    winners = []
    for mode, col in zip(MODES, zip(*totals)):
        tied = [w for w, v in zip(RULES, col) if v == min(col)]
        print(mode, min(col), tied)
        winners.extend(tied)
    with open("test.csv", "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["seed", "a", "b", "c", "d", *MODES])
        for seed in TEST:
            jobs = orders(seed)
            for w in dict.fromkeys([FIFO]+winners):
                writer.writerow([seed, *w, *(simulate(jobs, m, w) for m in MODES)])


if __name__ == "__main__":
    generate()
