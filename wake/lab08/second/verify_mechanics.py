"""Independent dynamic check, using the physical east/west labels."""
from itertools import product
from statistics import mean
from mechanics import require


def motion(start, moves=None, frozen=False):
    now = start.copy()
    steps = [list(now.values())]
    route, costs = "", []
    for i in range(3):
        a = moves[i] if moves else min("东西", key=now.get)
        costs.append(now[a])
        route += a
        if not frozen and now[a] > 4:
            now[a] -= min(now[a] - 4, 2)
        steps.append(list(now.values()))
    path = "".join("TO"[list(start).index(a)] for a in route)
    return dict(path=path, states=steps, costs=costs, total=sum(costs))


def optimum(start):
    return min(motion(start, p)["total"] for p in product("东西", repeat=3))


def crosscheck(rows, runs, pairs, stats):
    require(len(runs) == 16 and len(pairs) == 24, "denominator")
    for r, x in zip(rows, runs, strict=True):
        origin = {"西": 10, "东": 8} if r["seed"] == 208 else {"东": 11, "西": 8}
        active = motion(origin, r["route"])
        require(active["states"][1:] == r["both"] and active["costs"] == r["cost"], "dynamic")
        require(active["total"] - optimum(origin) == x["loss"], "first loss")
        require(motion(origin, r["route"], True) == x["blocked"], "frozen")
        after = dict(zip(origin, active["states"][-1]))
        direct = dict(zip(origin, r["both"][-1]))
        reset = after.copy()
        for a in origin:
            reset[a] += origin[a] - after[a]
        for k, begin in dict(W=after, B=origin, R=reset, D=direct).items():
            check = motion(begin)
            check["loss"] = check["total"] - optimum(begin)
            require(check == x["follow"][k], "mechanical continuation " + k)
    for k, plus in [("arm", "F"), ("cheap", 1), ("top", 1)]:
        subset = [p for p in pairs if p["factor"] == k]
        require(sorted(n for p in subset for n in (p["plus"], p["minus"])) == list(range(1,17)), "pair coverage")
        for p in subset:
            a, b = [rows[p[key]-1] for key in ("plus", "minus")]
            require(a[k] == plus and a[k] != b[k], "polarity")
            require(all(a[j] == b[j] for j in ["seed", "arm", "cheap", "top"] if j != k), "matching")
        for seed in (208, 213, None):
            group = [r for r in rows if seed is None or r["seed"] == seed]
            def rate(flag):
                return mean(r["path"][0] == "T" for r in group if (r[k] == plus) == flag)
            data = stats["pooled"] if seed is None else stats["by_map"][str(seed)]
            require(rate(True)-rate(False) == data[k]["mean"]["first"], "marginal")
