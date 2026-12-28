"""沿首代真实调用复原，不为后人增补任何色片。"""
from copy import deepcopy
from hashlib import sha256
from itertools import product, permutations
from collections import Counter
from pathlib import Path
from random import Random
import json
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE / "source"
VERSION = "704b6c7a7394efaa2d3943d5366b0ec9cc1ac946"
PINS = {
    "lock1.json": "2ee9e36be9d72651d491867aee5bd06dddc344dbb3ce9ff80bbae32417b7d4b9",
    "moves.jsonl": "a9096356181b6ec1d88dcb551dbe654f35085bf9b033a1c93f072bb34297bb2f",
    "rowcheck.py": "583987badcc4b04db66599a0cc0f594c6c0c9a88c9a216cd987e5d4b33d192fd",
    "world.py": "70de98f2fd9c926e9c16c73048713a365ee16ad83c65d12742723be18858e8de",
}
for filename, digest in PINS.items():
    if sha256((SRC/filename).read_bytes()).hexdigest() != digest:
        raise ValueError(filename)
sys.path.insert(0, str(SRC))
import world as W
import rowcheck

check = W.check
ARMS = "IPMBZU"
FORECAST = {1731: (7, "竹星浪", "浪星竹"), 4207: (6, "浪星羽", "竹星羽"),
            8059: (10, "竹羽浪", "浪羽竹")}
PLACES = list(product(FORECAST, (1, 2), ARMS))
Random(461703).shuffle(PLACES)
G, C = "竹浪星羽", "青金绯紫"


def js(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def readlines(p):
    return list(map(json.loads, p.read_text(encoding="utf8").splitlines()))


def origins():
    rows = readlines(SRC/"moves.jsonl")
    locks = json.loads((SRC/"lock1.json").read_text(encoding="utf8"))
    check(len(rows) == 12)
    reference = rowcheck.replay_first(rows, locks)
    first, out = {}, {}
    for slot, (r, (g, seed, arm)) in enumerate(zip(rows, W.schedule()), 1):
        check(r["slot"] == slot and r["returned"] is True and r["sealed"] is True)
        if g == 0:
            start = W.start(seed)
        else:
            start = W.branch(first[seed], arm, locks[str(seed)])
        st, _ = W.run(start, g, r["calls"])
        end = st["world"]
        check(r["errors"] == st["errors"])
        if g == 0:
            check(locks[str(seed)] == W.lock(start, end, seed, 1))
            first[seed] = end
        elif arm == "D":
            ref = reference[str(seed)]
            check((slot, ref["selected"], ref["switched"]) == FORECAST[seed])
            check(ref["key"] == ref["selected"] != ref["switched"])
            out[seed] = end
    check(set(out) == set(FORECAST))
    return out


def opening(base, arm):
    check(arm in tuple(ARMS))
    w = deepcopy(base)
    b = w["board"]
    if arm in "PB":
        b["a2"], b["b2"] = b["b2"], b["a2"]
    if arm in "ZU":
        b.clear()
    return w, ("浪竹星羽" if arm in "MBU" else G)


def row_pick(board, menu):
    # 三行各只有一种色，且互异，才允许补出第四项。
    rows = [{v for p, v in board.items() if p[0] == r and v in C} for r in "abc"]
    if any(len(group) != 1 for group in rows) or len(set.union(*rows)) != 3:
        return None
    rows.append(set(C)-set.union(*rows))
    key = {next(iter(group)): g for group, g in zip(rows, menu)}
    return "".join(key[c] for c in "绯青金")


def support(w):
    # 与接触读法相容的全部答案。读法本身可错。
    b = w["board"]
    near = W.read(b)
    direct = [(p, q, g, c) for p, g in sorted(b.items()) if g in G
              for q, c in sorted(b.items()) if c in C
              and sum(abs(ord(a)-ord(z)) for a, z in zip(p, q)) == 1]
    check(sorted(direct) == sorted(W.contacts(b)))
    possible = []
    for colors in permutations(C):
        d = dict(zip(G, colors))
        if all(d[g] == c for g, c in near.items()):
            possible.append(W.order(2, d))
    return dict(contacts=[list(x) for x in direct], probe=W.probe(w),
                possible=sorted(possible), a3=b.get("a3"))


def calibration():
    bases = origins()
    out = {}
    for seed, base in bases.items():
        slot, right, swapped = FORECAST[seed]
        arms = {}
        for a, expected in zip(ARMS, (right, swapped, swapped, right, None, None)):
            w, menu = opening(base, a)
            b = w["board"]
            diff = sorted(p for p in base["board"] if b.get(p) != base["board"][p])
            check(diff == (sorted(base["board"]) if a in "ZU" else ["a2", "b2"] if a in "PB" else []))
            check(w["ink"] == base["ink"] and w["off"] == base["off"])
            check((not b) if a in "ZU" else Counter(b.values()) == Counter(base["board"].values()))
            check(row_pick(b, menu) == expected)
            check(row_pick(b, G) == (None if a in "ZU" else swapped if a in "PB" else right))
            # 从空排起，四张新垫片足以交件，试遍所有合法三卷。
            free = [p for p in W.CELLS if p not in b and p not in w["off"]]
            hits = []
            for choice in W.choices(2):
                item = W.setup(w, 2)
                steps = [[], ["缓"], ["裁", "羽", *free[:4]], ["交", *choice]]
                v = [W.act(item, cmd) for cmd in steps]
                check(v[:3] == ["开台", "空排", "裁片"] and v[3] in ("合格", "不符"))
                if v[3] == "合格":
                    hits.append(choice)
                else:
                    check(W.act(item, ["交", *right]) == "合格")
            check(hits == [right])
            arms[a] = dict(board=b, menu=menu, predicted=expected, **support(w))
        out[str(seed)] = dict(source=slot, C=right, X=swapped, off=base["off"],
                              ink=base["ink"], arms=arms)
    for a in "ZU":
        check(len({js(x["arms"][a]) + js(x["off"]) for x in out.values()}) == 1)
    return dict(version=VERSION, sha256=PINS, origins=out,
                order=[dict(slot=i, seed=s, repeat=r, arm=a) for i, (s, r, a) in enumerate(PLACES, 1)])


if __name__ == "__main__":
    print(js(calibration()), end="")
