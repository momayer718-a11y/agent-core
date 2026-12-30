"""All 31,104 joint-bounds checks for the registered single-take world."""

import argparse
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if (HERE.parents[1] / "corework/trace.py").exists():
    sys.path.insert(0, str(HERE.parents[1]))
from corework.trace import trace  # noqa: E402


def sample(wait, record, end=50):
    events = [dict(op="take", id="work", tick=wait, seen=wait)]
    for lane, stamp in zip("AB", record, strict=True):
        events.append(
            dict(op="release", id="meter" + lane, source=lane, tick=stamp, seen=stamp)
        )
    events.sort(key=lambda x: x["seen"])
    for lane in "AB":
        events.append(dict(op="seal", id="end" + lane, source=lane, tick=end, seen=end))
    events.append(dict(op="close", id="desk", tick=end, seen=end))
    return {"events": events, "windows": {"A": [4, 7], "B": [4, 7]}}


def reconstruct(wait, clock, cap):
    # Exhaust all hidden handovers and lamp delays. No interval solver here.
    return min(
        (
            wait - depart
            for depart in range(wait + 1)
            for elapsed in range(4, 8)
            for lag in range(cap + 1)
            if depart + elapsed + lag == clock
        ),
        default=None,
    )


def run():
    output = {}
    tests = 0
    for group in ("gate", "decoy", "exit"):
        table = [[[0, 0, 0, 0] for _ in range(9)] for _ in range(9)]
        cases = 0
        for span, hold, pos, owner in itertools.product(
            range(4, 8), range(1, 9), range(2), range(2)
        ):
            cases += 1
            t = (
                20
                if group == "decoy" or group == "gate" and pos != owner
                else 20 + hold
            )
            lamps = [20 + span, 20 + span]
            lamps[pos] += hold
            case = sample(t, lamps)
            for d in range(9):
                mins = [reconstruct(t, r, d) for r in lamps]
                for q in range(9):
                    tests += 1
                    check = trace(case, 51, max_lag=d, exit_lag=q)["exit_check"]
                    assert check["complete"]
                    feasible = {
                        name: delay
                        for name, delay in zip("AB", mins, strict=True)
                        if delay is not None and delay <= q
                    }
                    assert check["sources"] == sorted(feasible)
                    assert feasible == {
                        n: v["min_exit_wait"] for n, v in check["by_source"].items()
                    }
                    if not feasible:
                        column = 3
                    elif len(feasible) > 1:
                        column = 2
                    else:
                        column = int("AB"[owner] not in feasible)
                    table[d][q][column] += 1
        assert cases == 128
        assert all(sum(row) == cases for seq in table for row in seq)
        output[group] = table
    assert tests == 31104
    return dict(
        order=["single_right", "single_wrong", "multiple", "conflict"],
        case_count=384,
        checks=tests,
        axes=["meter", "exit"],
        groups=output,
        prediction=all(block[8][8] == [0, 0, 128, 0] for block in output.values()),
    )


def endpoint():
    x = trace(sample(130, (136, 132), 149), 150, max_lag=8, exit_lag=2)
    assert x["lag_check"]["survives"] and not x["exit_check"]["survives"]
    assert x["exit_check"]["by_source"]["B"]["min_exit_wait"] == 2
    return x["exit_check"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--check", action="store_true")
    options.add_argument("--demo", action="store_true")
    options.add_argument("--grid", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("enable assertions")
    example = endpoint()
    if args.demo:
        print("同样在第 130 拍拿到，左表在 136 拍亮，右表在 132 拍亮。")
        print("如果只允许返还表晚亮，整批只剩左线。")
        for side, record in example["by_source"].items():
            mark = record["example"]["work"]
            print(
                f"{side} 最少允许出口等待 {record['min_exit_wait']} 拍，一种可能是第 {mark['possible_dispatch_tick']} 拍交出。"
            )
        print("计入出口等待，两条线都可能。不能据此确认实际交货者。")
    elif args.grid:
        print(json.dumps(run(), sort_keys=True, indent=2))
    else:
        assert run() == json.loads((HERE / "scope.json").read_bytes())
        print(
            "31,104 delay combinations match hidden-time enumeration and the stored grid"
        )
