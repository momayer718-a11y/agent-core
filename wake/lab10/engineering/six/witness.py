"""Show two unedited local timelines from the public census, without a simulation."""

import argparse
import csv
from pathlib import Path
import re

from lagparts import parts


HERE = Path(__file__).resolve().parent
BATCH = {"D": "dev", "H": "hold", "T": "wear0", "U": "wear15"}
ARMS = ("base", "guard", "now", "keep", "quit", "plain")


def find(filename, **fields):
    with (HERE / (filename+".csv")).open("r", newline="", encoding="ascii") as stream:
        for row in csv.DictReader(stream):
            if all(row[k] == str(v) for k, v in fields.items()):
                return row
    raise ValueError("no such record")


def unpack(key, away, arm="guard", side="a"):
    if (re.fullmatch("[DHTU][0-9]{4}", key) is None or arm not in ARMS or
            side not in ("a", "b") or away not in (0, 1)):
        raise ValueError("invalid selection")
    batch = BATCH[key[0]]
    p = {k: int(v) for k, v in find(batch+"_settings", key=key).items() if k != "key"}
    fields = {"pair": key, "away": away}
    if key[0] in "TU":
        name = "pin" if arm in ("quit", "plain") else "paths"
        fields["arm"] = arm
    else:
        name = {"base": "usual", "guard": "guard_usual"}.get(arm, arm)
    raw = find(batch+"_"+name, **fields)
    code = raw["wait_"+side][1:]
    effort = raw["work_"+side][1:]
    prior = []
    for i in range(p["event"]+8):
        t = i*p["period"]
        setup = 0
        if side == "a":
            t += p["radius"]
            if i == p["event"]:
                setup += p["load"]
                if arm != "plain":
                    t -= p["lead"]
            if i == p["event"]+1:
                setup += p["extra"]
            if i == p.get("site"):
                setup += p["q"]
        elif away and i >= 6:
            t -= p["drift"]
        w = int(code[i])
        s = t+w+setup
        d = s+int(effort[i])
        prior.append([t, w, s, d, d+p["lag"]])
    report = parts({str(i): r for i, r in enumerate(prior)})
    check = [int(raw[k+"_"+side]) for k in ("intent", "prep", "active", "notice", "total")]
    if (report["total"] != check or report["end"] != int(raw["end_"+side])
            or report["worst"] != int(raw["worst_"+side])):
        raise ArithmeticError("wrong calendar or account")
    return prior, report


def view(rows, i):
    at = rows[i][0]
    return [(at-t, w, s-t if s <= at else None,
             d-t if k <= at else None, k-t if k <= at else None)
            for t, w, s, d, k in rows[:i]]


def render(left, right=None, arm="guard", side="a"):
    right = right or left
    a, x = unpack(left, 0, arm, side)
    b, y = unpack(right, 1, arm, side)
    if len(a) != len(b):
        raise ValueError("choose timelines with the same number of jobs")
    lines = [f"左 原位 {left}    右 移开 {right}    方案 {arm}    本方 {side}",
             "每列依次为到货、主动等、递交、完成、获知。可见一栏只比较当时已知的相对经历。",
             "序号 |          左           |          右           | 可见 | 动作"]
    def show(job):
        return " ".join(f"{t:3}" for t in job)
    for i, (r, s) in enumerate(zip(a, b)):
        seen = "同" if view(a, i) == view(b, i) else "异"
        action = "同" if r[1] == s[1] else "异"
        lines.append(f"{i:4} | {show(r)}   | {show(s)}   |  {seen}  |  {action}")
    lines += ["合计依次为主动等、准备、处理、获知延迟、到货至完成。",
              "左 "+str(x["total"]), "右 "+str(y["total"])]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stay")
    parser.add_argument("away", nargs="?")
    parser.add_argument("--arm", choices=ARMS, default="guard")
    parser.add_argument("--side", choices=("a", "b"), default="a")
    args = parser.parse_args()
    try:
        print(render(args.stay, args.away, args.arm, args.side))
    except ValueError as exc:
        parser.error(str(exc))
