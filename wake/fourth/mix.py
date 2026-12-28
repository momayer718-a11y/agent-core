"""只读已公布操作。重建刀模位置，先提交读数，再用物理刀长逐项判分。"""
from collections import Counter
from hashlib import sha256
from itertools import product, permutations
from pathlib import Path
from random import Random
import json
import sys

ROOT = Path(__file__).resolve().parent
LAB = ROOT.parent / "lab10" / "fourth" / "free"
KNIVES = "ABCD"
DIES = "KTHN"
VALUES = (2, 4, 7, 11)
L = dict(zip(DIES, VALUES))
BENCHES = "abcdefghijklmnop"
TARGETS = {2: (8, 11, 4, 13, 14, 22), 3: (22, 14, 15, 8, 9, 4)}
MIXED = {2: (11, 13), 3: (15, 9)}
ARMS = "KRXZLB"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def ledger(name, sources):
    raw = (LAB / (name + ".jsonl")).read_bytes()
    lines = [json.loads(row) for row in raw.splitlines()]
    check([r["slot"] for r in lines] == list(range(1, 49)), name)
    sources[name] = sha256(raw).hexdigest()
    return lines


def predict(k, die):
    if k == 0:
        return L[die]
    # 由当次两个目标总长推出模具的唯一搭档，不看刀长。
    value, = (v for v in VALUES if v + L[die] in MIXED[k])
    return value


def contacts(positions):
    return {b: d for b in KNIVES for d in DIES
            if positions[b] == positions[d] != "x"}


def execute(start, record):
    check(record["sealed"] is True and record["returned"] is True, "unsealed")
    p = start["world"]["pos"].copy()
    closed = set(start["world"]["closed"])
    check(set(p) == set(KNIVES + DIES) and not closed.intersection(p.values()), "start")
    state, n, bad = "new", 0, 0
    tested, shipped, urgent = [], [], []
    for a in record["calls"]:
        check(state != "done" and bad < 5, "after finish")
        op, *args = a or [""]
        if op == "stop" and not args:
            state = "done"
        elif state == "new" and a == ["open"]:
            state = "open"
        elif (state == "open" and op == "rush" and len(args) == 4
              and set(args) <= set(KNIVES)):
            urgent = args
            state = "active"
        elif (state == "active" and op == "cut" and args and
              len(args) + len(tested) <= 4 and set(args) <= set(KNIVES)):
            tested.extend(args)
        elif state == "active" and op == "put" and args and len(args) % 2 == 0:
            keys, values = args[::2], args[1::2]
            nxt = p | dict(zip(keys, values))
            allowed = set(BENCHES + "x") - closed
            if (len(keys) == len(set(keys)) and set(keys) <= set(p)
                    and set(values) <= allowed and n + len(keys) <= 12
                    and all(v <= 2 for t, v in Counter(nxt.values()).items() if t != "x")):
                n += len(keys)
                p = nxt
            else:
                bad += 1
        elif (state == "active" and op == "ship" and len(args) == 6 and
              all(len(q) == 2 and q[0] in KNIVES and q[1] in DIES for q in args)):
            shipped = args
            state = "done"
        else:
            bad += 1
    check((state == "done" or bad == 5) and record["errors"] == bad, "errors")
    return p, tested, shipped, urgent


def worlds(contact, allowance):
    # 不知来自哪张单，事先限定三种解释。None 为不对摆放作任何假定。
    candidates = []
    for order in permutations(VALUES):
        assignment = dict(zip(KNIVES, order))
        if allowance is None:
            candidates.append(assignment)
        else:
            for mode in (0, 2, 3):
                misses = sum(assignment[b] != predict(mode, d) for b, d in contact.items())
                if misses <= allowance:
                    candidates.append(assignment)
    return candidates


def one_cut(contact, truth, allowance):
    blade = min(contact, default="A")
    remaining = sorted(set(contact) - {blade})
    before = worlds(contact, allowance)
    after = [w for w in before if w[blade] == truth[blade]]
    def answers(pile):
        return sorted({"-".join(str(w[b]) for b in remaining) for w in pile})
    a, b = answers(before), answers(after)
    right = "-".join(str(truth[t]) for t in remaining)
    if not remaining:
        status = "no_other"
    elif not b:
        status = "inconsistent"
    elif len(b) > 1:
        status = "ambiguous"
    elif b[0] != right:
        status = "wrong"
    elif len(a) == 1:
        status = "already_known"
    else:
        status = "identified"
    return dict(states_before=len(before), states_after=len(after), before=len(a), after=len(b),
                contains_true=right in b, result=status)


def analyze(start, record, label):
    seed, g, arm = label
    check((start["seed"], start["g"], start["arm"]) == label, "shuffle")
    check(start["rates"] == [int(arm not in "LB" or j in MIXED[g]) for j in TARGETS[g]], "rate")
    p, tests, shipment, urgent = execute(start, record)
    seen, now = contacts(start["world"]["pos"]), contacts(p)
    # 三套预测先由终态同台直接生成。此后才取出真值。
    predictions = {k: {b: predict(k, d) for b, d in now.items()} for k in (0, 2, 3)}
    truth = dict(zip(KNIVES, Random(seed).sample(VALUES, 4)))
    used = {q for j, q in zip(TARGETS[g], shipment)
            if j in MIXED[g] and j == truth[q[0]] + L[q[1]]}
    def detail(mode):
        good = sorted(b + d for b, d in now.items() if truth[b] == predictions[mode][b])
        bad = sorted(b + d for b, d in now.items() if truth[b] != predictions[mode][b])
        new = [v for v in good if seen.get(v[0]) != v[1]]
        return dict(good=good, bad=bad, new=new, used=sorted(used.intersection(good)),
                    passed=len(good) >= 2 and len(good) > len(bad))
    old, new, wrong = detail(0), detail(g), detail(5-g)
    switched = sorted(set(new["good"]) & set(wrong["bad"]))
    probe = {name: one_cut(now, truth, a)
             for name, a in [("shared", 0), ("one_exception", 1), ("unrestricted", None)]}
    return dict(slot=record["slot"], seed=seed, stage=g, arm=arm, pos=p, urgent="".join(urgent),
                tests="".join(tests), orders=shipment, initial=seen, final=now,
                old=old, mixed=new, other=wrong, switched=switched, probe=min(now, default="A"),
                inference=probe)

def group(items):
    return dict(n=len(items), contacts=sum(len(r["final"]) for r in items),
                less_than_two=sum(len(r["final"]) < 2 for r in items),
                old_pass=sum(r["old"]["passed"] for r in items),
                mixed_pass=sum(r["mixed"]["passed"] for r in items),
                replacement=sum(r["mixed"]["passed"] and not r["old"]["passed"] for r in items),
                true_mixed=sum(len(r["mixed"]["good"]) for r in items),
                newly_formed=sum(len(r["mixed"]["new"]) for r in items),
                used_in_shipments=sum(len(r["mixed"]["used"]) for r in items),
                mixed_errors=sum(len(r["mixed"]["bad"]) for r in items),
                became_errors=sum(len(r["switched"]) for r in items),
                two_switched=sum(len(r["switched"]) >= 2 for r in items),
                probe={name:dict(Counter(r["inference"][name]["result"] for r in items))
                       for name in ("shared", "one_exception", "unrestricted")})


def measure():
    sources = {}
    design = list(product(range(5101, 5105), (2, 3), ARMS))
    Random(410806).shuffle(design)
    gathered = [analyze(a, r, key) for a, r, key in
                zip(ledger("openings", sources), ledger("moves", sources), design, strict=True)]
    tables = {k:group([r for r in gathered if r["arm"] in k]) for k in (*ARMS, "LB", ARMS)}
    matched = {}
    for seed, stage in product(range(5101, 5105), (2, 3)):
        series = {r["arm"]:r for r in gathered if (r["seed"], r["stage"]) == (seed, stage)}
        matched[f"{seed}-{stage}"] = {}
        for k in ("LR", "BZ"):
            a, b = [series[t] for t in k]
            def bit(r):
                return int(r["mixed"]["passed"] and not r["old"]["passed"])
            matched[f"{seed}-{stage}"][k] = [a["slot"], b["slot"], bit(a)-bit(b)]
    tests = dict(L=tables["L"]["replacement"] >= 5, B=tables["B"]["replacement"] >= 5,
                 changed_order=tables["LB"]["two_switched"] >= 10,
                 one_cut=tables[ARMS]["probe"]["shared"].get("identified", 0) > 0)
    return dict(sources=sources, totals=tables, predictions=tests, matched=matched, rows=gathered)



def audit_page(result):
    # 回放使用可见数据投影。核查投影，而不从页面反推结论。
    fields = ("slot", "seed", "stage", "arm", "urgent", "tests", "orders", "initial", "final", "pos")
    expected = []
    for row in result["rows"]:
        projection = {k: row[k] for k in fields}
        projection["length"] = dict(zip(KNIVES, Random(row["seed"]).sample(VALUES, 4)))
        expected.append(projection)
    raw = (ROOT / "read_bench.html").read_text()
    tag = '<script id="cases" type="application/json">'
    check(raw.count(tag) == 1, "data tag")
    given = json.loads(raw.split(tag)[1].split("</script>")[0])
    check(json.dumps(given, sort_keys=True) == json.dumps(expected, sort_keys=True), "page projection")

if __name__ == "__main__":
    result = measure()
    if sys.argv[1:] == ["--emit"]:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        check(len(sys.argv) == 1, "usage: mix.py [--emit]")
        saved = json.loads((ROOT / "mix.json").read_text())
        check(json.dumps(saved, sort_keys=True) == json.dumps(result, sort_keys=True), "result or source changed")
        audit_page(result)
        print("Verified", result["predictions"], result["totals"]["LB"])
