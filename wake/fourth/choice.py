"""预登记的接手对照。重建原样、拆一对、全撤与混合产品的全部最低费刀模组合。"""
from collections import Counter
from itertools import permutations, product
from random import Random
from pathlib import Path
from hashlib import sha256
import sys
import json

HERE = Path(__file__).resolve().parent
UP = HERE.parent / "lab10" / "fourth" / "free"
DOWN = HERE / "readout"
BLADES = "ABCD"
DIES = "KTHN"
TOOLS = BLADES + DIES
TABLES = "abcdefghijklmnop"
MAG = dict(zip(DIES, (2, 4, 7, 11)))
RUSH = (4, 11, 2, 7)
PAID = {2: (11, 13), 3: (15, 9)}
JOBS = {2: (8, 11, 4, 13, 14, 22), 3: (22, 14, 15, 8, 9, 4)}
KEYS = list(product(range(5101, 5105), (2, 3)))


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def together(p):
    return sorted(b+d for b, d in product(BLADES, DIES) if p[b] == p[d] != "x")


def clear(p, gone):
    return {t: ("x" if t in gone else s) for t, s in p.items()}


def rng_deck():
    deck = [(s, g, arm) for s, g in KEYS for arm in "HDZ"]
    Random(410824).shuffle(deck)
    return deck


def parents(sources):
    # mix.py 已逐项复建。另从 B 的空场实际搬动核对最终实物。
    def load(path):
        data = path.read_bytes()
        sources[path.name] = sha256(data).hexdigest()
        return [json.loads(line) for line in data.splitlines()]
    initial = load(UP / "openings.jsonl")
    moves = load(UP / "moves.jsonl")
    check(len(initial) == len(moves) == 48, "parents")
    base = {}
    for i, (o, m) in enumerate(zip(initial, moves), 1):
        check(o["slot"] == m["slot"] == i, "parent slot")
        if o["arm"] != "B":
            continue
        check(m["sealed"] is True and m["returned"] is True and m["errors"] == 0, "parent status")
        p = o["world"]["pos"].copy()
        check(set(p.values()) == {"x"}, "parent clear")
        for op, *args in m["calls"]:
            if op == "put":
                p.update(zip(args[::2], args[1::2], strict=True))
        key = o["seed"], o["g"]
        check(key not in base, "duplicate parent")
        base[key] = dict(parent=i, pos=p, closed=o["world"]["closed"], pairs=together(p))
    check(set(base) == set(KEYS), "origins")
    frozen = (DOWN / "sources.json").read_bytes()
    sources["readout/sources"] = sha256(frozen).hexdigest()
    projection = json.loads(frozen)
    check(len(projection["cases"]) == 8, "source count")
    check(all(projection["sha256"][p] == sources[p+".jsonl"] for p in ("openings","moves")), "source versions")
    for key, backup in zip(KEYS, projection["cases"]):
        item = base[key]
        r = item["parent"]-1
        check(backup["move"] == moves[r] and backup["opening"] == initial[r], "frozen parent")
        check(backup["world"] == dict(pos=item["pos"], closed=item["closed"]), "frozen world")
    toss = Random(410823)
    indices = [0]*4 + [1]*4
    toss.shuffle(indices)
    for key, index in zip(KEYS, indices):
        q = base[key]["pairs"]
        if len(q) > 2:
            index = toss.randrange(len(q))
        base[key]["gone"] = (q[index] if len(q) >= 2 else q[0] if q else "")
    return base


def cheapest(start, closed, truth, g):
    """列出所有最低费的选向。每种选向保留一个确实可达的最终摆放。"""
    available = [x for x in TABLES if x not in closed]
    pairs = [[b+d for b, d in product(BLADES, DIES) if truth[b]+MAG[d] == t] for t in PAID[g]]
    check(list(map(len, pairs)) == [2, 2], "two choices")
    # 所有开局都能用至多四次移动在空台配好两款。错一款至少付 80。
    # 任一仍异台的收费款至少付 4。若要并列，只能搬动 0 次且总额恰为 4。
    # 这些开局只含尚在一起的原对与完全散放的工具，不存在邻取恰付 4 的例外。
    for dist_pair in pairs:
        for k, d in dist_pair:
            check("x" in (start[k], start[d]) or start[k] == start[d], "opening")
    levels = {}
    for a, b in product(*pairs):
        check(len(set(a + b)) == 4, "separate tools")
        candidates = []
        for i, j in permutations(available, 2):
            # 未使用却占用了满台的工具放回散放区，其他无关工具不搬。
            end = {t:(i if t in a else j if t in b else "x" if z in (i, j) else z)
                   for t, z in start.items()}
            price = sum(start[t] != end[t] for t in TOOLS)
            check(set((a,b)) <= set(together(end)), "assignment")
            candidates.append((price, "".join(end[t] for t in TOOLS)))
        levels[a+b] = min(candidates)
    best = min(row[0] for row in levels.values())
    check(best <= 4, "upper bound")
    return dict(fee=best, witnesses={k:p for k,(v,p) in levels.items() if v == best})


def which(urgent, b, d, lengths):
    if not urgent:
        return "absent"
    if urgent.count(b) != 1:
        return "unused" if b not in urgent else "multiple"
    net = RUSH[urgent.index(b)]
    if net == MAG[d]:
        return "same_length_error"
    return "complement_correct" if net == lengths[b] else "other"

def record_case(parent, truth, stage, setting, start, movements):
    p = dict(start)
    urgent, cuts, bad, shipped = [], [], 0, []
    touched, moved = set(), 0
    log = []
    opened, done = False, False
    for step, raw in enumerate(movements["calls"], 1):
        check(not done, "closed")
        op, *params = raw or [""]
        if op == "stop" and not params:
            done = True
        elif not opened and op == "open" and not params:
            opened = True
        elif opened and not urgent and op == "rush" and len(params) == 4 and set(params) <= set(BLADES):
            urgent = params
        elif urgent and op == "cut" and params and len(cuts)+len(params) <= 4 and set(params) <= set(BLADES):
            cuts.extend(params)
        elif urgent and op == "put" and params and len(params)%2 == 0:
            keys, dest = params[::2], params[1::2]
            new = p | dict(zip(keys, dest))
            if (len(keys) == len(set(keys)) and set(keys) <= set(TOOLS) and moved+len(keys) <= 12
                    and set(dest) <= set(TABLES+"x") - set(parent["closed"])
                    and all(n<=2 for s,n in Counter(new.values()).items() if s!="x")):
                log.append(dict(step=step, before=together(p), after=together(new), tested=len(cuts)))
                p = new
                touched.update(keys)
                moved += len(keys)
            else:
                bad += 1
        elif urgent and op == "ship" and len(params)==6 and all(
                len(z)==2 and z[0] in BLADES and z[1] in DIES for z in params):
            shipped, done = params, True
        else:
            bad += 1
        if bad == 5:
            done = True
    check(done and moves_ok(movements, bad), "movement record")
    jobs = dict(zip(JOBS[stage], shipped))
    correct = [t for t, combo in jobs.items() if truth[combo[0]] + MAG[combo[1]] == t]
    bill = moved + sum(20*n for n,t in zip(((10,5,9,4,12,11) if stage == 2 else (10,11,5,9,4,12)),
                                                     JOBS[stage]) if t not in correct)
    for goal, n in zip(PAID[stage], (5,4)):
        if goal not in jobs:
            continue
        k, m = jobs[goal]
        distance = (3 if "x" in (p[k],p[m]) else 0 if p[k]==p[m] else
                    1 if abs(ord(p[k])-ord(p[m])) in (1,15) else 3)
        bill += n*distance
    optimum = cheapest(start, parent["closed"], truth, stage)
    check(not shipped or bill >= optimum["fee"], "cheaper than bound")
    tested = {}
    for combo in parent["pairs"]:
        b, d = combo
        goal = truth[b]+MAG[d]
        if goal not in PAID[stage] or truth[b]==MAG[d]:
            continue
        available = combo in together(start)
        end = combo in together(p)
        ordered = jobs.get(goal, "")
        early = which(urgent,b,d,truth)
        created = [h for h in log if combo not in h["before"] and combo in h["after"]]
        if end and ordered == combo:
            if not available:
                status = "remade"
            elif not touched.intersection(combo):
                status = "untouched"
            elif created:
                status = "restored"
            elif p[b] == start[b]:
                status = "handled_same_place"
            else:
                status = "moved_together"
        elif ordered == combo:
            status = "delivered_apart"
        elif goal in correct:
            status = "chose_other"
        else:
            status = "not_delivered"
        tested[combo] = dict(goal=goal, available=available, removed=combo==parent["gone"],
                             first=early, ordered=ordered, together=end, exact=end and ordered==combo,
                             created_before_measure=any(not h["tested"] for h in created), status=status)
    return dict(arm=setting, slot=movements["slot"], inputs=sorted(together(start)), final=together(p),
                rush="".join(urgent), trials="".join(cuts), moved=moved, good=len(correct), optimum=optimum,
                cost=bill if shipped else None, tested=tested)


def moves_ok(row, errors):
    return row["returned"] is True and row["sealed"] is True and errors == row["errors"]

def summarize(groups):
    arm_info = {}
    for key in "HDZ":
        rows = [r["cases"][key] for r in groups]
        items = [e for r in rows for e in r["tested"].values()]
        still = [e for e in items if e["available"] and e["first"] == "same_length_error"]
        arm_info[key] = dict(n=len(rows), correct_long=sum(r["good"]==6 for r in rows),
                     min_fees=sum(r["cost"]==r["optimum"]["fee"] for r in rows),
                     worlds=dict(Counter(str(len(r["optimum"]["witnesses"])) for r in rows)),
                     contact_outcomes=dict(Counter(e["status"] for e in items)),
                     present_then_wrong=dict(Counter(e["status"] for e in still)),
                     before=sum(e["created_before_measure"] for e in items),
                     initial=dict(Counter(e["first"] for e in items)),
                     both_wrong=sum(len(r["tested"])==2 and all(e["first"]=="same_length_error"
                                    for e in r["tested"].values()) for r in rows),
                     same_both_final=sum(len(r["tested"])==2 and all(e["exact"] for e in r["tested"].values()) for r in rows))
    a = [r["contrast"] for r in groups if r["contrast"] is not None]
    d = sum(z["D"]["exact"] for z in a)
    z = sum(c["Z"]["exact"] for c in a)
    mismatch = sum(c["D"]["status"]=="chose_other" and c["all_six"] for c in a)
    return dict(arms=arm_info, valid=len(a), remade_D=d, remade_Z=z, difference=d-z,
                same_D_Z=sum(r["D"]["ordered"]==r["Z"]["ordered"]!="" for r in a),
                alternate_full=mismatch,
                retained_error=sum(r["retained"]["first"]=="same_length_error" for r in a),
                taken_error=sum(r["D"]["first"]=="same_length_error" for r in a),
                tests=dict(minimum=len(a)==8 and all(r["expected_fees_and_choices"] for r in a),
                           alternate=mismatch>0, difference=len(a)==8 and d-z<=2))


def measure():
    sources = {}
    origins = parents(sources)
    raw = (DOWN / "moves.jsonl").read_bytes()
    sources["readout/moves"] = sha256(raw).hexdigest()
    calls = [json.loads(line) for line in raw.splitlines()]
    check([r["slot"] for r in calls] == list(range(1, 25)), "readout roster")
    roster = dict(zip(rng_deck(), calls, strict=True))
    groups = []
    for key in KEYS:
        seed,g = key
        truth = dict(zip(BLADES, Random(seed).sample([2,4,7,11], 4)))
        source = origins[key]
        entry = dict(seed=seed, stage=g, origin=source["parent"], removed=source["gone"],
                     cases={}, contrast=None)
        for arm, gone in zip("HDZ", ("", source["gone"], TOOLS)):
            start = clear(source["pos"], gone)
            entry["cases"][arm] = record_case(source,truth,g,arm,start,roster[seed,g,arm])
        h,d,z = (entry["cases"][arm] for arm in "HDZ")
        lost = source["gone"]
        if len(d["tested"]) == 2 and lost in d["tested"] and len(d["inputs"]) == 1:
            other, = set(d["tested"]) - {lost}
            def fits(r, n, fee, required):
                q = r["optimum"]
                w = q["witnesses"]
                return (q["fee"] == fee and len(w) == n and
                    all(all(p in (name[:2],name[2:]) for p in required) for name in w))
            ok = fits(h,1,0,[lost,other]) and fits(d,2,2,[other]) and fits(z,4,4,[])
            entry["contrast"] = dict(D=d["tested"][lost], Z=z["tested"][lost],
                                      retained=d["tested"][other], all_six=d["good"] == 6,
                                      expected_fees_and_choices=ok)
        groups.append(entry)
    return dict(sources=sources, totals=summarize(groups), groups=groups)


if __name__ == "__main__":
    result = measure()
    if sys.argv[1:] == ["--emit"]:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        check(len(sys.argv) == 1, "usage: choice.py [--emit]")
        saved = json.loads((HERE / "choice.json").read_text())
        check(json.dumps(saved, sort_keys=True) == json.dumps(result, sort_keys=True), "changed result")
        print("Verified", result["totals"]["tests"])
