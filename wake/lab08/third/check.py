"""Read-only replay from the seed table and public action rows."""
from hashlib import sha256
import json
from audit import BASE, canonical, read, reject_cases, verify
from calibration import validate
from controls import derive
from design import TABLE, layout
from diagnostic import opportunity
from physics import require, budget
from results import summarize

DIGEST = "5394dc572faf2ff3fb9869140052bf1e0ca67208a602092a1183d27d479118cb"


def independent(rows, links, summary):
    # A route's fee equals the sum of two price sequences, independent of interleaving.
    def charge(initial, visits, rate):
        return sum(max(initial - i * rate, 4) for i in range(visits))

    combined = {}
    for c in links:
        a, b = [rows[c[k]-1] for k in ("source", "successor")]
        seq = a["route"] + b["route"]
        m = layout(a["seed"])
        t, o = m["sides"]
        x, y = m["initial"]
        for n, amount in ((3, c["costs"][0]), (6, c["combined"])):
            expected = charge(x, seq[:n].count(t), 3) + charge(y, seq[:n].count(o), 1)
            require(expected == amount, "cumulative cost")
        quoted = dict(zip(m["sides"], b["start"]))
        lower = quoted[b["route"][0]] == min(quoted.values())
        if len(set(quoted.values())) > 1:
            require(lower == c["chose_low"], "successor first choice")
        combined[a["seed"], a["arm"]] = c["combined"]
    for key, data in summary["contrasts"].items():
        a, b = key.split("-")
        delta = [combined[s,b] - combined[s,a] for s in TABLE]
        require(sum(delta) == 4 * data["means"]["net"], "map mean")
        require(delta == [data["by_map"][str(s)]["net"] for s in TABLE], "map difference")
    # A missing denominator must not be reported as zero percent.
    for test, label in [((12, 7), "surplus"), ((12, 8), "even"),
                        ((12, 9), "short"), ((10, 1), "no_extra")]:
        require(budget(test, (10, 10))["result"] == label, "repayment definition")


def reproduce():
    rows = read("visits.jsonl")
    runs = verify(rows)
    require(sha256((BASE / "visits.jsonl").read_bytes()).hexdigest() == DIGEST, "action digest")
    links = derive(rows, runs)
    for filename, records in [("seats.jsonl", runs), ("chains.jsonl", links)]:
        require(canonical(read(filename)) == canonical(records), "derived mismatch " + filename)
    data = summarize(rows, runs, links)
    independent(rows, links, data)
    program = validate()
    post = opportunity(links)
    for name, expected in [("calibration.json", program), ("diagnostic.json", post)]:
        require(canonical(json.loads((BASE/name).read_text())) == canonical(expected), name)
    comp = data["contrasts"]["F-N"]
    wins = comp["net_sign"]["positive"]
    same = comp["net_sign"]["zero"]
    finding = (f"四图共 {len(rows)} 席，错报相对中性有 {wins}/4 图两代少付、{same}/4 图持平，"
               f"首代多付 {comp['eligible']}/4 图，无可估计的实访回本率。")
    return dict(status="complete", planned=24, returned=len(rows), sealed=len(runs),
                scope="4 张配对底图，12 名首代与 12 名独立继任者组成 12 条实访链。程序校准、冻结与替换分支不计实访。",
                finding=finding,
                question="固定回本门槛并增加同图重复后，首代何时会多付，后续节省能否覆盖这笔实际差额？",
                replay="python3.14 -B wake/lab08/third/check.py",
                visits_sha256=DIGEST, counts=dict(maps=len(TABLE), chains=len(links),
                    commands=sum(x["commands"] for x in rows), openings=len(rows),
                    actions=sum(len(x["route"]) for x in rows),
                    denied=sum(len(x["denied"]) for x in rows), missing=24-len(rows)),
                observations=data,
                calibration={s: {k:v for k,v in x.items() if k != "by_path"} for s,x in program.items()},
                post_hoc={s: {k:v for k,v in x.items() if k != "cases"} for s,x in post.items()},
                rejected=reject_cases(rows))


if __name__ == "__main__":
    out = reproduce()
    require(canonical(out) == canonical(json.loads((BASE/"summary.json").read_text())), "summary mismatch")
    print(out["finding"])
    print(out["counts"])
    for seed, d in out["observations"]["contrasts"]["F-N"]["by_map"].items():
        print(seed, "首代多付、后续节省、两代净节省", d["extra"], d["saving"], d["net"])
    print("通过，拒绝损坏输入", out["rejected"])
