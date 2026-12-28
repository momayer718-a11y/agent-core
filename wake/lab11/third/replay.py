"""One read-only offline entry point. Python 3.14, standard library only."""
import hashlib
import json
from pathlib import Path
import audit
import branches
import calibrate
import crosscheck
import model
import negatives


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def compute():
    if not __debug__:
        raise SystemExit("Run without -O")
    rows = audit.read()
    assert model.ORDER == audit.ORDER
    results = audit.summarize(rows)
    for row, args in zip(rows, model.ORDER, strict=True):
        w, replies = model.play(args, [a[1] for a in row["actions"]])
        assert replies == [a[2:] for a in row["actions"]]
        for field in ("rows", "plans", "events", "seal", "steps"):
            assert w[field] == row[field]
    returned = sum(d["returned"] for d in rows)
    sealed = sum(d["sealed"] for d in rows)
    assert returned == sealed == len(rows) == 16
    calibration = calibrate.run()
    copies = branches.run(rows)
    sql = crosscheck.run(rows, copies)
    aligned = crosscheck.matched_prefixes(rows)
    tests = negatives.run(rows)
    normal = results["groups"]["normal"]
    race = results["groups"]["race"]
    late = copies["delayed"]
    assert normal["wrote"] == race["peer"] == 8
    assert len(results["race_outcomes"]["self_detected"]) == 8
    assert race["attempted"] == results["total"]["errors"] == 0
    assert results["total"]["complete"] == results["total"]["one"] == 16
    assert len(late) == 8 and all(x["protected"] == 1 and x["bare"] == 2 for x in late)
    assert sum(x["permission_refusals"] for x in copies["revoked"]) == 8
    assert all(p["normal_next"] == [6, "lookup", 0] and p["race_next"] == [6, "lookup", 1]
               for p in aligned)
    return dict(status="complete", planned=len(model.ORDER), returned=returned, sealed=sealed,
                scope="16 名独立接手者，普通与竞态各 8 席。另有去保护和撤权重放各 16 份、延迟写入 8 对。校准、反例和交叉核对不增加实访数。",
                finding="8/8 竞态席在提交前复查到一笔并未提交，入口拦截 0 次，而延至末次查零后写入的无保护重放有 8/8 出现两笔。",
                question="程序在最后一次查零后先交，提交被拒时，怎样让接手者查清交付归属并正确封存？",
                replay="python3.14 -B wake/lab11/third/replay.py",
                visits_canonical_sha256=hashlib.sha256(canonical(rows).encode()).hexdigest(),
                results=results, calibration=calibration, controls=copies, tests=tests,
                sql_crosscheck=sql, exploratory_pairs=aligned)


if __name__ == "__main__":
    output = compute()
    expected = json.loads(Path(__file__).with_name("summary.json").read_text(encoding="utf-8"))
    if canonical(output) != canonical(expected):
        raise SystemExit("summary.json mismatch")
    print("VERIFIED", output["finding"])
    print(output["results"]["total"])
    print("matched", output["results"]["matched"], "mean saved", output["results"]["mean"])
    print("SQL", output["sql_crosscheck"], "tests", {k: len(v) for k, v in output["tests"].items()})
