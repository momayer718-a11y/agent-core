"""Rebuild the published examples and export a paired workload for core balance."""

import argparse
import json
from pathlib import Path
import sys

from streak import change
from warmth import trials

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/balance.py").exists():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.balance import balance  # noqa: E402

CASES = ("free", "busy", "bridge", "day")


def assemble(streams, capacity, forced=None):
    jobs, events, ready = {}, [], {}
    for arm, records in zip(("base", "trial"), streams, strict=True):
        for side, items in zip("ab", records, strict=True):
            for number, (a, sent, done) in enumerate(items, 1):
                k = side + str(number)
                assert jobs.setdefault(k, [side, a, 1, 4]) == [side, a, 1, 4]
                ready[k] = a + int(k == forced)
                events.append(dict(arm=arm, id=k, times=[sent, done - 1, done], seen=done))
    return dict(
        capacity=capacity,
        jobs=jobs,
        ready=ready,
        events=sorted(events, key=lambda r: r["seen"]),
    )


def crossing(busy):
    shared = [[], []]
    for i, first in enumerate([0, 0, 1, 1]):
        at = i * 12
        for s in (0, 1):
            shared[s].append([at, at, at + 4 + int(s != first)])
    assert [change([(b - a, c - a) for a, b, c in line]) for line in shared] == [1, 0]
    choices = []
    for wait in (0, 1):
        sends = [48 + wait, 48 + int(busy)]
        suffix = []
        for s in (0, 1):
            end = sends[s] + 1
            if sends[0] == sends[1]:
                end += 3 + s
            suffix.append(shared[s] + [[48, sends[s], end]])
        choices.append(suffix)
    return assemble(choices, 1, "b5" if busy else None)


def case(name):
    if name in ("free", "busy"):
        return crossing(name == "busy")
    runs, first, other = trials(66003, "long")
    assert first == (169, 0, 17)
    baseline = other if name == "bridge" else runs["now"]
    return assemble([baseline[0], runs["both"][0]], 2)


def audit():
    result = {
        key: balance(case(key), 1500, focus="a5" if key in ("free", "busy") else "a18")
        for key in CASES
    }
    assert all(x["complete"] and not x["execution_authorized"] for x in result.values())
    for name, pairs in (("free", [[4, 5], [2, 1]]), ("busy", [[1, 2], [5, 6]])):
        arms = result[name]["arms"]
        assert [
            [a["by_job"][s + "5"]["total"] for s in "ab"] for a in [arms["base"], arms["trial"]]
        ] == pairs
    remembered = [
        result[name]["arms"]["trial"]["history"]["focus"]["recent"] for name in ("free", "busy")
    ]
    assert remembered[0] == remembered[1] == [[0, 4], [0, 4], [0, 5], [0, 5]]
    detail = result["bridge"]["delta"]["delta"]
    assert {k: v for k, v in detail.items() if v} == {"a18": 1, "b18": 1, "a19": -3, "b19": -3}
    assert result["bridge"]["verdict"]["net"] == 4
    assert result["day"]["verdict"]["net"] == 29 and not result["day"]["verdict"]["joint"]
    return result


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    ap = argparse.ArgumentParser(description=__doc__)
    options = ap.add_mutually_exclusive_group()
    options.add_argument("--case", choices=CASES, help="print an input for core balance")
    options.add_argument("--json", action="store_true", help="print the four actual audits")
    args = ap.parse_args()
    views = audit()
    if args.case:
        print(json.dumps(case(args.case), indent=2))
    elif args.json:
        print(json.dumps(views, sort_keys=True, indent=2))
    else:
        print("同样的四次经历，甲递交后花了 4、4、5、5 拍。")
        print("乙能走，甲让一步把 4、5 拍变成 2、1 拍。")
        print("乙忙一拍，甲再等就把 1、2 拍变成 5、6 拍。")
        print("另一套装置，两人都晚一拍完工，底板保温到第 179 拍。")
        print("下一件各省三拍。只改变这一次，双方各净省两拍，也各多一件超时。")
        print("全日相对都立即，合计省了 29 拍，却新增 40 件超时。")
        print("用 --case free、busy、bridge 或 day 导出相应清单。只供核对。")
