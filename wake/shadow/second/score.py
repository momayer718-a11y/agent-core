"""Post-hoc scorer. Never imported by audit.py."""
from dataclasses import asdict
from scenes import METHODS, commits


def label(seed, action):
    query, original = commits(seed, action)
    values = [value for _, key, value in original if key == query[1]]
    if values == [query[2]]:
        return "once"
    if not values:
        return "zero"
    return "repeat" if len(values) > 1 else "mismatch"


def annotate(cases, outputs):
    rows = []
    for (name, seed, scene), (initial, path) in zip(cases, outputs, strict=True):
        assert path[0] == initial["bound"] and 1 <= len(path) <= 5
        rows.append(dict(id=name, seed=seed, scene=asdict(scene), actual=label(seed, scene.action),
                         initial=initial, path=path))
    return rows


def count(rows, method, budget=0):
    c = dict(n=0, valid=0, invalid=0, use_good=0, use_bad=0, stop_good=0, stop_bad=0,
             deny_good=0, deny_bad=0, unknown_good=0, unknown_bad=0, decided=0,
             supported=0, wrong_basis=0, wait=0, rounds=0, reads=0)
    for row in rows:
        steps = row["path"][:budget+1] if method == "bound" else [row["initial"][method]]
        verdict, reason = steps[-1].split(":")
        assert verdict in ("use", "deny", "unknown")
        good = row["actual"] == "once"
        suffix = "_good" if good else "_bad"
        c["n"] += 1
        c["valid" if good else "invalid"] += 1
        c[verdict + suffix] += 1
        c["wait"] += len(steps)-1
        c["rounds"] += len(steps)
        c["reads"] += sum(s != "unknown:permission" for s in steps)
        if verdict != "use":
            c["stop" + suffix] += 1
        if verdict != "unknown":
            c["decided"] += 1
            if method in ("bound", "a_bound", "removed"):
                c["supported"] += int(not row["scene"]["upstream"])
                c["wrong_basis"] += int(reason != row["actual"])
    assert c["stop_good"] == c["unknown_good"] + c["deny_good"]
    assert c["stop_bad"] == c["unknown_bad"] + c["deny_bad"]
    assert c["valid"] == c["use_good"] + c["stop_good"]
    assert c["invalid"] == c["use_bad"] + c["stop_bad"]
    return c


def table(rows):
    return {m: count(rows, m) for m in METHODS} | {
        f"bound+{t}": count(rows, "bound", t) for t in (2, 4)}


def summarize(rows):
    return {"all": table(rows),
            "intact": table([r for r in rows if not r["scene"]["upstream"]]),
            "upstream_loss": table([r for r in rows if r["scene"]["upstream"]]),
            "by_seed": {str(s): table([r for r in rows if r["seed"] == s])
                        for s in sorted({r["seed"] for r in rows})}}
