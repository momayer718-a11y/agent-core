"""Read-only fixed-source sensitivity to a delayed return indicator."""

from .commonline import stable
from .contract import require
from .guard import tick


def assess(view, windows, initial, closed, cap):
    """Called only after validation by trace. Use inclusive integer time throughout."""
    tick(cap)
    takes = view["takes"]
    latest = max(takes.values(), default=0)
    ready = closed
    trials = {}
    for src, (low, high) in sorted(windows.items()):
        tick(latest + high + cap)
        if not takes:
            continue
        releases = {key: row for key, row in view["releases"].items() if row[0] == src}
        through = view["through"].get(src, -1)
        if latest + high + cap > through:
            ready = False

        def fit(d):
            limits = {src: [low, high + d]}
            ends = {src: through} if through >= 0 else {}
            return stable(takes, releases, limits, ends)[src]

        # Increasing the allowance cannot invalidate an earlier assignment.
        # Restricting the observed tick to [take + low, take + high + d]
        # is exact for independently delayed readings (no common offset).
        upper = 0 if src in initial["sources"] else cap
        pairs = fit(upper)
        if pairs is None:
            continue
        lower = -1
        while upper - lower > 1:
            trial = (upper + lower) // 2
            found = fit(trial)
            if found is None:
                lower = trial
            else:
                upper, pairs = trial, found
        proof = {}
        used = set()
        for q, k in pairs.items():
            t = takes[q]
            if k is not None:
                require(k not in used, "duplicated return in sensitivity witness")
                used.add(k)
                mark = releases[k][1]
            else:
                # A possible reading in the unsealed part, never a receipt.
                mark = max(through + 1, t + low)
            real = min(t + high, mark)
            lag = mark - real
            require(t + low <= real <= t + high and 0 <= lag <= upper, "invalid delay example")
            proof[q] = dict(
                release=k,
                observed=k is not None,
                meter_tick=mark,
                possible_return_tick=real,
                possible_lag=lag,
            )
        require(max(x["possible_lag"] for x in proof.values()) == upper, "nonminimal bound")
        trials[src] = {"min_lag": upper, "example": proof}
    names = sorted(trials)
    require(set(initial["sources"]) <= set(names), "lost a feasible source")
    new = min(
        (trials[k]["min_lag"] for k in names if k not in initial["sources"]), default=None
    )
    return dict(
        max_lag=cap, complete=ready, sources=names, first_addition=new, by_source=trials
    )


def explain(data):
    lines = [f"只复核整批同线，允许每份返还读数各自晚 0 到 {data['max_lag']} 拍。"]
    for name, item in data["by_source"].items():
        seen = all(p["observed"] for p in item["example"].values())
        note = "用现有读数可解释" if seen else "例子含未到读数"
        lines.append(f"{name}　最少须允许 {item['min_lag']} 拍，{note}。")
    if not data["complete"]:
        lines.append("放宽后的时段未收齐。")
    if data["survives"]:
        lines.append("原来的唯一候选在这个范围内仍然唯一。")
    else:
        lines.append("不能确认原来的唯一判断在这个范围内仍成立。")
    lines.append("这只检验返还表报晚，不覆盖外部取用也在排队或仪表接错。")
    return lines
