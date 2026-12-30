"""Second independent calculation, including all six-bit continuations."""

import hashlib
import json
from collections import Counter

import rebuild as ref


def check_return(past, where, invert=False):
    if where is not None and past[where][1] is True:
        cost = past[where][2]
        visible = len(past) <= where+1 or past[where+1][1] is True
        if visible and cost is not None:
            return int((cost > 1) != invert)
    return 1


def invert_return(past, where):
    return check_return(past, where, True)


VERSIONS = dict(single=ref.basic, guard=check_return, flip=invert_return)


def grid():
    words = ["000000000000", "000000010000", "000000000100", "000000000001"]
    return [[w, c, g, o, p, 3, word]
            for w in ["stay", "move", "buffer"] for c in ["shared", "separate", "batch"]
            for g in range(2) for o in ("B", "A") for p in [10, 14] for word in words]


def group(data, priority, cut):
    classes = {}
    labels = []
    for i, block in enumerate(data):
        spec = block["case"]
        wave = spec[-1].find("1")
        if wave < 0 or wave >= 11 or priority not in ("all", spec[3]):
            continue
        stay = block["arms"]["keep"]
        stop = block["arms"]["stop"]
        answer = ref.count_values(stay, stop)
        labels.append((i, answer["gain"], answer["harm"]))
        selected = stop if cut == "stopped" else stay
        if cut == "before":
            horizon = selected[0][wave+1][0]
            observed = []
            for a, delay, send, finish, known in selected[0][:wave+1]:
                visible = [a-horizon, delay, send-horizon if send <= horizon else None]
                if known <= horizon:
                    visible.extend([finish-horizon, known-horizon])
                observed.append(visible)
        else:
            observed = selected[0]
        classes.setdefault(json.dumps(observed), []).append(i)
    positive = {i for i, win, lose in labels if win}
    negative = {i for i, win, lose in labels if lose}
    mixed = [v for v in classes.values() if positive.intersection(v) and negative.intersection(v)]
    lower = sum(min(len(positive.intersection(v)), len(negative.intersection(v))) for v in mixed)
    return dict(count=len(labels), groups=len(classes), mixed_cases=sum(map(len, mixed)),
                mixed=len(mixed), minority=lower, conflicts=mixed)


def visibility(data):
    return {p: {cut: group(data, p, cut) for cut in ("before", "kept", "stopped")}
            for p in ("all", "A", "B")}


def verify(data, scores, views):
    ref.T.assertEqual(len(data), 288)
    ref.verify(grid(), data, scores, VERSIONS)
    ref.same(visibility(data), views)


def calculate(case, n):
    def choose(past, where):
        return 1 if len(past) < 6 else (n >> (11-len(past))) & 1
    return ref.model(case, "script", {"script": choose})


def shrink(trace):
    body = json.dumps(trace, separators=(",", ":")).encode()
    return hashlib.sha256(body).hexdigest()


def confirm_scripts(data, observed):
    ref.T.assertEqual(len(observed), 96)
    for k in range(96):
        i, j = 96+k, 192+k
        left, right = data[i], data[j]
        a, b = left["case"], right["case"]
        ref.same(a[1:], b[1:])
        ref.same([a[0], b[0]], ["move", "buffer"])
        point = a[-1].find("1")
        items, identical, helpful, late = [], [], [], []
        for word in range(64):
            first, second = calculate(a, word), calculate(b, word)
            items.append([shrink(first), shrink(second)])
            if all(x == y for x, y in zip(first[0], second[0])):
                identical.append(word)
            if (ref.count_values(left["arms"]["keep"], first)["gain"] and
                    ref.count_values(right["arms"]["keep"], second)["gain"]):
                helpful.append(word)
                if 6 <= point <= 10 and all(r[1] == 1 for r in first[0][6:point+1]):
                    late.append(word)
        ref.same(observed[k], dict(pair=[i, j], seals=items, equal=identical, useful=helpful, later=late))
