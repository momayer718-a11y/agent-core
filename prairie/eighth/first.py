"""Remove the heavy cart directly after the hit, with no filter on the old outcome."""
from collections import Counter
from world import CAP, board, canonical, emit, starts, update

SEEDS = range(340000, 340512)
TESTS = ("leave", "miss", "mute", "dry", "stay")
KINDS = ("eligible left stayed both rescued harmed first reverse uses depends strong "
         "masked unknown").split()
HEADER = ("seed heavy light hit target apart " + " ".join(TESTS) +
          " prefix period hits coats strong ring")


def test(tables, start, rule):
    x, a, b, q = start
    target = x
    old, normal, alternate = tables
    states, seen, counts = [], {}, []
    for j in range(CAP):
        signal = bool(q[x]) and b//4 == (x+3) % 6
        if not j and rule == "miss" or j and rule == "mute" and x == target:
            signal = False
        if not j or rule == "stay":
            a, i = old[a]
        else:
            i = -1
        b, k = (alternate if signal else normal)[b]
        if k == target and rule == "dry":
            k = -1
        q = update(q, i, k, 16)
        if not q[target]:
            return j+1, (), -1, 0, 0
        x = (x+1) % 6
        state = (x, a if rule == "stay" else -1, b, q)
        if state in seen:
            idx = seen[state]
            if rule != "leave":
                return 0, (), idx+1, 0, 0
            events = counts[idx+1:] + [(signal and (x-1) % 6 == target, k == target)]
            hits, coats = map(sum, zip(*events))
            assert coats and len(events) == len(states)-idx
            return 0, canonical(states[idx:]), idx+1, hits, coats
        seen[state] = j
        states.append(state)
        if rule == "leave":
            counts.append((signal and (x-1) % 6 == target, k == target))
    return -1, (), -1, 0, 0


def run():
    groups, details, cycles = [], [], {}
    for seed in SEEDS:
        tables = board(seed)
        counts = [Counter(), Counter()]
        for key, act in starts(tables):
            _, _, _, x, apart = key
            left, track, prefix, hits, coats = test(tables, act, "leave")
            miss, mute, dry, stay = [test(tables, act, mode)[0] for mode in TESTS[1:]]
            tests = (left, miss, mute, dry, stay)
            strong = left == 0 and hits > 0 and min(miss, mute, dry) > 0
            assert dry != 0
            counts[apart].update(eligible=1, left=left==0, stayed=stay==0,
                both=left==stay==0, rescued=left==0 and stay>0, harmed=left>0 and stay==0,
                first=left==0 and miss>0, reverse=left>0 and miss==0, uses=hits>0,
                depends=hits>0 and mute>0, strong=strong, masked=strong and stay>0,
                unknown=min(tests)<0)
            if not left or miss == 0 or min(tests)<0:
                ring = cycles.setdefault((seed, x, track), len(cycles)+1) if track else 0
                details.append((seed, *key, *tests, prefix, len(track), hits, coats,
                                int(strong), ring))
        for apart, c in enumerate(counts):
            groups.append((seed, apart, *(c[k] for k in KINDS)))
    emit("first.csv", "seed apart "+" ".join(KINDS), groups)
    emit("active.csv", HEADER, details)
    for label in [None, 0, 1]:
        c = [r[2:] for r in groups if label is None or r[1]==label]
        print(label, dict(zip(KINDS, map(sum, zip(*c)), strict=True)))
    print("rings", len(cycles), "with strong starts",
          len({r[-1] for r in details if r[-2]}))
    assert sum(r[2] for r in groups)==219456 and sum(r[2] for r in groups if r[1])==12932


if __name__ == "__main__":
    run()
