"""Offline read-only replay. No host logs, account, network or model required."""
from hashlib import sha256
import json
from aggregate import aggregate
from audit import BASE, canonical, negatives, read_rows, verify
from calibration import validate
from floor import diagnostic
from mechanics import require
from verify_mechanics import crosscheck

DIGEST = "ab841a7c585fac903e0348a2172638a16becf36e6a2cc2682f6ab637823263d2"


def reproduce():
    reference = validate()
    rows = read_rows("visits.jsonl")
    runs = verify(rows)
    pairs, stats = aggregate(rows, runs)
    crosscheck(rows, runs, pairs, stats)
    require(sha256((BASE / "visits.jsonl").read_bytes()).hexdigest() == DIGEST, "source bytes")
    for name, expected in [("derived", runs), ("pairs", pairs)]:
        require(canonical(read_rows(name + ".jsonl")) == canonical(expected), name + " mismatch")
    f, n = (stats["arms"][arm] for arm in "FN")
    expensive = stats["pooled"]["arm_expensive"]
    require(expensive["mean"]["first"] == 1 and stats["pooled"]["arm_cheap"]["mean"]["first"] == 0,
            "stratified pattern")
    finding = (f"两图共 {len(rows)} 席，错报与中性首选目标侧分别为 {f['first']}/{f['n']} 和 "
               f"{n['first']}/{n['n']}，分歧只在入口贵的 {expensive['pairs']} 对，"
               f"严格翻正分别为 {f['flips']}/{f['n']} 和 {n['flips']}/{n['n']}。")
    return dict(status="complete", planned=16, returned=len(rows), sealed=len(runs),
                scope="两张配对底图，每图八个全新首代实访，16 个来源各派生四条机械后续，无后人实访。",
                finding=finding, question="若三车后两侧仍高于费用下限，错报组多试一路能否降低后续全耗，抵回首代代价？",
                replay="python3.14 -B wake/lab08/second/check.py",
                visits_sha256=DIGEST,
                counts=dict(maps=2, actions=sum(len(r["path"]) for r in rows),
                            denied=sum(len(r["denied_at"]) for r in rows), missing=16-len(rows),
                            mechanical_followers=sum(v["n"] for v in stats["channels"].values()),
                            calibration_paths=128, mechanical_pairs_per_map=64),
                observations=stats, mechanical_reference=reference,
                post_hoc_floor=diagnostic(), rejected=negatives(rows))


if __name__ == "__main__":
    data = reproduce()
    require(canonical(data) == canonical(json.loads((BASE / "summary.json").read_text())), "summary mismatch")
    print(data["finding"])
    print("核验通过", data["counts"])
    print("逐图首选差、优势双差", {
        s: (d["arm"]["mean"]["first"], d["arm"]["mean"]["delta"])
        for s, d in data["observations"]["by_map"].items()})
    print("拒绝测试", data["rejected"])
