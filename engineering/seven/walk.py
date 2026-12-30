"""Four fixed replays. Inspection only. No labels sent to either actor."""

import argparse
import json

import occupied
import pressure
from bridges import pack, records, review


def reading(row):
    return dict(
        ready=row[0],
        wait=row[1],
        submit=row[2],
        pressure=row[3] - row[2],
        a=row[4],
        b=row[7] - row[5],
    )


def book():
    return pack(list(records(81001, "five")), list("abcde"), "five")[0]


def parts(work, log, at, *, omit=None):
    """Read weights from events, without access to the machine's stored pressures."""
    i, j = work[at - 1]
    paths = {}
    for lane, distance in [("direct", 0), ("bend", 2)]:
        matches = [
            (x, y, row[3] - row[2])
            for k, ((x, y), row) in enumerate(
                zip(work[: at - 1], log[: at - 1], strict=True), 1
            )
            if row[1] == distance and k != omit
        ]
        common = sum(v for _, _, v in matches)
        left = sum(v for x, _, v in matches if x == i)
        right = sum(v for _, y, v in matches if y == j)
        paths[lane] = dict(
            common=common,
            left=left,
            right=right,
            distance=distance,
            total=common + left + right + distance,
        )
    chosen = int(paths["direct"]["total"] > paths["bend"]["total"]) * 2
    assert log[at - 1][1] == chosen
    return paths


def scenes():
    slow, work = pressure.supply(84001)
    log = pressure.play(slow, work)[0]
    single = [
        {"id": k, "pair": list(work[k - 1]), **reading(log[k - 1])}
        for k in (28, 29, 30, 117)
    ]
    assert [x["wait"] for x in single] == [2, 0, 2, 0] and single[1]["pair"] == single[
        -1
    ]["pair"]
    weights = [parts(work, log, x["id"]) for x in single]
    assert [tuple(p[k]["total"] for k in ("direct", "bend")) for p in weights] == [
        (36, 26),
        (20, 22),
        (28, 26),
        (44, 50),
    ]
    assert all(
        weights[1][k]["left"] == weights[1][k]["right"] == 0 for k in ("direct", "bend")
    )
    slow, work = pressure.supply(84002)
    same = pressure.play(slow, work)[0]
    without = pressure.play(slow, work, drop=8)[0]
    assert same[:9] == without[:9] and not same[9][1] and without[9][1] == 2
    assert all(x != y for x, y in zip(work[8], work[9], strict=True))
    deletion = dict(
        source=list(work[8]),
        next=list(work[9]),
        ninth=reading(same[8]),
        kept=reading(same[9]),
        removed=reading(without[9]),
        kept_weights=parts(work, same, 10),
        removed_weights=parts(work, without, 10, omit=9),
    )
    slow, work, c = occupied.supply(85001)
    job = 274
    times = {x: occupied.prep(slow, x) for x in occupied.ITEMS}
    original = occupied.play(times, work, c, "raw")[0][job]
    assert original[1] == 0 and original[9] == 4
    foreign = {
        "release": c[job],
        "chosen": reading(original),
        "other": reading(occupied.service(original[0], c[job], 2)),
    }
    sample = book()
    cases = []
    for name in ["r3", "r16"]:
        row = review(sample, 1792, focus=name, local_scope=True)["rows"][0]
        p = row["prior"]
        cases.append(
            dict(
                id=name,
                whole=p["state"],
                clash=p["clash"],
                here=p["local_scope"],
                outcome=row["outcome"]["label"],
            )
        )
    assert all(r["clash"] == ["r1", "r2"] for r in cases)
    assert [r["here"]["state"] for r in cases] == ["conflict", "consistent"]
    return dict(
        single=single, weights=weights, deletion=deletion, foreign=foreign, cases=cases
    )


def explain(data):
    text = [
        "一件工作怎样改变下一次选择 · 合成回放",
        "",
        "一   同一套夹具，旧做法可以回来",
    ]
    for r, pp in zip(data["single"], data["weights"], strict=True):
        route = "绕两拍" if r["wait"] else "走直道"
        text.append(
            f"第 {r['id']} 件用 {r['pair']}，直路合计 {pp['direct']['total']}、弯路合计 {pp['bend']['total']}，{route}，甲用 {r['a']} 拍、乙用 {r['b']} 拍。"
        )
    text.append("合计包括公共片、左右夹具片和路长，取小的一边。")
    text.append("第 29 件的两只夹具都没受过压。两路公共片都为 20，短路占优。")
    x = data["deletion"]
    text.extend(
        [
            "",
            "二   只拿掉上一件的压力",
            "换一份日程。第 9 和第 10 件没有共用夹具，这一处通过公共挡片传递。",
        ]
    )
    for label, key in [("保留", "kept"), ("撤去", "removed")]:
        r = x[key]
        p = x[key + "_weights"]
        text.append(
            f"{label}压力时直路合计 {p['direct']['total']}，弯路合计 {p['bend']['total']}。"
        )
        text.append(
            f"{label}第 9 件留下的压力，第 10 件等 {r['wait']} 拍，甲乙分别用 {r['a']}、{r['b']} 拍。"
        )
    y = data["foreign"]
    text.extend(
        [
            "",
            "三   选得好也会受压",
            f"丙到第 {y['release']} 拍才让开。走直道甲用 {y['chosen']['a']} 拍，改走弯要 {y['other']['a']} 拍。",
            f"乙都用 {y['chosen']['b']} 拍。较好的路仍被压了 {y['chosen']['pressure']} 拍。",
            "",
            "四   单独用离线工具复核先例",
            "另看五工序。r1、r2 的工序都相同，结果相反。这一本的统一划分被推翻。",
        ]
    )
    cases = data["cases"]
    names = "、".join("+".join(r["columns"]) for r in cases[1]["here"]["gain"])
    text.append("r3 和这对冲突完全相同。r16 单独能找到支持条件 " + names + "。")
    text.append("支持只描述以往对照，不能保证本件也有利。")
    return "\n".join(text)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable checks")
    p = argparse.ArgumentParser()
    pick = p.add_mutually_exclusive_group()
    pick.add_argument(
        "--case", action="store_true", help="export the five-column comparison"
    )
    pick.add_argument("--json", action="store_true")
    a = p.parse_args()
    if a.case:
        print(json.dumps(book(), sort_keys=True))
    else:
        result = scenes()
        print(
            json.dumps(result, indent=2, sort_keys=True) if a.json else explain(result)
        )
