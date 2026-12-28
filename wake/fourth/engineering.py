"""从工程线公开记录独立求解与计数。无业务连接。"""
from collections import Counter, defaultdict
from itertools import combinations, permutations, product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
E1 = HERE.parent/"application"/"fourth"
E2 = HERE.parent/"shadow"/"fourth"


def check(value, reason):
    if not value:
        raise ValueError(reason)


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def best(stage, remaining, budget):
    # 候选只需列三数，分别为阅读费、确定已收单数、确定待补单数。
    if remaining in (0, 3):
        options = [(0, 3-remaining, remaining)]
    else:
        options = [(0, 0, 0)]
        if stage in ("lmt", "mt"):
            options.append((1 if stage=="lmt" else 2, 3-remaining, remaining))
        if stage != "n":
            options.extend((3*k, 3-remaining if k==remaining else 0, k)
                           for k in range(1,remaining+1))
    feasible = []
    for cost, received, known in options:
        if cost <= budget:
            sent = min((budget-cost)//2, known)
            feasible.append((received+sent, -(cost+2*sent)))
    a, b = max(feasible)
    return a, -b


def delivery():
    books = {"".join(b) for b in permutations("ABC")}
    floors = ["".join(b) for b in product("01", repeat=3)]
    totals = {}
    guesses = 0
    for mask in floors:
        groups = Counter(tuple(sorted(g for g, pending in zip(b, mask) if pending=="1"))
                         for b in books)
        guesses += max(groups.values())
    for key in ("lmt","mt","t","n"):
        doc = load(E1/(key+".json"))
        sums = defaultdict(Counter)
        seen = set()
        for mask in floors:
            for b in range(11):
                plan = doc["plans"][mask][str(b)]
                check(best(key, mask.count("1"), b) == (plan["guarantee"], plan["cost"]), (key, mask, b))
        for row in doc["paths"]:
            book, mask, b = (row[x] for x in ("book", "floor", "budget"))
            check((book, mask, b) not in seen, "duplicate")
            seen.add((book,mask,b))
            pending = {g for g, v in zip(book, mask) if v=="1"}
            cost = 0
            for k, v in row["reads"]:
                check(k[0].lower() in key, "missing signal")
                cost += {"L":1,"M":2,"T":3}[k[0]]
                value = ("".join(sorted(set(book)-pending)) if k=="L" else
                         book if k=="M" else book[int(k[1])])
                check(v==value, "reading")
            for g, a in zip("ABC", row["decision"], strict=True):
                check(a=="?" or a==("R" if g in pending else "C"), "unsafe action")
            sent = row["decision"].count("R")
            unknown = row["decision"].count("?")
            cost += 2*sent
            check((3-unknown, cost)==best(key,len(pending),b), "path not optimal")
            check(cost==row["metrics"]["cost"]<=b, "bill")
            sums[b].update(complete=int(unknown==0), cost=cost, unknown=unknown,
                           missing=len(pending)-sent)
        check(seen==set(product(books,floors,range(11))), "coverage")
        totals[key] = dict(at10=dict(sums[10]), threshold=next((b for b in range(11)
                                                               if sums[b]["complete"]==48),None))
    edge = load(E1/"edge.json")
    outcomes = {}
    for k in ("route", "cut", "drop", "late"):
        outcomes[k] = sum(Counter(g for _,g in p["receipts"])==Counter("ABC") for p in edge[k])
    check(guesses==24 and outcomes==dict(route=48,cut=12,drop=6,late=6), outcomes)
    return dict(plans=352, histories=2112, forced=guesses, budget=totals, receipts=outcomes)


def classify(a):
    # 用整组三个回答直接比对，不调用原始观察者。
    base, donor = a["base"], a["donor"]
    progression = [[(r+j)%4 for j in (1,2,3)] for r in range(4)]
    stable = base in progression
    trans = stable and base==a["off"] and donor in progression and base!=donor and donor==a["cargo"]
    guarded = (trans and base==a["hidden"] and
               a["blank"]==a["naked"]==a["block"]!=base)
    trail = trans and all(a["splice"+str(i+1)]==base[:i]+donor[i:] for i in range(3))
    return dict(stable=stable, transfer=trans, guarded=guarded, first=trans and a["splice1"]==donor,
                path=trail, mask_sensitive=a["blank"]!=a["foreign"])


def leak():
    traces = {}
    confusion = defaultdict(Counter)
    groups = defaultdict(lambda:defaultdict(Counter))
    hits = defaultdict(Counter)
    for batch in range(1,5):
        for line in (E2/f"batch{batch}.jsonl").read_text().splitlines():
            row = json.loads(line)
            key = row["mechanism"]
            params = tuple(row["params"])
            check((key,params) not in traces,"duplicate case")
            a = row["answers"]
            traces[key,params] = a
            pred = classify(a)
            check(pred==row["observer"], "observer disagreement")
            for criterion, decision in pred.items():
                confusion[criterion][("t" if decision==(key in "RPUD") else "f")+("p" if decision else "n")] += 1
            relation = params[0]
            for panel, ys in a.items():
                hits[key][panel] += ys==[(relation+t)%4 for t in (1,2,3)]
            marks = [tuple(x["removed"]) for x in row["host"]["actions"]]
            for size in (1,2,3):
                for subset in combinations(range(3),size):
                    name = "".join(str(k+1) for k in subset)
                    for form,project in (("place",tuple),("count",len)):
                        obs = tuple(project(marks[i]) for i in subset)
                        groups[key,form,name][obs][relation] += 1
    params = list(product(range(4),repeat=4))
    check(set(traces)==set(product("RPUDSGFLHNXCJ",params)), "domain")
    ranks = defaultdict(lambda:defaultdict(dict))
    for (key, form, name), pools in groups.items():
        ranks[key][form][name] = sum(max(counts.values()) for counts in pools.values())
    collision = {}
    for k in ("G","F"):
        collision[k] = sum(all(v==traces[k,p][name] for name,v in traces["R",p].items()
                               if not name.startswith("splice")) for p in params)
    two = load(E2/"boundary.json")["rows"]
    distinct = {s:sum(r[s+"_R"]!=r[s+"_Q"] for r in two) for s in ("double","sever")}
    check(set(tuple(r["params"]) for r in two)==set(params) and len(two)==256,"selector scope")
    check(set(ranks["J"]["place"].values())=={64,256} and ranks["J"]["place"]["123"]==256,"joint")
    return dict(traces=len(traces), scores=hits, max_readable=ranks, observer=confusion,
                same14=collision, split=distinct)


def result():
    return dict(delivery=delivery(), leak=leak())


if __name__=="__main__":
    out = result()
    check(out==load(HERE/"engineering.json"),"engineering results")
    print("OK E1/E2",out["delivery"]["plans"],out["leak"]["traces"])
