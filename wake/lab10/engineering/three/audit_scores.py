"""Score the recorded decisions with individual positions and explicit rotations."""

from collections import Counter, defaultdict
from functools import lru_cache

from audit_plant import equal, records


@lru_cache(maxsize=32768)
def rotations(held, errors, first, unit):
    # Move the decision inclusions, keeping the answers fixed.
    f = total = 0
    for shift in range(len(held)):
        moved = held[shift:] + held[:shift]
        f += int(first is not None and moved[first])
        total += sum(moved[i] for i in errors)
    return f * unit, total * unit


def check(stage):
    extra = stage == "hold"
    size, scale = (9, 2520) if extra else (7, 420)
    methods = ["after", "all", "capacity", "learn_bath", "learn_loop", "open", "site", "wall"]
    if extra:
        methods.extend(["inventory", "until_empty", "until_move"])
    totals = defaultdict(Counter)
    count = 0
    adjacent = Counter()
    stream = [records(stage + "_" + key) for key in ["pre", "at", "seen", "first"]]
    if extra:
        stream.append(records(stage + "_added"))
    for case, parts in enumerate(zip(*stream, strict=True)):
        row = {k: v for fragment in parts for k, v in fragment.items()}
        query = row["requests"]
        errors = tuple(j for j in range(size) if row["old"][j] != row["visible"][j])
        wrong = len(errors)
        t = errors[0] if errors else None
        equal(parts[3], dict(case=str(case), first=str(t+1) if errors else "-",
                             wrong=str(wrong), pending="0", unanswered="0"), "first")
        if "?" in row["old"] + row["visible"]:
            raise ValueError("unscored")
        focus = [dict(A=1, B=2, C=4)[v] for v in query]
        if stage == "dev" and row["change"] == "slow" and errors:
            caught = bool(int(row["learn_loop"][t]) & focus[t])
            if not caught or query[:t].endswith(query[t] * 3):
                adjacent[row["kind"], caught, query[:t].endswith(query[t] * 3)] += 1
        groups = []
        for q in set(query):
            ids = [i for i, x in enumerate(query) if x == q]
            local = tuple(ids.index(i) for i in errors if i in ids)
            if local:
                groups.append((ids, local, ids.index(t) if t in ids else None))
        row.update(open="0" * size, all="7" * size)
        for name in methods:
            flags = list(map(int, row[name]))
            if name == "site":
                held = tuple(bool(b) for b in flags)
            else:
                held = tuple(bool(b & mask) for mask, b in zip(flags, focus, strict=True))
            num = sum(held)
            saved = sum(held[i] for i in errors)
            cost = num - saved
            c = totals[row["kind"], row["change"], name]
            c["runs"] += 1
            c["requests"] += size
            c["holds"] += num
            c["wrong"] += wrong
            c["correct"] += size - wrong
            c["cost"] += cost
            c["kept"] += size - cost - wrong
            c["saved"] += saved
            c["left"] += wrong - saved
            if not errors:
                c["clean"] += 1
                c["clean_holds"] += num
                c["clean_touched"] += int(num > 0)
                continue
            c["error_runs"] += 1
            if name == "after":
                equal(held[t], False, "no action before feedback")
                c["after"] += 1
            elif held[t]:
                if name == "site":
                    c["site"] += 1
                else:
                    lead = 0
                    for mask in reversed(flags[:t]):
                        if not (mask & focus[t]):
                            break
                        lead += 1
                    c["early"] += 1
                    c["lead_sum"] += lead
                    c[f"lead{lead}"] += 1
                    c["earlier"] += int(lead >= 1)
            f, s = rotations(held, errors, t, scale // size)
            c["cycle_first"] += f
            c["cycle_saved"] += s
            for ids, local, j in groups:
                f, s = rotations(tuple(held[i] for i in ids), local, j, scale // len(ids))
                c["route_first"] += f
                c["route_saved"] += s
        count += 1
    equal(count, 48384 if extra else 34992, "number of worlds")
    columns = ("runs requests unanswered pending correct wrong holds saved cost kept left "
               "error_runs clean clean_holds clean_touched early earlier site after lead_sum "
               "cycle_first route_first cycle_saved route_saved").split()
    columns += ["lead" + str(i) for i in range(size)]
    actual = list(records(stage + "_scores"))
    want = []
    for key, c in sorted(totals.items()):
        item = dict(kind=key[0], change=key[1], method=key[2], scale=str(scale))
        item.update({field: str(c[field]) for field in columns})
        want.append(item)
    for a, b in zip(actual, want, strict=True):
        equal(a, b, "counters")
    equal(len(want), 8 * len(methods), "score groups")
    if stage == "dev":
        equal(dict(adjacent), {("loop", False, True): 195, ("loop", True, True): 12,
                               ("bath", False, True): 187}, "consecutive requests")
    print("independent scores and rotations", stage, len(want), "groups", flush=True)


def check_totals():
    source = {s: list(records(s + "_scores")) for s in ("dev", "hold")}
    comparison = set()
    for row in records("totals"):
        stage, panel, method = (row[k] for k in ("stage", "panel", "method"))
        group = [r for r in source[stage] if r["method"] == method
                 and (panel == "all" or panel == r["change"])]
        equal(len(group), 8 if panel == "all" else 2, "scope count")
        equal({x["scale"] for x in group}, {row["scale"]}, "scale")
        for key in row.keys() - {"stage", "panel", "method", "scale"}:
            equal(int(row[key]), sum(int(x.get(key, 0)) for x in group), (stage, panel, method, key))
        if method == "learn_loop" and panel == "slow":
            for x in group:
                observed = int(x["early"]) * int(x["scale"])
                equal(observed > max(int(x[k]) for k in ("cycle_first", "route_first")),
                      True, "matched comparisons")
                equal(int(x["kept"]) * 2 > int(x["correct"]), True, "retention")
        comparison.add((stage, panel, method))
    equal(len(comparison), 95, "rollups")
    print("independent rollups", len(comparison), flush=True)


if __name__ == "__main__":
    for cohort in ("dev", "hold"):
        check(cohort)
    check_totals()
