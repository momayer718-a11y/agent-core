"""Post-development analysis of beneficial off-target releases. No policy access."""

from collections import Counter, defaultdict
from reconstruct import packed, reader, require


def radius_case(config, i):
    """An explicit geometric prediction for the two later backed pieces."""
    n, s = int(config["n"]), int(config["slope"])
    j, k = int(config["j"]), int(config["k"])
    if config["height"] != "32" or config["middle"] == "FG":
        return False
    f, g = n//4, 3*n//4

    def dist(a, b):
        return min((a-b) % n, (b-a) % n)

    if i == 7:
        if config["middle"] == "AG":
            return j == f and k == g
        return j == g and dist(k, f) <= 4//s
    if i == 8:
        if config["middle"] == "AG":
            return k == f and dist(j, g) <= 21//s
        return k == g and dist(j, f) <= 22//s
    return False


def secondary(data, tag):
    def scan(suffix):
        return reader(data, tag+"_"+suffix)
    scores = (r for r in scan("scores") if r["d"] == "5")
    by_pair, by_work = defaultdict(Counter), defaultdict(Counter)
    seen, power = {}, {}
    changes = []
    for cfg, path, outcome in zip(scan("settings"), scan("live"), scores, strict=True):
        key = cfg["key"]
        require(path["key"] == outcome["key"] == key, "wrong profile")
        for i, label in enumerate(outcome["if_direct"]):
            u = max(12-int(path["left"][i+1], 36), 0)
            v = max(13-int(path["right"][i+1], 36), 0)
            work = u**2+v**2
            by_pair[u, v][label] += 1
            by_work[work][label] += 1
            point = key+"."+str(i)
            if label == "h":
                seen.setdefault((u, v), point)
                power.setdefault(work, point)
            predicted = radius_case(cfg, i)
            if label == "g" or predicted:
                changes.append(dict(key=key, i=i, u=u, v=v, work=work,
                                    measured=int(label == "g"), expected=int(predicted)))
    for r in changes:
        pair, w = (r["u"], r["v"]), r["work"]
        r.update(same_pins=by_pair[pair]["h"], pins_example=seen.get(pair, ""),
                 same_energy=by_work[w]["h"], energy_example=power.get(w, ""))
    require(bool(changes), "no results or predictions to check")
    return {tag+"_secondary.csv": packed(changes)}
