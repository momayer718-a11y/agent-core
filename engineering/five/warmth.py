"""Independent renewals, two machines and a passively cooling shared plate."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import accumulate, groupby
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent
GROUPS = {"dev": (581, 588), "hold": (66001, 66320)}
SETTINGS = {
    "shared": ("slow", 4),
    "steady": ("steady", 4),
    "three": ("three", 4),
    "five": ("five", 4),
    "short": ("slow", 3),
    "long": ("slow", 5),
    "split": ("slow", 4),
    "hot": ("slow", 4),
}
ARMS = ("now", "both", "wait", "mix", "left", "right")


def supply(seed, mode):
    result = []
    for side in (0, 1):
        rng = random.Random(f"{seed}/plate/{side}")
        start = rng.randrange(10)
        gaps = {
            "steady": [10],
            "slow": [9] + [10] * 14 + [11],
            "three": [9, 10, 11],
            "five": [8, 9, 10, 11, 12],
        }[mode]
        result.append(list(accumulate([start] + [rng.choice(gaps) for _ in range(95)])))
    return result


def linger(history):
    if len(history) < 4 or history[-1][0]:
        return 0
    work = [total - wait for wait, total in history]
    return int(work[-1] == min(work) < max(work))


def play(arrivals, scene, name, forced=None):
    # Order equal arrivals by actual offer after each side has chosen independently.
    schedule = sorted((a, s, i) for s, line in enumerate(arrivals) for i, a in enumerate(line))
    warm = [-1, -1]
    ready = [0, 0]
    starts = 0
    rows = [[], []]
    histories = [[], []]
    prev = -1
    for a, group in groupby(schedule, key=lambda row: row[0]):
        pending = []
        for _, s, i in group:
            if i:
                assert rows[s][-1][2] < a
            if forced is not None:
                wait = forced[s][i]
            elif name == "both" or name == ("left", "right")[s]:
                wait = linger(histories[s])
            else:
                wait = int(name == "wait")
            pending.append((a + wait, s, wait))
        for send, s, wait in sorted(pending):
            assert send >= prev
            prev = send
            k = s if scene == "split" else 0
            if scene != "hot" and send > warm[k]:
                starts += 1
                ready[k] = send + 3
            done = max(send, ready[k]) + 1
            warm[k] = done + SETTINGS[scene][1]
            rows[s].append([a, send, done])
            histories[s] = histories[s][-15:] + [(wait, done - a)]
    return rows, starts


def modes(result):
    return [[b - a for a, b, _ in row] for row in result[0]]


def trials(seed, scene):
    clocks = supply(seed, SETTINGS[scene][0])
    runs = {name: play(clocks, scene, name) for name in ARMS if name != "mix"}
    orig = modes(runs["both"])
    mixed = []
    for s, acts in enumerate(orig):
        randomizer = random.Random(f"{seed}/place/{s}")
        pieces = [acts[:48], acts[48:]]
        for p in pieces:
            randomizer.shuffle(p)
        mixed.append(sum(pieces, []))
    runs["mix"] = play(clocks, scene, "mix", mixed)
    assert modes(runs["mix"]) == mixed
    first = min(
        ((clocks[s][i], s, i) for s in (0, 1) for i, h in enumerate(orig[s]) if h), default=None
    )
    if first:
        _, side, idx = first
        orig[side][idx] = 0
        removed = play(clocks, scene, "remove", orig)
    else:
        removed = None
    if scene in ("split", "hot"):
        for s, other in enumerate(("right", "left")):
            assert runs["now"][0][s] == runs[other][0][s]
    return runs, first, removed


def costs(before, after):
    old, cold = before
    new, warm = after
    scores = Counter(days=1, starts=warm, avoided=cold - warm)
    accepted = True
    worse = False
    for name, x, y in zip(("a", "b"), old, new, strict=True):
        t = [c - a for a, _, c in x]
        u = [c - a for a, _, c in y]
        change = sum(t) - sum(u)
        slow = sum(a < b for a, b in zip(t, u, strict=True))
        tail = max(u) - max(t)
        late = sum(v > 4 for v in u) - sum(v > 4 for v in t)
        accepted &= change > 0 and tail <= 0 and late <= 0
        worse |= change < 0 or tail > 0 or late > 0
        held = sum(b - a for a, b, _ in y)
        scores.update(
            {
                name + "_saved": change,
                name + "_slower": slow,
                name + "_late": late,
                name + "_held": held,
                "slower": slow,
                "held": held,
                "net": change,
            }
        )
    scores.update(
        joint=int(accepted),
        harmed=int(worse),
        clean=int(accepted and not scores["slower"]),
        totals_down=int(min(scores["a_saved"], scores["b_saved"]) > 0),
    )
    return scores


def influence(original, first, removed):
    if not first:
        return dict(none=1)
    a, s, i = first
    ours, old = original[0], removed[0]
    diff = old[s][i][2] - ours[s][i][2]
    assert diff <= 0
    result = Counter(
        action=1,
        later=int(diff < 0),
        same=int(diff == 0),
        opening_saved=diff,
        starts_avoided=removed[1] - original[1],
    )
    for k in (0, 1):
        name = "own" if s == k else "peer"
        changes = [x[2] - y[2] for x, y in zip(old[k], ours[k], strict=True) if x[0] > a]
        result.update(
            {
                name + "_earlier": int(any(v > 0 for v in changes)),
                name + "_later": int(any(v < 0 for v in changes)),
                name + "_net": sum(changes),
                name + "_positive": int(sum(changes) > 0),
            }
        )
    result["later_both"] = int(min(result["own_net"], result["peer_net"]) > 0)
    result["peer_all"] = sum(x[2] - y[2] for x, y in zip(old[1 - s], ours[1 - s], strict=True))
    result["paid_both"] = int(result["own_net"] + diff > 0 and result["peer_all"] > 0)
    return result


def summarize(group, scene):
    start, end = GROUPS[group]
    aggregate = {name: Counter() for name in ARMS}
    change = {"a": Counter(), "b": Counter()}
    impact = Counter()
    samples = {}
    signature = sha256()
    for seed in range(start, end + 1):
        runs, first, removed = trials(seed, scene)
        signature.update(
            json.dumps([runs, first, removed], sort_keys=True, separators=(",", ":")).encode()
        )
        for name in ARMS:
            aggregate[name].update(costs(runs["now"], runs[name]))
        for side, only in (("a", "right"), ("b", "left")):
            score = costs(runs[only], runs["both"])
            peer = ("a" if side == "b" else "b") + "_saved"
            change[side].update(
                faster=int(score[peer] > 0),
                slower=int(score[peer] < 0),
                same=int(score[peer] == 0),
                other_saved=score[peer],
                avoided=score["avoided"],
            )
        marks = influence(runs["both"], first, removed)
        impact.update(marks)
        count = costs(runs["now"], runs["both"])
        example = dict(seed=seed, counts=count, first=first and list(first), impact=marks)
        samples.setdefault("first", example)
        for label in ("joint", "harmed", "totals_down"):
            if count[label]:
                samples.setdefault(label, example)
        if marks.get("paid_both"):
            samples.setdefault("payment", example)
    return dict(
        totals=aggregate,
        enable=change,
        first_switch=impact,
        examples=samples,
        digest=signature.hexdigest(),
    )


def study(group):
    a, b = GROUPS[group]
    scenes = {scene: summarize(group, scene) for scene in SETTINGS}
    scores = scenes["shared"]["totals"]
    count = scores["both"]["joint"]
    return dict(
        first=a,
        last=b,
        scenes=scenes,
        coverage=4 * count >= b - a + 1,
        timing=(count - scores["mix"]["joint"]) * 10 > b - a + 1,
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("group", choices=GROUPS)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    out = study(args.group)
    if args.check:
        assert out == json.loads((ROOT / f"warmth_{args.group}.json").read_bytes())
        print("Matched heat, actions and receipt effects", args.group)
    else:
        print(json.dumps(out, sort_keys=True, indent=2))
