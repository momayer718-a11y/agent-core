"""Expand the frozen records for one schedule. No simulation or new trials."""

import argparse
import csv
from pathlib import Path
import re

from casebill import cost


ROOT = Path(__file__).resolve().parent
NAMES = dict(D="dev", H="hold", M="small", W="wide", S="steep")
EARLY = ("live", "gear", "fast", "fresh", "stick", "erase", "swap", "opposite", "early", "blank")
LATER = ("live", "gear", "fast", "fresh", "stick", "stops", "blank", "wipe", "carry", "skip5",
         "reverse", "no2", "no3", "no7", "no8")


def rows(table):
    with (ROOT / (table+".csv")).open(encoding="ascii", newline="") as f:
        yield from csv.DictReader(f)


def fetch(batch, name, key):
    result = next((row for row in rows(batch+"_"+name) if row["key"] == key), None)
    if result is None:
        raise ValueError("unknown profile in this batch")
    return result


def decode(code):
    return [int(s, 36) for s in code[1:]]


def open_case(key, arm="live", rule=None, phase=None):
    if re.fullmatch("[DHMSW][0-9]{5}", key) is None:
        raise ValueError("invalid profile")
    batch = NAMES[key[0]]
    cfg = fetch(batch, "settings", key)
    home = fetch(batch, "gear", key)
    if key[0] in "DH":
        if arm not in EARLY or rule not in (None, "bar", "short", "spring") or phase is not None:
            raise ValueError("D and H have a fixed phase and use a bar, short or spring rule")
        fixed = arm in ("gear", "fast", "fresh", "blank")
        name = arm if fixed or rule in (None, "bar") else rule+"_"+arm
        path = fetch(batch, name, key)
        d = int(cfg["phase"])
        x, y = int(cfg["x"]), int(cfg["y"])
        mode = "".join("j" if j else "f" if f else "g"
                       for f, j in zip(decode(path["direct"]), decode(path["stalled"])))
        old = list(zip(*(decode(home[k]) for k in "abc")))
        new = list(zip(*(decode(path[k]) for k in "abc")))
        rule = rule or "bar"
    else:
        if arm not in LATER or rule is not None or phase not in (None, 1, 5):
            raise ValueError("M, W and S accept --phase 1 or 5 and an assembly arm")
        d = 1 if phase is None else phase
        x, y = 12, 13
        rule = "stops" if arm == "stops" else "spring"
        path = fetch(batch, arm, key)
        mode = path["mode"]
        times = {int(r["entry"]): tuple(int(r[k]) for k in "abc")
                 for r in rows(batch+"_times") if int(r["d"]) == d}
        old = [times[t] for t in decode(home["entry"])]
        new = [times[t] for t in decode(path["entry"])]
    timeline, paired = [], []
    for i, (a, b, m, ref, now) in enumerate(zip(
            decode(path["left"]), decode(path["right"]), mode, old, new, strict=True)):
        timeline.append(((a, b), (max(x-a, 0), max(y-b, 0)), m, ref, now))
        for j, side in enumerate("abc"):
            paired.append(dict(id=side+str(i), side=side, base=ref[j], trial=now[j],
                               limit=(12, 3, 3)[j]))
    return dict(key=key, d=d, rule=rule, arm=arm, steps=timeline, bill=cost(paired))


def render(result):
    m = {"g": "减速", "f": "直行", "j": "卡住"}
    out = ["{key}  d={d}  {rule}  {arm}".format(**result),
           "耗时按 a、b、c 列出。每件从原始到货算到全部卸完自己的工作。",
           "序号    开度      缺口     实做      始终减速       实做耗时"]
    for i, (height, need, mode, before, after) in enumerate(result["steps"]):
        out.append(f"{i:3}   {str(height):10}{str(need):10} {m[mode]}  {str(before):14} {after}")
    bill = result["bill"]
    out += ["判定 "+bill["label"]+"，全体新减旧 "+str(bill["change"])+" 拍",
            "慢件 "+" ".join(bill["slower"]), "快件 "+" ".join(bill["faster"])]
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key")
    parser.add_argument("--phase", choices=(1, 5), type=int)
    parser.add_argument("--rule", choices=("bar", "short", "spring"))
    parser.add_argument("--arm", choices=sorted(set(EARLY+LATER)), default="live")
    args = parser.parse_args()
    try:
        print(render(open_case(args.key, args.arm, args.rule, args.phase)))
    except ValueError as exc:
        parser.error(str(exc))
