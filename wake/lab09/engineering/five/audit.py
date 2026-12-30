"""Independent checker. No import from the experimental or engineering modules.

Decode complete histories. Verify each decision against its own prefix. Rebuild
resource use on a physical tick calendar. Rescore from sets of item changes.
"""

from collections import Counter, defaultdict
import csv
from functools import lru_cache
from io import StringIO
from itertools import product
import json
from pathlib import Path

RIGS = ("latch", "instant", "hot", "free", "reset", "serial")
SHIFTS = tuple("shift"+str(i) for i in range(1, 7))
ARMS = ("direct", "local", "erased", "wait", "fixed", "stale", "same",
        *SHIFTS, "patchA", "patchB")
SCORE = ("runs joint joint_no_slower any_slower harmed one_better transfer net_up net_only "
         "unchanged neutral only_faster slower faster turns waits outside queue service "
         "totalA totalB worstA worstB lateA lateB betterA betterB hurtA hurtB "
         "baseA baseB net").split()
TIME = ("runs no_turn first_A first_B first_both last_pair split no_change moved_then_same "
        "gain_now gain_later never_faster joint_later joint_not_clean joint_only_local "
        "joint_only_hold joint_vs_stale stale_vs_joint shift_wins earlier_shift "
        "patches patch_changed patch_outcome patch_lost patch_gained").split()


def read(name):
    with Path(name+".csv").open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def arrivals(stage):
    menu = [format(n, "08b") for n in range(256)]
    if stage == "dev":
        words = [s for s in menu if s[4:] == s[:4]]
        delay, rules = 3, ("01010101", "10101010")
    elif stage == "test":
        words = [s for s in menu if s.count("1") == 3]
        delay, rules = 2, ("00110110", "11001001")
    else:
        raise ValueError(stage)
    expected, index = [], {}
    for i, (a, b, priority) in enumerate(product(words, words, rules)):
        expected.append(dict(case=str(i), A=a, B=b, priority=priority, gap=str(delay)))
        index[a, b, priority] = i
    assert expected == read(stage+"_arrivals")
    assert len(expected) == {"dev": 512, "test": 6272}[stage]
    for w in expected:
        reverse = "".join("0" if ch == "1" else "1" for ch in w["priority"])
        pairs = tuple((int(x)*delay, int(y)*delay, int(p))
                      for x, y, p in zip(w["A"], w["B"], w["priority"], strict=True))
        yield int(w["case"]), index[w["B"], w["A"], reverse], pairs


@lru_cache(maxsize=32768)
def slot(setup, i, j, leader, pa, pb, outside_a, outside_b):
    """Tick simulation. Jobs stay ready across ticks until an idle port admits them."""
    submitted = i+outside_a, j+outside_b
    positions = pa, pb
    clock = [0, 0]
    began = {}
    conflict = pa == pb and submitted[0] == submitted[1]
    for t in range(12):
        if conflict and t == submitted[0]:
            clock[pa] = t+setup
        for side in (leader, 1-leader):
            channel = positions[side]
            if side not in began and submitted[side] <= t and clock[channel] <= t:
                began[side] = t
                clock[channel] = t+2
        if len(began) == 2:
            break
    assert len(began) == 2 and max(clock) < 12
    if pa == pb:
        assert set(range(began[0], began[0]+2)).isdisjoint(range(began[1], began[1]+2))
    return began[0]+2-i, began[1]+2-j


@lru_cache(maxsize=65536)
def decode(text):
    raw = tuple(divmod(int(ch, 36), 10) for ch in text)
    assert all(a in (0, 1, 2) and 2 <= n <= 8 for a, n in raw)
    return tuple(a for a, n in raw), tuple(n for a, n in raw)


def price(machine, act):
    return int(act == 2 or act == 1 and machine != "instant")


@lru_cache(maxsize=32768)
def ports(machine, acts):
    if machine == "serial":
        return (0,)*len(acts)
    if machine == "reset":
        return tuple(int(a == 1) for a in acts)
    return tuple(acts[i % 2:i+1:2].count(1) % 2 for i in range(len(acts)))


def device(machine, pairs, trace):
    actions, duration = decode(trace)
    assert len(duration) == len(pairs)*2
    positions = ports(machine, actions)
    setup = {"hot": 3, "free": 0, "serial": 0}.get(machine, 2)
    for pair, (a, b, lead) in enumerate(pairs):
        i = 2*pair
        expected = slot(setup, a, b, lead, positions[i], positions[i+1],
                        price(machine, actions[i]), price(machine, actions[i+1]))
        assert expected == duration[i:i+2], (machine, pairs, trace, pair, expected)
    return positions


@lru_cache(maxsize=65536)
def choices(word, patch=-1, lag=False):
    """Recompute from local duration comparisons, never from the other word."""
    _, values = decode(word)
    seen = tuple(2 if j+1 == patch else value for j, value in enumerate(values))
    picks = []
    for i in range(len(seen)):
        h = seen[:max(0, i-int(lag))]
        picks.append(int(bool(h) and any(2*x < h[-1] for x in h[:-1])))
    return tuple(picks)


def action_check(machine, pairs, runs, key_log):
    main, dur = decode(runs["local"])
    # Arrival offsets are at most 3, and validated end times precede the next pair.
    punches = {j: 12*(j//2)+pairs[j//2][j % 2] for j in range(16) if main[j] == 1}
    first = min(punches.values(), default=-1)
    selected = [j for j, t in punches.items() if t == first]
    who = sum(1 << (j % 2) for j in selected)
    first_pair = first//12
    for name in ARMS:
        trace = runs[name]
        patch = name.startswith("patch")
        if patch:
            s = int(name == "patchB")
            assert bool(trace) == bool(who & (1 << s))
            if not trace:
                continue
            assert trace[:2*first_pair] == runs["local"][:2*first_pair]
        actual, spent = decode(trace)
        assert actual[:2] == (0, 0)
        if name in ("erased", "direct"):
            assert not any(actual)
        elif name in ("wait", "fixed"):
            assert actual[2:] == ((2 if name == "wait" else 1),)*14
        elif name == "same":
            assert actual == tuple(2*price(machine, a) for a in main)
        elif name in SHIFTS:
            shift = int(name[-1])
            for j, act in enumerate(main[2:], 2):
                assert actual[2+(j-2+2*shift) % 14] == act
            assert all(actual[s::2].count(1) == main[s::2].count(1) for s in range(2))
        else:
            for side in range(2):
                patch_index = first_pair if patch and side == int(name == "patchB") else -1
                want = choices(trace[side::2], patch_index, name == "stale")
                assert actual[side::2] == want
                if patch_index >= 0:
                    assert want[patch_index] == 0
        if name == "local":
            # Full prescribed visible key, with original arrivals and completions.
            for side in range(2):
                history = ()
                for t, pair in enumerate(pairs):
                    a = 12*t+pair[side]
                    if history:
                        assert history[-1][1] < a
                    key = (a, history)
                    choice = actual[2*t+side]
                    assert key_log.setdefault(key, choice) == choice
                    history += ((a, a+spent[2*t+side]),)
        if name in ("local", "direct", "erased"):
            assert not any(x == 2 for x in actual)
    return first_pair, first, who


def mirror(r, reverse):
    for name in ARMS:
        alternate = {"patchA": "patchB", "patchB": "patchA"}.get(name, name)
        word = r[name]
        other = reverse[alternate]
        assert word[::2] == other[1::2] and word[1::2] == other[::2]


def details(values):
    return [(sum(values[k::2]), max(values[k::2]), sum(int(v >= 5) for v in values[k::2]))
            for k in range(2)]


@lru_cache(maxsize=32768)
def score(machine, baseline, text):
    base = decode(baseline)[1]
    cmd, val = decode(text)
    old, new = details(base), details(val)
    advanced, harmed = set(), set()
    slow = {p for p, x in enumerate(val) if x > base[p]}
    fast = {p for p, x in enumerate(val) if x < base[p]}
    out = {"runs": 1, "totalA": new[0][0], "totalB": new[1][0], "baseA": old[0][0],
           "baseB": old[1][0], "faster": len(fast), "slower": len(slow)}
    for side, name in enumerate("AB"):
        if any(a < b for a, b in zip(old[side], new[side], strict=True)):
            harmed.add(name)
        elif new[side][0] < old[side][0]:
            advanced.add(name)
        out["worst"+name], out["late"+name] = new[side][1:]
        out["better"+name] = name in advanced
        out["hurt"+name] = name in harmed
    net = sum(base)-sum(val)
    outside = sum(price(machine, item) for item in cmd)
    joint = len(advanced) == 2
    out.update(joint=joint, joint_no_slower=joint and not slow, any_slower=bool(slow),
               harmed=bool(harmed), one_better=len(advanced) == 1,
               transfer=(net == 0 and old[0][0] != new[0][0]),
               net_up=net > 0, net_only=net > 0 and not joint, unchanged=val == base,
               neutral=not advanced and not harmed, only_faster=bool(fast) and not slow,
               turns=cmd.count(1), waits=cmd.count(2), outside=outside,
               queue=sum(x-2-price(machine, a) for x, a in zip(val, cmd, strict=True)),
               service=32, net=net)
    assert set(out) == set(SCORE)
    assert out["totalA"]+out["totalB"] == out["queue"]+outside+32 and out["queue"] >= 0
    if machine == "serial":
        assert net <= 0
    times = [min((j//2 for j in group if j % 2 == side), default=-1)
             for group in (slow | fast, fast, slow) for side in range(2)]
    return out, times


def tally(machine, pairs, r, totals, timing, keys):
    k, tick, side_mask = action_check(machine, pairs, r, keys)
    decisions = {}
    for method in ARMS:
        if not r[method]:
            continue
        pos = device(machine, pairs, r[method])
        values, marks = score(machine, r["direct"], r[method])
        totals[method].update(values)
        decisions[method] = values["joint"]
        if method == "local":
            split = next((n for n in range(8) if pos[2*n] != pos[2*n+1]), -1)
            times = marks
            main = values
    won = decisions["local"]
    count = sum(decisions[name] for name in SHIFTS)
    wanted = (k, tick, side_mask, split, *times, int(won), int(main["joint_no_slower"]), count)
    fields = "turn moment who split changeA changeB fasterA fasterB slowerA slowerB joint clean shifts"
    assert [int(r[key]) for key in fields.split()] == list(wanted)
    moved = min([8]+[x for x in times[2:4] if x >= 0])
    earlier = sum(decisions[name] and 1 in decode(r[name])[0][:2*max(k, 0)] for name in SHIFTS)
    timing.update(runs=1, no_turn=k < 0, first_A=side_mask == 1, first_B=side_mask == 2,
                  first_both=side_mask == 3, last_pair=k == 7, split=split != -1,
                  no_change=main["unchanged"], moved_then_same=k >= 0 and main["unchanged"],
                  gain_now=moved == k, gain_later=k < moved < 8, never_faster=moved == 8,
                  joint_later=won and moved > k, joint_not_clean=won and main["slower"] > 0,
                  joint_only_local=won and not decisions["same"],
                  joint_only_hold=decisions["same"] and not won,
                  joint_vs_stale=won and not decisions["stale"],
                  stale_vs_joint=decisions["stale"] and not won, shift_wins=count,
                  earlier_shift=earlier)
    for name in ("patchA", "patchB"):
        if r[name]:
            before, after = decode(r["local"]), decode(r[name])
            j = k*2+int(name == "patchB")
            timing.update(patches=1, patch_changed=before[0][j] != after[0][j],
                          patch_outcome=before[1] != after[1], patch_lost=won and not decisions[name],
                          patch_gained=decisions[name] and not won)


def counterexample():
    samples = json.loads(Path("opposite.json").read_text(encoding="ascii"))
    cases = {(x["arrival_B"], x["decision_A"]): x for x in samples}
    assert len(samples) == len(cases) == 4
    for (b, choice), r in cases.items():
        assert b in (24, 27) and choice in (0, 1)
        arrivals = (0, 3, 12, 12, 24, b)
        trace = r["trace"]
        cmd, dur = decode(trace)
        assert cmd == (0, 0, 0, 0, choice, 0)
        assert dur[:4] == (2, 2, 6, 4)
        assert dur[4:] == ((3, 2) if choice else (4, 6) if b == 24 else (2, 2))
        pos = device("latch", [(0, 3, 0), (0, 0, 1), (0, b-24, 0)], trace)
        for i, item in enumerate(r["times"]):
            a = arrivals[i]
            receipt = a+cmd[i]
            done = a+dur[i]
            assert item == dict(id="AB"[i % 2]+str(i//2), arrived=a, action=cmd[i], port=pos[i],
                                collision=i in (2, 3) or (i >= 4 and b == 24 and choice == 0),
                                times=[receipt, done-2, done], outside=cmd[i],
                                queue=done-2-receipt, service=2, total=dur[i], late=dur[i] > 4)


def run(stage):
    if not __debug__:
        raise RuntimeError("keep assertions enabled")
    cases = list(arrivals(stage))
    summary = {(x["machine"], x["method"]): x for x in read(stage+"_scores")}
    times = {x["machine"]: x for x in read(stage+"_forks")}
    assert len(summary) == len(RIGS)*len(ARMS) and len(times) == len(RIGS)
    raw = StringIO()
    report = csv.writer(raw, lineterminator="\n")
    report.writerow(["rig", "runs", "traces", "jobs", "policy_calls", "distinct_histories",
                     "distinct_turn_histories", "mirror_checks", "patches"])
    for rig in RIGS:
        tab = read(stage+"_"+rig)
        assert len(tab) == len(cases)
        totals, numbers, keys = defaultdict(Counter), Counter(), {}
        for j, swap, pairs in cases:
            r = tab[j]
            assert int(r["case"]) == j
            mirror(r, tab[swap])
            tally(rig, pairs, r, totals, numbers, keys)
        for method in ARMS:
            observed = summary[rig, method]
            expected = {k: str(totals[method][k]) for k in SCORE}
            assert observed == dict(expected, machine=rig, method=method), (rig, method, expected)
        want = {k: str(numbers[k]) for k in TIME}
        assert times[rig] == dict(want, machine=rig), (rig, want)
        traces = sum(c["runs"] for c in totals.values())
        report.writerow([rig, len(cases), traces, 16*traces, len(cases)*16, len(keys),
                         sum(keys.values()), len(cases), numbers["patches"]])
    if stage == "dev":
        counterexample()
    for fn in (decode, choices, ports, score, slot):
        fn.cache_clear()
    return {stage+"_audit.csv": raw.getvalue()}


if __name__ == "__main__":
    import sys
    print(next(iter(run(sys.argv[1]).values())), end="")
