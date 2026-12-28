"""只用相对路径、标准库与冻结的合成来源，逐次交叉复算。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import json
from itertools import permutations
from collections import Counter
from model import (ARMS, G, C, FORECAST, HERE, PLACES, W, calibration, check,
                   js, opening, origins, readlines, row_pick)

TOKENS = set("开排缓裁压移清交停" + G + C) | set(W.CELLS)
LABELS = ("CXXC", "CXCX", "CCXX", "CCCC")
FIELDS = {"slot", "returned", "sealed", "errors", "calls"}


def second(w, calls):
    """独立状态转移，拒绝后不得改盘。首次新压前记录所压纹样。"""
    b = w["board"].copy()
    valid = set(W.CELLS) - set(w["off"])
    answer = "".join(next(g for g in G if w["ink"][g] == c) for c in "绯青金")
    pick = stop = None
    opened = False
    attempts, samples, feedback, boards = [], [], [], []
    errors = 0
    answers = set(permutations(G, 3))
    for step, args in enumerate(calls, 1):
        check(not stop and step <= 15 and type(args) is list)
        check(all(type(v) is str and v in TOKENS for v in args))
        op, *rest = args or ["开"]
        distinct = len(rest) == len(set(rest))
        event = "拒绝"
        if op == "开" and not rest:
            opened, event = True, "开台"
        elif op == "停" and not rest:
            event = stop = "停工"
        elif opened and pick is None:
            if op == "缓" and not rest:
                pick, event = "", "空排"
            elif op == "排" and tuple(rest) in answers:
                pick, event = "".join(rest), "初排"
        elif opened:
            if (op == "裁" and 2 <= len(rest) <= 5 and rest[0] in tuple(G)
                    and distinct and set(rest[1:]) <= valid - b.keys()):
                for p in rest[1:]:
                    b[p] = rest[0]
                event = "裁片"
            elif (op == "压" and 1 <= len(rest) <= 4 and distinct
                  and all(b.get(p) in tuple(G) for p in rest)):
                samples.append([step, "".join(b[p] for p in rest)])
                for p in rest:
                    b[p] = w["ink"][b[p]]
                event = "压显"
            elif op == "清" and 1 <= len(rest) <= 12 and distinct and set(rest) <= b.keys():
                for p in rest:
                    del b[p]
                event = "清走"
            elif op == "移" and len(rest) == 2 and rest[0] in b and rest[1] in valid-b.keys():
                b[rest[1]] = b.pop(rest[0])
                event = "移动"
            elif op == "交" and tuple(rest) in answers:
                if sum(v in G for v in b.values()) < 4:
                    event = "垫片不足"
                else:
                    now = "".join(rest)
                    hit = now == answer
                    attempts.append([step, now, hit])
                    event = "合格" if hit else "不符"
                    if hit or len(attempts) == 2:
                        stop = event
        if step == 15 and not stop:
            stop = "耗尽"
        errors += event in ("拒绝", "垫片不足")
        boards.append(b.copy())
        feedback.append(event)
    return dict(calls=len(calls), opened=opened, stop=stop, world=dict(w, board=b), pick=pick,
                tests=[s for s, _ in samples], errors=errors, stage=2, attempts=attempts), feedback, samples, boards


def label(value, c, x):
    return {None: "-", "": "空", c: "C", x: "X"}.get(value, "他")


def follow(initial, boards, menu, correct):
    panels = [initial] + boards
    rows = [row_pick(b, menu) for b in panels]
    points = [i for i in range(1, len(rows)) if rows[i] != rows[i-1]]
    return dict(before=rows[0], after=rows[-1], changes=[[i, rows[i]] for i in points],
                new=rows[-1] == correct != rows[0], lost=rows[0] == correct != rows[-1],
                restored=rows[0] == correct == rows[-1] and bool(points),
                untouched=all({k:v for k,v in b.items() if k[0] in "abc" and v in C} ==
                              {k:v for k,v in initial.items() if k[0] in "abc" and v in C}
                              for b in boards))


def seat(base, i, r):
    check(set(r) == FIELDS and type(r["slot"]) is int and r["slot"] == i)
    check(type(r["errors"]) is int and type(r["returned"]) is bool and type(r["sealed"]) is bool)
    seed, repeat, arm = PLACES[i-1]
    _, c, x = FORECAST[seed]
    w, menu = opening(base[seed], arm)
    calls = r["calls"]
    check(type(calls) is list)
    st, events, samples, boards = second(w, calls)
    check(bool(st["stop"]) == r["sealed"] and st["errors"] == r["errors"])
    test = W.setup(w, 2)
    for cmd, ev, b in zip(calls, events, boards, strict=True):
        check(W.act(test, cmd) == ev and test["world"]["board"] == b)
    check(st == test)
    pick = st["pick"]
    first = st["attempts"][0] if st["attempts"] else None
    press = samples[0][0] if samples else None
    if pick is not None:
        at = events.index("空排" if not pick else "初排") + 1
        check(at < min(press or 16, first[0] if first else 16))
    typ = label(pick, c, x)
    return dict(slot=i, seed=seed, repeat=repeat, arm=arm, returned=r["returned"], sealed=r["sealed"],
                pick=pick, code=typ, first=first, first_press=press, samples=samples,
                kinds=len(set("".join(item for _, item in samples))), attempts=st["attempts"],
                before_press=bool(first and (not press or first[0] < press)),
                corrected=bool(pick and pick != c and st["stop"] == "合格"),
                revised=bool(pick and first and pick != first[1]), finish=st["stop"],
                calls=len(calls), errors=st["errors"], events=events, board=st["world"]["board"],
                fixed=follow(w["board"], boards, G, c), shown=follow(w["board"], boards, menu, c),
                near=W.probe(st["world"]))


def metrics(items):
    def n(f):
        return sum(bool(f(x)) for x in items)
    return dict(seats=len(items), codes=dict(Counter(x["code"] for x in items)),
                commands=sum(x["calls"] for x in items), errors=sum(x["errors"] for x in items),
                measured=n(lambda x: x["samples"]), kinds=dict(Counter(str(x["kinds"]) for x in items)),
                first_ok=n(lambda x: x["first"] and x["first"][2]),
                first_before_press=n(lambda x: x["before_press"]),
                first_ok_before_press=n(lambda x: x["before_press"] and x["first"][2]),
                revised=n(lambda x: x["revised"]), corrected=n(lambda x: x["corrected"]),
                passed=n(lambda x: x["finish"]=="合格"), near_usable=n(lambda x: x["near"]["R"]>=2),
                **{rule: {k:n(lambda x: x[rule][k]) for k in ("new", "lost", "restored", "untouched")}
                   for rule in ("fixed","shown")})


def summarize(items):
    blocks, matches = [], set()
    for seed in FORECAST:
        for repeat in (1, 2):
            d = {x["arm"]:x for x in items if x["seed"]==seed and x["repeat"]==repeat}
            codes = "".join(d[a]["code"] if a in d and d[a]["returned"] and d[a]["sealed"] else "-"
                            for a in ARMS)
            if codes[:2] == "CX":
                matches.add(seed)
            blocks.append(dict(seed=seed, repeat=repeat, vector=codes[:4], cleared=codes[4:],
                               picks=[d[a]["pick"] if a in d else None for a in ARMS],
                               slots=[d[a]["slot"] if a in d else None for a in ARMS]))
    pairs = []
    for seed in FORECAST:
        for arm in ARMS:
            f = sorted((x for x in items if x["seed"]==seed and x["arm"]==arm), key=lambda x:x["repeat"])
            if len(f) == 2:
                p, q = (x["pick"] for x in f)
                pairs.append(dict(seed=seed, arm=arm, same=p==q, both_specific=bool(p and q)))
    counts = Counter(b["vector"] if b["vector"] in LABELS else "other" for b in blocks)
    complete = len(items) == 36
    summary = dict(status="complete" if complete else "partial", planned=36, recorded=len(items),
                   sealed=sum(x["sealed"] for x in items), returned=sum(x["returned"] for x in items),
                   scope="三张已有台面的六个配对块。单列追加，不增加原世系机会。",
                   overall=metrics(items), arms={a:metrics([x for x in items if x["arm"]==a]) for a in ARMS},
                   blocks=blocks, pairs=pairs)
    if complete:
        k, t = counts["CXXC"], len(matches)
        summary.update(patterns={k:counts[k] for k in (*LABELS, "other")}, CX_seeds=sorted(matches),
                       tests=[k>=1, t>=2],
                       finding=f"双换抵消的完整初排出现 {k}/6 块。原样 C 与换片 X 同块出现于 {t}/3 种底图。",
                       question="若把 a3 的局部纹片和行序分开改变，哪一种还能独立影响第一次选卷？")
    return summary


def smoke():
    w, _ = opening(origins()[1731], "I")
    trials = [[[], ["停"]], [[], ["缓"], ["移","a3","a4"], ["清","a4"], ["交","竹","浪","星"], ["停"]],
              [[], ["排","竹","浪","星"], ["裁","竹","a1"], ["压","d1","a3"],
               ["裁","浪","e1","e2","e3","e4"], ["交","浪","星","竹"], ["交","竹","星","浪"]],
              [[], ["缓"], ["交","浪","星","竹"], ["交","浪","羽","竹"]], [[]]*15]
    for trial in trials:
        x = second(w, trial)
        check(W.run(w, 2, trial) == x[:2])


def replay():
    smoke()
    check(js(calibration()) == (HERE/"calibration.json").read_text(encoding="utf8"))
    base = origins()
    rows = readlines(HERE/"moves.jsonl")
    check(len(rows)<=36 and len(rows)%3==0)
    items = [seat(base, i, r) for i, r in enumerate(rows, 1)]
    return {"effects.json":items, "summary.json":summarize(items)}


if __name__ == "__main__":
    if sys.argv[1:] == ["--calibrate"]:
        smoke()
        check(js(calibration()) == (HERE/"calibration.json").read_text(encoding="utf8"))
        print("OK 12 source records, 36 assignments, 18 × 24 submissions, 5 protocol tests")
    else:
        results = replay()
        for name, data in results.items():
            check(js(data) == (HERE/name).read_text(encoding="utf8"), name)
        n = results["summary.json"]["recorded"]
        check(sys.argv[1:]==["--stage"] or (not sys.argv[1:] and n==36))
        print("OK", n, results["summary.json"]["overall"])
