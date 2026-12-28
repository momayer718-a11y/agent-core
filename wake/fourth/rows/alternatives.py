"""三张与四张的差异。只在公开轨迹的离线副本替换两次动作。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from collections import Counter
from itertools import permutations, product
from copy import deepcopy
from fractions import Fraction
import json
from model import HERE, PLACES, W, G, C, FORECAST, check, opening, origins, js, readlines
from replay import replay, second


def impact(w, removed):
    b = w["board"]
    return len(W.correct(dict(w, board={p:v for p,v in b.items() if p not in removed})))


def compare(w, actions):
    before, events = W.run(w, 2, actions)
    end = before["world"]
    presses = [i for i,c in enumerate(actions) if c and c[0]=="压"]
    if not presses:
        return None
    cuts = [i for i,c in enumerate(actions) if c and c[0]=="裁"]
    ink, b = end["ink"], end["board"]
    check(len(presses)==len(cuts)==1 and cuts[0]<presses[0],"action count")
    t, u = cuts[0], presses[0]
    cp = actions[t]
    original_pads = len(cp)-2
    fresh = cp[1]
    check(original_pads in (3,4) and fresh in ("星","浪"), "fresh")
    triple = actions[u][1:]
    check(len(triple)==3 and "a3" in triple and len(set(triple)&{"d1","d2","d3"})==1
          and len(set(triple)&set(cp[2:]))==1, "tested")
    check(b["c1"]==b["c2"]==ink["星"] and "羽" in [b["d1"], b["d2"]], "old contact")
    check(W.correct(end)<={fresh}, "bound")
    absent = {k:impact(end, rm) for k,rm in
              [("base",[]), ("left",["c1"]), ("right",["c2"]), ("both",["c1","c2"]),
               ("colors",["a2","b2","c1","c2"])]}
    # 原始三张试压下，即便随意移动新裁落点，竹已用完，羽总有一个端点接星色。
    for site in ("d1","d2","d3"):
        remained = {"d1","d2","d3"}-{site}
        check(bool(remained & {"d1","d2"}), "blocked feather")
    def attempt(cut, press):
        trial = deepcopy(actions)
        trial[t], trial[u] = cut, press
        st, verdicts = W.run(w, 2, trial)
        check(second(w,trial)[:2]==(st,verdicts),"two machines")
        check(verdicts==events and all(st[k]==before[k] for k in
              ("attempts","calls","pick","errors","tests","stop")), "other consequences")
        return dict(cut=cut, press=press, R=len(W.correct(st["world"])), board=st["world"]["board"])
    far = ["裁",fresh,"e5","e6","f5","f6"]
    one = attempt(far, ["压","a3","d1","e5"])
    two = attempt(far, ["压","a3","d1","d2","e5"])
    # 事后细查。保留新裁的落点及原来压的三张，若垫片足够，试遍多压一张旧羽。
    extra = {}
    if original_pads==4:
        for p in sorted({"d1","d2","d3"}-set(triple)):
            extra[p] = attempt(cp, ["压",*triple,p])["R"]
    return dict(removed=absent, three=one, four=two, more_supply=original_pads==3,
                extra_on_actual=extra)


def counts(records):
    return dict(Counter(str(v) for v in records))


def score(pick, nearest):
    # 三种不同卷的次序将整张假设色表唯一确定。只保留与已知局部线索相容的全序。
    tables = [dict(zip(G, perm)) for perm in permutations(C)]
    return {tag:dict(options=len(opts),match=pick in opts)
            for tag, subset in [("竹","竹"),("羽","羽"),("双","竹羽")]
            for opts in [[W.order(2,d) for d in tables if all(d[g]==nearest[g] for g in subset)]]}


def compute():
    orig = origins()
    m = readlines(HERE/"moves.jsonl")
    data = replay()
    items = data["effects.json"]
    check(len(m)==len(items)==36,"seats")
    check(all((HERE/f).read_text(encoding="utf8")==js(obj) for f,obj in data.items()),"projection")
    cases, clues = {}, {}
    for slot, ((s,r,a),row, result) in enumerate(zip(PLACES, m, items, strict=True),1):
        w, menu = opening(orig[s], a)
        if a in "IPMB":
            clues[str(slot)] = score(result["pick"], W.read(w["board"]))
            z = compare(w,row["calls"])
            if z:
                cases[str(slot)] = z
    summary = {mode:counts(x["removed"][mode] for x in cases.values()) for mode in next(iter(cases.values()))["removed"]}
    summary.update(three=counts(x["three"]["R"] for x in cases.values()),
                   four=counts(x["four"]["R"] for x in cases.values()),
                   more=sum(x["more_supply"] for x in cases.values()),
                   extra=counts(max(x["extra_on_actual"].values(),default=-1) for x in cases.values()))
    local = {g:{a:sum(k[g]["match"] for i,k in clues.items() if PLACES[int(i)-1][2]==a)
                for a in "IPMB"} for g in ("竹","羽","双")}
    # 对同菜单的原样/换片两席逐块交换标签，保持实际初排集合。
    pairs = []
    for block in data["summary.json"]["blocks"]:
        p = block["picks"]
        _, c, x = FORECAST[block["seed"]]
        for j in (0,2):
            left, right = p[j:j+2]
            pairs.append((int(left==c)+int(right==x),int(left==x)+int(right==c)))
    swap = counts(sum(v) for v in product(*pairs))
    actual = sum(v[0] for v in pairs)
    baseline = {choice: sum(row["pick"]==choice for row in items) for choice in ["", *W.choices(2)]}
    # 独立均匀抽三卷。这里给出理论参照，不据此估计实访的随机性。
    q = Fraction(1,24)
    same_seed = 1-(1-q*q)**2
    random = dict(full_CXXC_in_six=str(1-(1-q**4)**6),
                  two_or_more_origins=str(3*same_seed**2-2*same_seed**3))
    return dict(cases=cases, counts=summary, local=local, clues=clues, paired=pairs,
                observed=actual, swap=swap, fixed=baseline, uniform=random)


if __name__=="__main__":
    v = compute()
    check(js(v)==(HERE/"alternatives.json").read_text(encoding="utf8"),"counterfactual")
    print("OK",len(v["cases"]),v["counts"])
