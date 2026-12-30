"""Conditional audit when dispatch can precede the external pickup.

For a pickup at T, dispatch may lie in [max(0,T-Q), T]. A reading can
lag dispatch by [a, b+D]. Independent delays, inclusive integer clocks.
"""

from .contract import require
from .guard import tick


def _fit(demand, supply, low, high, through, meter, wait):
    # Both lower and upper bounds are nondecreasing with external time.
    # Allocating the earliest usable observed return to the earliest deadline
    # preserves feasibility by exchange. Unsealed suffix items need no receipt.
    cursor = 0
    chosen = {}
    for t, q in demand:
        if t + high + meter > through:
            chosen[q] = None
            continue
        earliest = max(0, t - wait) + low
        while cursor < len(supply) and supply[cursor][0] < earliest:
            cursor += 1
        if cursor == len(supply) or supply[cursor][0] > t + high + meter:
            return None
        chosen[q] = supply[cursor][1]
        cursor += 1
    return chosen


def _witness(view, pairs, lo, hi, through, meter, bound):
    rows = {}
    for q, key in sorted(pairs.items()):
        t = view["takes"][q]
        if key is None:
            reading = max(through + 1, max(0, t - bound) + lo)
        else:
            reading = view["releases"][key][1]
        dispatch = min(t, reading - lo)
        actual = min(reading, dispatch + hi)
        require(0 <= dispatch <= t and 0 <= t - dispatch <= bound, "invalid dispatch")
        require(
            lo <= actual - dispatch <= hi and 0 <= reading - actual <= meter, "invalid return"
        )
        rows[q] = dict(
            release=key,
            observed=key is not None,
            meter_tick=reading,
            possible_dispatch_tick=dispatch,
            possible_return_tick=actual,
            possible_exit_wait=t - dispatch,
            possible_meter_lag=reading - actual,
        )
    require(max(a["possible_exit_wait"] for a in rows.values()) == bound, "nonminimal wait")
    return rows


def inspect_exit(view, windows, closed, meter, limit):
    tick(limit)
    tick(meter)
    demand = sorted((t, name) for name, t in view["takes"].items())
    last = max(view["takes"].values(), default=0)
    found = {}
    complete = closed
    for source, (lo, hi) in sorted(windows.items()):
        tick(last + hi + meter)
        if not demand:
            continue
        supply = sorted((t, key) for key, (s, t) in view["releases"].items() if s == source)
        through = view["through"].get(source, -1)
        if last + hi + meter > through:
            complete = False
        args = (demand, supply, lo, hi, through, meter)
        left, right = -1, min(limit, last)
        assign = _fit(*args, right)
        if assign is None:
            continue
        while right - left > 1:
            trial = (left + right) // 2
            possible = _fit(*args, trial)
            if possible is None:
                left = trial
            else:
                assign, right = possible, trial
        found[source] = dict(
            min_exit_wait=right, example=_witness(view, assign, lo, hi, through, meter, right)
        )
    return dict(
        max_exit_wait=limit,
        max_meter_lag=meter,
        sources=sorted(found),
        complete=complete,
        by_source=found,
    )


def explain_exit(check):
    lines = [
        f"同时允许交货后等候至多 {check['max_exit_wait']} 拍，返还表晚亮至多 {check['max_meter_lag']} 拍。"
    ]
    for src, proof in check["by_source"].items():
        suffix = (
            ""
            if all(e["observed"] for e in proof["example"].values())
            else "（例子含未到读数）"
        )
        lines.append(f"{src}　整批最少须允许出口等待 {proof['min_exit_wait']} 拍{suffix}。")
    if not check["complete"]:
        lines.append("记录未齐，不能据此确认。")
    if check["survives"]:
        lines.append("同时考虑两处等待，原来的唯一候选仍然唯一。")
    elif check["state"] == "multiple":
        lines.append("同时考虑两处等待，整批有多个可能来源。")
    else:
        lines.append("同时考虑两处等待，不能保留原来的唯一判断。")
    lines.append("只核对整批同线。真实内部交货时刻仍然未知。")
    return lines
