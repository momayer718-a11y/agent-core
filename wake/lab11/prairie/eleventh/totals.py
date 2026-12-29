"""Summarize counterfactuals by starting board as well as by wiring swap."""
import csv
from collections import Counter
from pathlib import Path
from single import save


def rows(lines):
    for d in csv.DictReader(lines, delimiter="\t"):
        for k, v in list(d.items()):
            if k not in {"g","erase","copy","copy_u","broken","wrong","interrupt"}:
                d[k] = int(v)
        yield d


def key(d):
    return [d[k] for k in ("group","h","w","r","extra","x")]


def tests(d):
    result = {"starts": 1, "ports": 0}
    for item in d["wrong"].split(","):
        result["ports"] += 1
        if item in ("multi", "loop"):
            result[item] = result.get(item,0) + 1
            continue
        delta, outcome = item.split("/")
        fail = outcome != "fast"
        for tag in (["one", "equal"] if int(delta) == 0 else ["one"]):
            for k in [tag, tag+"_"+("lose" if fail else "keep")]:
                result[k] = result.get(k, 0) + 1
                result["has_"+k] = 1
    if d["g"] in ("tie", "slow"):
        result["strict"] = 1
    if d["g"] == "tie":
        result["tie"] = 1
    if d["shared"]:
        result["common"] = 1
    if d["changed"]:
        result["changed"] = 1
    if d["erase"] != "fast":
        result["erase"] = 1
    if d["copy"] == "fast":
        result["copy"] = 1
        if d["erase"] != "fast":
            result["pair"] = 1
            if d["copy_u"] == "fast":
                result["triple"] = 1
    if d["strong"]:
        result["single"] = 1
    if d["pipes"]:
        result["pipe"] = 1
    if d["broken"] != "-":
        result["broken"] = 1
    if d["interrupt"] != "-":
        result["again"] = 1
        if d["interrupt"] != "fast":
            result["need"] = 1
        if d["c_touches"] == 1:
            result["again_one"] = 1
            if d["interrupt"] != "fast":
                result["need_one"] = 1
    return result


def priority(d,t):
    return (int(d["run"] < 0), d["both"], t.get("strict",0),
            t.get("single",0), t.get("has_equal_lose",0),
            t.get("need",0), max(0,d["run"]))


def summarize(lines):
    groups = {}
    for d in rows(lines):
        t = tests(d)
        pool = ["all", str(d["group"])]
        if d["run"] < 0:
            pool += ["permanent"]
            if d["both"]:
                pool += ["clean"]
                if t.get("strict"):
                    pool += ["clean_strict"]
        elif d["run"] == {1:6, 2:3, 3:10}[d["group"]]:
            pool += ["long" + str(d["group"])]
        for group in pool:
            if group not in groups:
                groups[group] = dict(group=group, n=Counter(), first={}, best=[])
            rec = groups[group]
            rec["n"].update(t)
            for name in t:
                rec["first"].setdefault(name,key(d))
            rank = list(priority(d,t))
            if rank > rec["best"]:
                rec["best"] = rank
                rec["pick"] = key(d)
    for name in sorted(groups):
        yield groups[name]


def main():
    with Path(__file__).with_name("controls.tsv").open() as f:
        for obj in summarize(f):
            save(obj)


if __name__ == "__main__":
    main()
