"""Read one published case as ordinary timestamps. No scheduling or writes."""

import argparse
import csv
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent


def select(name, case):
    with (ROOT / (name + ".csv")).open(encoding="ascii", newline="") as f:
        return [r for r in csv.DictReader(f) if r["case"] == case]


def unpack(encoded):
    return list(bytes.fromhex(encoded[1:]))


def inspect_case(case, arm="learn"):
    if not re.fullmatch(r"[DHN][0-9]{4}", case):
        raise ValueError("expected D, H or N followed by four digits")
    batch = {"D": "dev", "H": "hold", "N": "new"}[case[0]]
    options = select(batch + "_cases", case)
    if not options:
        raise ValueError("case is outside this census")
    meta = options[0]
    if batch == "new":
        source = select("new_" + meta["gate"] + "_runs", case)
        data = [r for r in source if r["arm"] == arm]
        if not data:
            raise ValueError("unknown comparison")
    elif arm in ("now", "fixed", "learn", "mismatch", "revision", "erase", "pulse", "edit"):
        data = select(batch + "_" + arm, case)
    else:
        raise ValueError("unknown comparison")
    receipts = []
    for record in data:
        lines = []
        for p, side in enumerate("ab"):
            dates = unpack(meta[side])
            begin = unpack(record["start_" + side])
            moves = list(map(int, record["wait_" + side][1:]))
            for i, t in enumerate(dates):
                ends = [s+1 for s in begin if s < t]
                seen = ends.copy()
                if arm == "edit" and p == int(record["who"]) and i >= int(record["idx"]):
                    lo, hi = int(record["lo"]), int(record["hi"])
                    seen[lo:hi] = [a+1 for a in dates[lo:hi]]
                prior = [dates[:i+1], seen, moves[:i]]
                if arm == "erase":
                    prior = [[t], [], []]
                sent = t + moves[i]
                mode = arm.removeprefix("cut_")
                if mode == "edit":
                    mode = "learn"
                if mode == "pulse":
                    mode = "script"
                elif mode == "skip":
                    mode = "override" if p == int(meta["who"]) and i == 3 else "learn"
                lines.append({"side": side, "index": i, "arrival": t,
                              "physical_returns": ends, "local": prior, "rule": mode,
                              "wait": moves[i],
                              "submit": sent, "start": begin[i], "finish": begin[i]+1,
                              "queue": begin[i]-sent, "service": 1, "total": begin[i]+1-t,
                              "late": begin[i]+1-t > 3,
                              "versus_now": record["delta_" + side][i]})
        lines.sort(key=lambda r: (r["arrival"], r["side"]))
        times = {k: int(record[k]) for k in ("total_a", "total_b", "worst_a", "worst_b",
                                                "late_a", "late_b", "end", "net")}
        focus = record.get("who", meta.get("who"))
        receipts.append({"focus": None if focus is None else "ab"[int(focus)],
                         "items": lines, "summary": times})
    return {"case": case, "gate": meta["gate"], "phase": int(meta["phase"]),
            "arm": arm, "runs": receipts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    parser.add_argument("arm", nargs="?", default="learn")
    args = parser.parse_args()
    try:
        print(json.dumps(inspect_case(args.case, args.arm), ensure_ascii=False, indent=2))
    except ValueError as exc:
        parser.error(str(exc))
