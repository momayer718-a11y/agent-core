"""Independent reconstruction of the rank trial by two-request completion formulas."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product

from audit import read

ARMS = ("direct", "rank", "double", "wait", "erased", "stale", "same", "early", "patchA", "patchB")
SCORE = ("runs joint joint_no_slower any_slower harmed one_better transfer net_up net_only "
         "unchanged neutral only_faster slower faster turns waits outside queue service "
         "totalA totalB worstA worstB lateA lateB betterA betterB hurtA hurtB baseA baseB net").split()
EXTRA = ("runs acted split double_turn simultaneous changed_slower last_pair first_gain_on_move "
         "joint_vs_double double_vs_joint joint_vs_same joint_vs_early early_vs_joint "
         "copies changed lost gained").split()


def calendar(stage):
    n, late, rules = {
        "dev": (5, 3, ("00000", "11111", "01010", "10101")),
        "test": (6, 2, ("000000", "111111", "001011", "110100")),
    }[stage]
    menu = [format(v, "0"+str(n)+"b") for v in range(1 << n)]
    actual = read("rank_"+stage+"_arrivals")
    assert len(actual) == 4*(1 << (2*n))
    for i, (l, r, p) in enumerate(product(menu, menu, rules)):
        assert actual[i] == dict(case=str(i), A=l, B=r, priority=p, gap=str(late))
        fields = tuple((14*j+late*int(l[j]), 14*j+late*int(r[j])) for j in range(n))
        opposite = (int(r, 2)*(1 << n)+int(l, 2))*4+((i % 4) ^ 1)
        yield fields, tuple(map(int, p)), opposite


@lru_cache(maxsize=32768)
def decode(text):
    assert len(text) in (10, 12)
    values = tuple(int(letter, 36) for letter in text)
    assert all(v < 30 and 2 <= v % 10 <= 9 for v in values)
    acts = tuple(v//10 for v in values)
    times = tuple(v % 10 for v in values)
    loc = tuple(acts[j % 2:j+1:2].count(1) % 2 for j in range(len(text)))
    assert acts[:2] == (0, 0)
    return acts, times, loc


@lru_cache(maxsize=32768)
def prescribed(text, method, edit):
    acts, times, _ = decode(text)
    for i, act in enumerate(acts):
        if method in ("direct", "erased"):
            assert act == 0
            continue
        if method == "wait":
            assert act == (2 if i >= 2 else 0)
            continue
        hist = list(times[i % 2:i:2])
        if edit >= 0 and edit % 2 == i % 2 and i >= edit:
            hist[edit//2-1] = 2
        if method == "stale":
            hist = hist[:-1]
        if method == "double":
            selected = bool(hist) and min(hist)*2 < hist[-1]
        else:
            selected = any(x < y < hist[-1] for x in hist for y in hist)
        assert act == int(selected)
    return True


def physical(text, arrivals, priorities, penalties):
    cmd, observed, ports = decode(text)
    for i, ((a, b), leader, overhead) in enumerate(zip(arrivals, priorities, penalties, strict=True)):
        s, q = 2*i, 2*i+1
        u, v = a+int(cmd[s] != 0), b+int(cmd[q] != 0)
        if ports[s] != ports[q]:
            finish = u+2, v+2
        elif u == v:
            finish = u+overhead+2+2*leader, v+overhead+4-2*leader
        elif u < v:
            finish = u+2, max(u+2, v)+2
        else:
            finish = max(u, v+2)+2, v+2
        assert finish == (a+observed[s], b+observed[q])
        assert max(finish) < 14*(i+1)


@lru_cache(maxsize=65536)
def score(base, text):
    _, original, _ = decode(base)
    cmd, actual, _ = decode(text)
    new = Counter(runs=1, service=2*len(text), outside=len(text)-cmd.count(0),
                  turns=cmd.count(1), waits=cmd.count(2), net=sum(original)-sum(actual))
    new["queue"] = sum(actual)-new["service"]-new["outside"]
    assert new["queue"] >= 0 and sum(actual) == new["outside"]+new["queue"]+2*len(text)
    for j, tag in enumerate(("A", "B")):
        raw = original[j::2]
        trial = actual[j::2]
        new["base"+tag] = sum(raw)
        new["total"+tag] = sum(trial)
        new["worst"+tag] = max(trial)
        new["late"+tag] = sum(v >= 5 for v in trial)
        damage = (sum(trial) > sum(raw) or max(trial) > max(raw)
                  or new["late"+tag] > sum(v >= 5 for v in raw))
        new["hurt"+tag] = int(damage)
        new["better"+tag] = int(not damage and sum(trial) < sum(raw))
    win = new["betterA"]+new["betterB"]
    bad = new["hurtA"]+new["hurtB"]
    slow = [i for i, n in enumerate(actual) if n > original[i]]
    fast = [i for i, n in enumerate(actual) if n < original[i]]
    new.update(joint=win == 2, joint_no_slower=win == 2 and not slow, any_slower=bool(slow),
               harmed=bool(bad), one_better=win == 1,
               transfer=new["net"] == 0 and new["totalA"] != new["baseA"], net_up=new["net"] > 0,
               net_only=new["net"] > 0 and win != 2, unchanged=actual == original,
               neutral=not win and not bad, only_faster=bool(fast) and not slow,
               slower=len(slow), faster=len(fast))
    assert set(new) == set(SCORE)
    return new, min(fast, default=-1)//2


def logic(arr, pri, row, regime):
    # Supplementary check for fixed, positive overhead. While together,
    # only a clean return, a favored tie and a later disfavored tie can fire.
    if regime == "wave":
        return
    cmd, d, state = decode(row["rank"])
    if regime == "h0":
        assert not any(cmd)
        return
    shared_clean = False
    seen_leader = set()
    target = None
    for i, ((x, y), leader) in enumerate(zip(arr[:-1], pri[:-1], strict=True)):
        if x != y:
            shared_clean = True
        elif shared_clean and (1-leader) in seen_leader:
            target = 2*(i+1)+(1-leader)
            break
        else:
            seen_leader.add(leader)
    assert [i for i, act in enumerate(cmd) if act] == ([] if target is None else [target])


def validate(arr, pri, regime, row, mirror_row, tally, detail):
    n = len(arr)
    price = (1, 3, 1, 3, 1, 3)[:n] if regime == "wave" else (int(regime[-1]),)*n
    main, durations, ports = decode(row["rank"])
    moved = [j for j, act in enumerate(main) if act]
    first = min([arr[j//2][j % 2] for j in moved], default=-1)
    callers = [j for j in moved if arr[j//2][j % 2] == first]
    cut = first//14
    opened = min((i for i in range(n) if ports[2*i] != ports[2*i+1]), default=-1)
    double = [i for i in range(n) if main[2*i] == main[2*i+1] == 1]
    same = any(arr[k][0] == arr[k][1] for k in double)
    logic(arr, pri, row, regime)
    results = {}
    for arm in ARMS:
        reverse = mirror_row[{"patchA": "patchB", "patchB": "patchA"}.get(arm, arm)]
        text = row[arm]
        assert text[::2] == reverse[1::2] and text[1::2] == reverse[::2]
        edit = -1
        if arm in ("patchA", "patchB"):
            eligible = [j for j in callers if (j % 2) == int(arm == "patchB")]
            assert bool(text) == bool(eligible)
            if not eligible:
                continue
            edit = eligible[0]
            assert text[:edit-edit % 2] == row["rank"][:edit-edit % 2]
        physical(text, arr, pri, price)
        acts, ts, loc = decode(text)
        if arm == "same":
            assert tuple(a//2 for a in acts) == main and 1 not in acts
        elif arm == "early":
            for j in range(2, 2*n):
                assert acts[j] == main[2+j % (2*n-2)]
        else:
            assert prescribed(text, arm, edit)
        counts, earlier = score(row["direct"], text)
        tally[arm].update(counts)
        results[arm] = bool(counts["joint"])
        if arm == "rank":
            changed = counts["any_slower"]
            improved = earlier
        if edit >= 0:
            detail.update(copies=1, changed=not acts[edit],
                          lost=results["rank"] and not results[arm],
                          gained=not results["rank"] and results[arm])
    won = results["rank"]
    assert [int(row[x]) for x in ("turn", "split", "double_turn", "simultaneous", "joint")] == [
        cut, opened, int(bool(double)), int(same), int(won)]
    detail.update(runs=1, acted=cut >= 0, split=opened >= 0, double_turn=bool(double),
                  simultaneous=same, changed_slower=changed, last_pair=cut == n-1,
                  first_gain_on_move=cut >= 0 and cut == improved,
                  joint_vs_double=won and not results["double"],
                  double_vs_joint=results["double"] and not won,
                  joint_vs_same=won and not results["same"],
                  joint_vs_early=won and not results["early"],
                  early_vs_joint=results["early"] and not won)


def run(stage):
    if not __debug__:
        raise RuntimeError("keep assertions enabled")
    stem = "rank_"+stage+"_"
    deck = list(calendar(stage))
    observed = {(r["regime"], r["priority"], r["method"]): r for r in read(stem+"scores")}
    forks = {(r["regime"], r["priority"]): r for r in read(stem+"forks")}
    for regime in ("h0", "h1", "h2", "h3", "h4", "wave"):
        traces = read(stem+regime)
        totals, changes = defaultdict(lambda: defaultdict(Counter)), defaultdict(Counter)
        for key, (row, (arr, pri, mirror)) in enumerate(zip(traces, deck, strict=True)):
            assert int(row["case"]) == key
            band = "fixed" if key % 4 < 2 else "changing"
            validate(arr, pri, regime, row, traces[mirror], totals[band], changes[band])
        for band in ("fixed", "changing"):
            for method in ARMS:
                ref = observed.pop((regime, band, method))
                assert all(int(ref[k]) == totals[band][method][k] for k in SCORE)
            ref = forks.pop((regime, band))
            assert all(int(ref[k]) == changes[band][k] for k in EXTRA)
    assert not observed and not forks
    for fn in (score, decode, prescribed):
        fn.cache_clear()


if __name__ == "__main__":
    import sys
    run(sys.argv[1])
    print("all rank decisions, item spans and outcomes verified")
