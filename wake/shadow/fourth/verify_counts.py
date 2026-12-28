"""Independent checks against declarations, represented masks and raw response values."""
from collections import Counter
from itertools import combinations, product
import json

from reference import check, table


def same(a, b, where):
    if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
        raise ValueError("mismatch: " + where)


def validate_rows(rows, codes):
    keys = [(r["mechanism"], *r["params"]) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate record")
    expected = list(product(codes, range(4), range(4), range(4), range(4)))
    same(keys, expected, "incomplete or reordered domain")
    for row in rows:
        same(sorted(row), ["answers", "host", "mechanism", "observer", "params"], "fields")
        check(row)
        assert all(type(p) is int for p in row["params"])
        assert all(type(y) is int and 0 <= y < 4 for v in row["answers"].values() for y in v)
        assert all(type(v) is bool for v in row["observer"].values())


def audit_group(code, rows, stats):
    # For a given view, count mistakes of all four constant guesses inside each class.
    views = {}
    for row in rows:
        r = row["params"][0]
        h = row["host"]
        removed = [a["removed"] for a in h["actions"]]
        keys = {}
        for size in (1, 2, 3):
            for selected in combinations((1, 2, 3), size):
                keys["".join(map(str, selected))] = [removed[i-1] for i in selected]
        keys.update(hidden=None, remaining=[4-len(z) for z in removed], sham=h["sham"], shuffled=h["shuffled"])
        for name, value in keys.items():
            errors = views.setdefault(name, {}).setdefault(str(value), [0]*4)
            for guess in range(4):
                if guess != r:
                    errors[guess] += 1
    for name, hist in views.items():
        best = len(rows) - sum(min(loss) for loss in hist.values())
        unique = sum(sum(loss)//3 for loss in hist.values() if min(loss) == 0)
        same(dict(best=best, unique=unique, patterns=len(hist)), stats["capacity"][name], code+" "+name)
        leaks = ((code in "UDX" and name.isdigit()) or (code == "J" and name == "123")
                 or (code == "C" and name not in ("hidden", "sham")))
        assert best == (256 if leaks else 64)
    for panel, scores in stats["panels"].items():
        errors = [[(x-i-r["params"][0]) % 4 for i, x in enumerate(r["answers"][panel], 1)] for r in rows]
        same(dict(hits=[col.count(0) for col in zip(*errors, strict=True)],
                  all_three=errors.count([0]*3), donor_three=errors.count([1]*3)), scores, code+" "+panel)
    same(stats["budget"], dict(initial=1024 if code in "SG" else 256 if code in "RPUDF" else 0,
                              writes=768 if code in "RPUDF" else 0, toggles=768 if code == "G" else 0,
                              used=1920 if code == "C" else 768, probes=1536 if code == "L" else 0), "budget")


def verify_counts(rows, recorded):
    same(table(rows), recorded["relay_tests"], "relay metrics")
    ids = set(range(len(rows)))
    def matrix(positive, marked):
        return dict(tp=len(positive & marked), fp=len(marked-positive), fn=len(positive-marked),
                    tn=len(ids-(positive | marked)))
    def members(names):
        return {i for i, row in enumerate(rows) if row["mechanism"] in names}
    perfect = {i for i, row in enumerate(rows)
               if all((y-t) % 4 == row["params"][0] for t,y in enumerate(row["answers"]["base"], 1))}
    sensitive = {i for i, r in enumerate(rows) if r["answers"]["blank"] != r["answers"]["foreign"]}
    same(recorded["score_only"], matrix(members("RPUD"), perfect), "score only")
    same(recorded["mask_capability"], matrix(members("UDXCJ"), sensitive), "capacity")
    same(recorded["mask_behavior"], matrix(members("DXCJ"), sensitive), "behavior")
    for code, stats in recorded["mechanisms"].items():
        group = [r for r in rows if r["mechanism"] == code]
        assert len(group) == stats["n"] == 256
        audit_group(code, group, stats)


def verify_partitions(rows, levels, fields):
    for n, tests in levels.items():
        for key, positive in (("relay", "RPUD"), ("capacity", "UDXCJ"), ("probe", "L")):
            pos, neg = Counter(), Counter()
            for row in rows:
                vector = tuple(y for k in fields[:int(n)] for y in row["answers"][k])
                (pos if row["mechanism"] in positive else neg)[vector] += 1
            mixed = pos.keys() & neg.keys()
            all_keys = pos.keys() | neg.keys()
            diff = sum(abs(pos[v]-neg[v]) for v in all_keys)
            same(tests[key], dict(signatures=len(all_keys), mixed_groups=len(mixed),
                                 ambiguous_rows=sum(pos[v]+neg[v] for v in mixed),
                                 min_errors=(len(rows)-diff)//2), key+" "+n)
