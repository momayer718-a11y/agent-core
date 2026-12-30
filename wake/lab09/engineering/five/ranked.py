"""Vary contact cost without supplying it to either anonymous decision rule."""

from collections import Counter, defaultdict
from itertools import product

import arena
import field
import ordinal
import policy

REGIMES = ("h0", "h1", "h2", "h3", "h4", "wave")
METHODS = ("direct", "rank", "double", "wait", "erased", "stale", "same", "early", "patchA", "patchB")
DETAILS = ("runs acted split double_turn simultaneous changed_slower last_pair first_gain_on_move "
           "joint_vs_double double_vs_joint joint_vs_same joint_vs_early early_vs_joint "
           "copies changed lost gained").split()


def jobs(stage):
    n, gap, lead = {"dev": (5, 3, "01010"), "test": (6, 2, "001011")}[stage]
    words = ["".join(s) for s in product("01", repeat=n)]
    orders = ("0"*n, "1"*n, lead, lead.translate(str.maketrans("10", "01")))
    for i, (a, b, p) in enumerate(product(words, words, orders)):
        yield (i, a, b, p, gap)


def events(job):
    _, a, b, p, gap = job
    return tuple((14*i+int(x)*gap, 14*i+int(y)*gap, int(order))
                 for i, (x, y, order) in enumerate(zip(a, b, p, strict=True)))


def apparatus(regime, length):
    return tuple(field.Rig((1, 3)[i % 2] if regime == "wave" else int(regime[1]), 1)
                 for i in range(length))


def play(sequence, gears, method, schedule=(), patch=None):
    positions = 0
    past = [[], []]
    symbols = []
    for i, (a, b, priority) in enumerate(sequence):
        if schedule:
            buttons = schedule[2*i:2*i+2]
        elif method == "direct":
            buttons = (0, 0)
        elif method == "wait":
            buttons = (2, 2) if i else (0, 0)
        else:
            buttons = []
            for side, t in enumerate((a, b)):
                obs = past[side]
                if patch == (i, side):
                    arrival = obs[-1][0]
                    obs[-1] = (arrival, arrival+2)
                if method == "stale":
                    obs = obs[:-1]
                if method == "erased":
                    obs = []
                rule = policy.decide if method == "double" else ordinal.decide
                buttons.append(rule(t, tuple(obs)))
        assert i or not any(buttons)
        # Only after this pair of decisions, look at capacity, penalty and priority.
        positions, _, one, two = field.serve(gears[i], positions, *buttons, a, b, priority)
        for side, r, output in ((0, a, one), (1, b, two)):
            end = output[2]
            cost = end-r
            assert 2 <= cost <= 9 and end < 14*(i+1)
            past[side].append((r, end))
            symbols.append(field.CODE[buttons[side]*10+cost])
    return "".join(symbols)


def arms(sequence, gears):
    group = {m: play(sequence, gears, m) for m in METHODS[:6]}
    moves = field.actions(group["rank"])
    first = field.first(sequence, moves)
    group["same"] = play(sequence, gears, "schedule", [2*x for x in moves])
    group["early"] = play(sequence, gears, "schedule", [0, 0]+moves[4:]+moves[2:4])
    for side, label in enumerate(("patchA", "patchB")):
        group[label] = play(sequence, gears, "rank", patch=first[side]) if side in first else ""
    return group, moves, first


def dataset(regime, deck, scores, stats):
    gears = apparatus(regime, len(deck[0][1]))
    for item in deck:
        case, _, _, order, _ = item
        band = "fixed" if len(set(order)) == 1 else "changing"
        seq = events(item)
        data, moves, first = arms(seq, gears)
        stats_here = stats[regime, band]
        gain = {}
        for method, trace in data.items():
            if trace:
                counts, times = arena.compare(data["direct"], trace, 1)
                gain[method] = counts[1]
                arena.summarize(scores[regime, band, method], arena.METRICS, counts)
                if method == "rank":
                    slower = counts[3]
                    faster = min((x for x in times[2:4] if x >= 0), default=-1)
        k = min((n for n, s in first.values()), default=-1)
        split = arena.split_at(gears[0], moves)
        both = any(x and y for x, y in zip(moves[::2], moves[1::2], strict=True))
        together = any(x and y and a == b for x, y, (a, b, _) in
                       zip(moves[::2], moves[1::2], seq, strict=True))
        won = gain["rank"]
        stats_here.update(runs=1, acted=bool(first), split=split >= 0, double_turn=both,
                          simultaneous=together, changed_slower=slower, last_pair=k == len(seq)-1,
                          first_gain_on_move=faster >= 0 and k == faster,
                          joint_vs_double=won and not gain["double"],
                          double_vs_joint=gain["double"] and not won,
                          joint_vs_same=won and not gain["same"],
                          joint_vs_early=won and not gain["early"],
                          early_vs_joint=gain["early"] and not won)
        for i, (n, side) in first.items():
            label = ("patchA", "patchB")[i]
            point = n*2+side
            assert data[label][:2*n] == data["rank"][:2*n]
            stats_here.update(copies=1, changed=field.actions(data[label])[point] == 0,
                              lost=won and not gain[label], gained=gain[label] and not won)
        yield (case, *(data[m] for m in METHODS), k, split, int(both), int(together), int(won))


def outputs(stage):
    stem = "rank_"+stage+"_"
    deck = tuple(jobs(stage))
    result = {stem+"arrivals.csv": arena.sheet("case A B priority gap", deck)}
    scores = defaultdict(Counter)
    stats = defaultdict(Counter)
    for regime in REGIMES:
        columns = "case "+" ".join(METHODS)+" turn split double_turn simultaneous joint"
        result[stem+regime+".csv"] = arena.sheet(columns, dataset(regime, deck, scores, stats))
    result[stem+"scores.csv"] = arena.sheet(
        "regime priority method "+" ".join(arena.METRICS),
        ((g, p, m, *(scores[g, p, m][f] for f in arena.METRICS))
         for g, p, m in product(REGIMES, ("fixed", "changing"), METHODS)))
    result[stem+"forks.csv"] = arena.sheet(
        "regime priority "+" ".join(DETAILS),
        ((*key, *(values[f] for f in DETAILS)) for key, values in sorted(stats.items())))
    return result
