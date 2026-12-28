"""事后反事实。固定四次历史交付与末岗行为，检查能否由两种来历合流。
独立逐个输入求值，不导入 09 的程序或观察者的第一份复算。
"""
from pathlib import Path
from itertools import product, combinations
from functools import lru_cache
from collections import Counter
import json
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent / "lab09" / "fourth"
PARTS, INPUTS = "AEGHNORTX", "abcdef"
PORTS = {p: "".join(f"{n:06b}"[i] for n in range(64)) for i, p in enumerate(INPUTS)}
PORTS.update({p: p*64 for p in "01"})


def require(ok, fact):
    if not ok:
        raise ValueError(fact)


def tables(board):
    return _tables(tuple(sorted(board["wires"].items())), board["missing"], tuple(board["fault"] or ()))


@lru_cache(None)
def _tables(wires, missing, fault):
    plugs = dict(wires)
    vs = dict(PORTS)
    for p in PARTS:
        if p not in plugs and p not in missing:
            vs[p] = "0"*64
    while plugs:
        avail = [k for k, v in plugs.items() if all(pin in vs for pin in v)]
        require(avail, "cycle or missing input")
        for k in avail:
            ins = plugs.pop(k)
            require(k in PARTS and k not in missing and len(ins) == (1 if k == "T" else 2), "wire")
            word = []
            for i in range(64):
                a, b = ([bool(int(vs[p][i])) != (fault == (k, j)) for j, p in enumerate(ins)]
                        + [False])[:2]
                flag = {"A": a and b, "E": a == b, "G": a and not b, "H": not a or b,
                        "N": not (a and b), "O": a or b, "R": not (a or b),
                        "T": not a, "X": a != b}[k]
                word.append("1" if flag else "0")
            vs[k] = "".join(word)
    return vs


def mask(board, part):
    return dict(missing="".join(sorted(board["missing"]+part)), fault=None,
                wires={k:v.replace(part, "0") for k,v in board["wires"].items() if k != part})


def inv(f):
    return "".join("0" if x == "1" else "1" for x in f)


def word(f):
    return format(int(f[::-1], 2), "016x")


def project(f, task):
    return "".join(f[i] for i in task["rows"])


def hits(f, task):
    return sum(i == j for i, j in zip(project(f, task), task["goal"]))


def mismatches(a, b, idx=range(64)):
    return sum(a[i] != b[i] for i in idx)


def stage(before, actions, task):
    b = before
    require(len(actions) == 3 and actions[0] == ["open"], "three calls")
    spent, charge, replies, ports, results = 0, [], [], [], []
    for op, action in zip(("run", "end"), actions[1:]):
        kind, tap, *edits = action
        require(kind == op and len({e[0] for e in edits}) == len(edits), "calls")
        spent += len(edits)
        require(spent <= 5, "budget")
        b = dict(b, wires={**b["wires"], **{e[0]:e[1:] for e in edits}})
        vs = tables(b)
        f = vs[tap]
        replies.append(project(f, task))
        charge.append(spent)
        ports.append({k:word(vs[k]) for k in b["wires"]})
        results.append(f)
    score = sum(10*hits(f, task) for f in results)-spent
    return b, tap, results[-1], dict(
        levels=replies, cost=charge, score=score, taps=[row[1] for row in actions[1:]],
        output=[word(f) for f in results], active=ports)


def choose(before, b, tap, free):
    f = tables(b)[tap]
    counts = [sum(i < (i ^ bit) and i ^ bit in free and f[i] != f[i ^ bit]
                  for i in free) for bit in (1, 2, 4, 8, 16, 32)]
    require(sum(n >= 3 for n in counts) >= 2, "weak dependency")
    order = []
    for g in PARTS:
        if g in b["missing"]:
            continue
        vs = tables(mask(b, g))
        lost = vs.get(tap, "0"*64)
        n = mismatches(f, lost, free)
        if n:
            order.append((f in vs.values(), before["wires"].get(g) == b["wires"].get(g),
                          -n, -mismatches(f, lost), g))
    return min(order)[-1] if order else None


def reverse_pin(board, socket, free, task):
    f = tables(board)[socket]
    candidates = []
    for g, pins in board["wires"].items():
        for j in range(len(pins)):
            changed = tables(dict(board, fault=[g, j]))[socket]
            loss = mismatches(f, changed, free)
            if loss:
                wrong = sum(f[i] == expected and changed[i] != expected
                            for i, expected in zip(task["rows"], task["goal"]))
                candidates.append((-wrong, -loss, -mismatches(f, changed), g, j))
    return list(min(candidates)[-2:])


def compare(a, b):
    return all(a[k] == b[k] for k in ("levels", "cost", "score", "taps"))


def count_signals(b, expected):
    """观察者仅见板上有输入的器件输出，不给原始触点或未接插座。"""
    gs = sorted(b["wires"])
    vs = tables(b)
    counts = Counter()
    for i, target in enumerate(expected):
        tag = "".join(vs[g][i] for g in gs)
        counts[tag, target] += 1
    decodable = sum(max(counts[k, "1"], counts[k, "0"]) for k in {t for t, _ in counts})
    return dict(exact=[g for g in gs if vs[g] == expected],
                reverse=[g for g in gs if vs[g] == inv(expected)],
                best=decodable, ports=gs)


def run():
    cal = json.loads((LAB / "calibration.json").read_text())["seeds"]
    def indexed(name):
        lines = [json.loads(x) for x in (LAB / name).read_text().splitlines()]
        require(len(lines) == 39 and all(type(x["slot"]) is int for x in lines), "record count")
        items = {x["slot"]:x for x in lines}
        require(len(items) == len(lines), "duplicate slot")
        return items

    seats = indexed("seats.jsonl")
    records = indexed("moves.jsonl")
    for r in records.values():
        require(set(r) == {"slot","returned","sealed","errors","calls"}, "receipt schema")
        require(r["returned"] is True and r["sealed"] is True, "not finished")
        require(type(r["errors"]) is int and r["errors"] == 0, "unexpected rejection")
    require(set(seats) == set(records) == set(range(1,40)), "roster")
    actions = {i: r["calls"] for i, r in records.items()}
    reduced = {}
    for i in sorted(seats):
        s = seats[i]
        b, tap, f, desc = stage(s["start"], actions[i], cal[str(s["seed"])]["batches"][s["stage"]])
        require(b == s["seal"] and desc["score"] == s["net"], "seal")
        require(desc["output"] == [a["word"] for a in s["trials"]], "64-row outputs")
        require(desc["levels"] == [a["levels"] for a in s["trials"]], "delivery outputs")
        reduced[i] = b, tap, f, desc
    orders = cal["359"]["batches"]
    free = set(range(64)).difference(*(s["rows"] for s in orders))
    require(len(free) == 43, "holdout")
    key = [3,11,19,28,37]

    def replay(cmds):
        b = dict(wires={}, missing="", fault=None)
        story = []
        for j, number in enumerate(key):
            current = cmds.get(number, actions[number])
            out, tap, f, desc = stage(b, current, orders[j])
            require(compare(desc, reduced[number][3]), "feedback or cost changed")
            item = dict(slot=number, before=b, actions=current[1:], **desc)
            if j < 3:
                target = choose(b, out, tap, free)
                require(target == "OHX"[j], "different intervention")
                b = mask(out, target)
                item["cut"] = target
            elif j == 3:
                fault = reverse_pin(out, tap, free, orders[4])
                b = dict(out, fault=fault)
                require(b == seats[37]["start"] and fault == ["T",0], "different final opening")
                item["fault"] = fault
            else:
                require(out == seats[37]["seal"], "different final board")
            story.append(item)
        return story

    observed = replay({})
    require(all(step["before"] == seats[step["slot"]]["start"] for step in observed), "chain")

    def substitute(p, q, x, y):
        return {11:[["open"],["run","H","T"+p,"HT"+q],["end","H"]],
                19:[["open"],["run","X","X"+x+y],["end","X"]]}

    other = replay(substitute("f","a","T","d"))
    expect = reduced[37][2]
    actual19, alternative19 = reduced[19][2], "".join(
        "1" if x == y else "0" for x, y in zip(PORTS["d"], PORTS["f"]))
    require(actual19 == expect and other[2]["output"][-1] == word(alternative19), "identity")
    require(observed[-1] == other[-1], "last transition")
    require(observed[3]["before"] != other[3]["before"], "the intervening view should differ")
    def already_produced(path):
        return sorted({s["slot"] for s in path[:-1] for t in s["active"]
                       if word(expect) in t.values()})
    require(already_produced(observed) == [19] and not already_produced(other), "earlier presence")

    # 看过结果后划定的有限替换类。只数能通过全部约束的合法路径，不给历史分配概率。
    matches = []
    for p, q in product(INPUTS, repeat=2):
        for x, y in combinations(INPUTS+"T", 2):
            try:
                v = replay(substitute(p, q, x, y))
            except ValueError:
                continue
            matches.append(dict(commands=["T"+p, "HT"+q, "X"+x+y],
                                earlier=already_produced(v), at_19=v[2]["output"][-1]))
    require(any(a["earlier"] for a in matches) and any(not a["earlier"] for a in matches), "family")

    # 两个同为假设的过去还能更早合流。固定 11，只改在 19 被拆的那枚 X。
    paired = replay(substitute("f","a","e","c"))
    require([step["before"] for step in paired] == [step["before"] for step in other],
            "unequal openings in paired histories")
    require(already_produced(paired) == [19] and paired[3:] == other[3:], "paired merge")
    # 另查已接线器件输出能否保住上代信号。不给原始触点，避免把重新解题混进来。
    signal = []
    for seed in (113, 227, 359):
        lineage = {(v["stage"],v["arm"]):i for i,v in seats.items() if v["seed"] == seed}
        old = lineage[0,"A"]
        for j, arm in ((1,"D"),(2,"D"),(3,"D"),(4,"W")):
            now = lineage[j,arm]
            b = seats[now]["start"]
            prior = reduced[old][2]
            obs = count_signals(b, prior)
            require(not obs["exact"], "unexpected exact")
            signal.append(dict(seed=seed, arm=arm, old=old, now=now, **obs))
            old = now
    # 去掉旧接线但保持反接故障，单独复演实际 W 第一笔与第二笔。
    empty = {}
    for i in (33,35,37):
        metadata = seats[i]
        erased = dict(metadata["start"], wires={})
        q = cal[str(metadata["seed"])]["batches"][-1]
        _, _, _, desc = stage(erased, actions[i], q)
        empty[str(i)] = dict(actual=reduced[i][3]["output"], cleared=desc["output"],
                             levels=desc["levels"])
    require(empty["33"]["cleared"][-1] == empty["33"]["actual"][-1], "33")
    require(empty["37"]["cleared"][-1] == empty["37"]["actual"][-1], "37")
    return dict(real=observed, alternative=other, paired=paired, same_last=observed[-1] == other[-1],
                differences_19=[mismatches(actual19,alternative19),mismatches(actual19,alternative19,free)],
                tried=6*6*21, valid_paths=matches, signals=signal, no_wire=empty)


if __name__ == "__main__":
    out = run()
    if sys.argv[1:] == ["--emit"]:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        require(len(sys.argv) == 1, "usage: return_paths.py [--emit]")
        ref = json.loads((HERE / "return_paths.json").read_text())
        require(json.dumps(ref,sort_keys=True) == json.dumps(out,sort_keys=True), "different witness")
        print("Verified", len(out["valid_paths"]), "legal paths and", len(out["signals"]), "signal tests")
