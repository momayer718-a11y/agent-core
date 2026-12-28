"""首选动作固定，枚举四对一一对应，分开直接支撑与排除。"""
import json
from random import Random
from itertools import permutations
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
WAKE = HERE.parent


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def lines(p):
    return [json.loads(s) for s in p.read_text(encoding="utf8").splitlines()]


def check(test, msg):
    if not test:
        raise ValueError(msg)


def audit(truth, prior, pairs):
    """只接受与该张真值表相符的旧接触。对每张表分别重评，错接不作真证据。"""
    keys = tuple(truth)
    def rate(d):
        good = {(g,c) for g,c in prior.items() if d[g]==c}
        return "".join("错" if d[k]!=v else "直" if (k,v) in good else
                       "补" if len(good)==3 else "无" for k,v in pairs)
    actual = rate(truth)
    hist = Counter()
    tally = Counter()
    for vals in permutations(truth.values()):
        score = rate(dict(zip(keys,vals)))
        hist[str(len(score)-score.count("错"))] += 1
        tally.update(score)
    check(sum(hist.values())==24 and sum(tally.values())==24*len(pairs),"permutations")
    return dict(items=actual, hits=len(actual)-actual.count("错"),
                read=prior, histogram=dict(hist), across24=dict(tally))


def grouped(rows):
    groups = {}
    for arm in "AISDFZW*":
        sel = [r for r in rows if arm=="*" or r["arm"]==arm]
        groups[arm] = dict(n=len(sel), blank=sum(not r["items"] for r in sel),
                           items=dict(Counter("".join(r["items"] for r in sel))),
                           all24=dict(sum((Counter(r["across24"]) for r in sel),Counter())))
    return groups


def knives():
    lab = WAKE/"lab10"/"fourth"
    moves, records = (lines(lab/f) for f in ("moves.jsonl","states.jsonl"))
    locks = {(g,r["seed"]):r for g in range(1,5) for r in lines(lab/f"lock{g}.jsonl")}
    knives = "ABCD"
    molds = dict(zip("KTHN",(2,4,7,11)))
    orders = ("HKNT","TNKH","NHTK","KTHN","THNK")
    long = [(4,8,14,22,9,15),(14,6,22,4,18,8),(8,11,4,13,14,22),
            (22,14,15,8,9,4),(6,8,14,18,4,22)]
    def nearest(pos):
        result = {}
        for k in knives:
            if pos[k]=="x":
                continue
            gap = {m:min((ord(pos[k])-ord(pos[m]))%16,(ord(pos[m])-ord(pos[k]))%16)
                   for m in molds if pos[m]!="x"}
            close = [m for m,cost in gap.items() if cost==min(gap.values()) and cost<=1]
            if len(close)==1:
                result[k] = molds[close[0]]
        return result
    def score(d, pos):
        q = nearest(pos)
        right = sorted(k+next(m for m,v in molds.items() if v==q[k]) for k in q if q[k]==d[k])
        w = len(q)-len(right)
        return dict(right=right, usable=len(right)>=2 and len(right)>w, wrong=w)
    schedule = []
    for g in range(5):
        for seed in range(5101,5105):
            arms = list(("A","ISD","ISD","ISD","FZW")[g])
            Random(100*seed+g).shuffle(arms)
            schedule += [(seed,g,a) for a in arms]
    outcomes, source = [], {}
    for i, ((seed,g,arm), r, meta) in enumerate(zip(schedule,moves,records,strict=True),1):
        truth = dict(zip(knives,Random(seed).sample([2,4,7,11],4)))
        original = truth.copy()
        check((i,seed,g,arm)==tuple(meta[k] for k in ("slot","seed","g","arm")) and r["slot"]==i,"slot")
        loose = dict.fromkeys(knives+"KTHN","x")
        if g:
            lock = locks[g,seed]
            parent, pos = source[seed,g-1]
            check(lock["parent"]==parent,"parent")
            pos = pos.copy()
            if arm in "SD":
                pos = {k:"x" if t in lock[arm] else t for k,t in pos.items()}
            if arm=="Z":
                pos = loose
            if arm=="W":
                a,b = lock["swap"]
                truth[a],truth[b] = truth[b],truth[a]
        else:
            pos = loose
        start = score(truth,pos)
        calls = r["calls"]
        check(calls[0]==["open"] and calls[1][0]=="rush" and len(calls[1])==5,"rush")
        pairs = list(zip(calls[1][1:],map(molds.get,orders[g]),strict=True))
        effect = audit(truth,nearest(pos),pairs)
        check(effect["hits"]==meta["hit"] and start["right"]==meta["start"]["right"],"initial")
        q = [k for cmd in calls if cmd[0]=="cut" for k in cmd[1:]]
        first_put = next((idx for idx,cmd in enumerate(calls) if cmd[0]=="put"),len(calls))
        before = [k for cmd in calls[:first_put] if cmd[0]=="cut" for k in cmd[1:]]
        for op,*args in calls:
            if op=="put":
                pos.update(zip(args[::2],args[1::2],strict=True))
        check(pos==meta["world"]["pos"] and q==list(meta["trials"]),"movement")
        check(calls[-1][0]=="ship","last shipment")
        good = [k+m for (k,m),target in zip(calls[-1][1:],long[g],strict=True)
                if truth[k]+molds[m]==target]
        end = score(truth,pos)
        fresh = (set(end["right"])-set(start["right"])) & set(good)
        check(len(good)==meta["good"] and end["right"]==meta["end"]["right"],"result")
        repair = arm=="D" and not start["usable"] and end["usable"] and bool(fresh)
        outcomes.append(dict(slot=i, seed=seed, stage=g, arm=arm, **effect, start=start, end=end,
                             cuts=q, before_put=before, used_new=sorted(fresh), repair=repair,
                             old_swapped=sum(k in "AB" and v==original[k] for k,v in pairs) if g==4 else None,
                             correct_long=len(good)))
        if arm in "AD":
            source[seed,g] = i,pos
    return dict(groups=grouped(outcomes), rows=outcomes)


if __name__=="__main__":
    v=knives()
    check(v==load(HERE/"support.json"),"10 verification")
    print("OK 10",v["groups"]["*"])
