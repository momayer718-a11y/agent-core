"""Cost and correctness of reopening decisions after a change.

Three independent finite applications. No model or production inputs.
The synthetic patch is data selecting built-in functions, never user code.
"""

from collections import Counter
from random import Random

from discovery.handoff import DOMAINS

CHECKS = ("structure", "reference", "quality", "custody")
DECLARED = {
    "structure": {"work"},
    "reference": {"work", "reference"},
    "quality": {"work", "rule"},
    "custody": {"owner", "roster"},
}
MODES = (
    "freeze",
    "work_only",
    "recheck",
    "declared",
    "omission",
    "reads",
    "ambient",
    "guarded",
)
CHANGES = (
    "stable",
    "note",
    "work_good",
    "work_bad",
    "reference_safe",
    "reference_bad",
    "rule_bad",
    "owner_bad",
    "roster_bad",
    "compound",
)


def patch(name, x):
    # Normalize signed quantities. Old examples do not cover all inputs.
    return {"clamp": max(0, x), "absolute": abs(x), "off_by_one": max(0, x) + 1}[name]


def evaluate(domain, check, read):
    if check == "custody":
        return read("owner") in read("roster")
    work = read("work")
    if domain == "catalog":
        if check == "structure":
            return len(work) == 4 and len(set(work)) == 4
        if check == "reference":
            return set(work).isdisjoint(read("reference"))
        return all(len(word) >= read("rule") for word in work)
    if domain == "patch":
        if check == "structure":
            return work in ("clamp", "absolute", "off_by_one")
        if check == "reference":
            return all(patch(work, x) == expected for x, expected in read("reference"))
        return patch(work, 0) == read("rule")
    if domain == "kits":
        if check == "structure":
            return len(work) == len(set(work)) and len(work) == 4
        if check == "reference":
            return set(work) <= set(read("reference"))
        return read("rule") in work
    raise ValueError(domain)


def fixture(domain, i, seed=718):
    idx = Random(seed + i).randrange(100, 100000)
    if domain == "catalog":
        work = tuple(f"card-{idx + d}" for d in range(4))
        good = (*work[:3], "new-card")
        bad = (*work[:3], work[0])
        ref = ("archived",)
        safe = ref + ("old",)
        conflict = ref + (work[0],)
        rule, tighter = 4, 20
    elif domain == "patch":
        work, good, bad = "absolute", "clamp", "off_by_one"
        ref = ((0, 0), (idx, idx))
        safe = ref + ((1, 1),)
        conflict = ref + ((-1, 0),)
        rule, tighter = 0, 1
    elif domain == "kits":
        work = tuple(range(idx, idx + 4))
        good = tuple(reversed(work))
        bad = work[:-1]
        ref = work + (idx + 4,)
        safe = ref + (idx + 5,)
        conflict = ref[1:]
        rule, tighter = idx, idx + 12
    else:
        raise ValueError(domain)
    original = {
        "work": work,
        "reference": ref,
        "rule": rule,
        "owner": "a",
        "roster": ("a", "b"),
        "note": "start",
    }
    changes = (
        {},
        {"note": "copied"},
        {"work": good},
        {"work": bad},
        {"reference": safe},
        {"reference": conflict},
        {"rule": tighter},
        {"owner": "c"},
        {"roster": ("b",)},
        {
            "work": good,
            "reference": conflict,
            "rule": tighter,
            "owner": "b",
            "roster": ("a",),
        },
    )
    k = i % len(CHANGES)
    return original, {**original, **changes[k]}, CHANGES[k]


def execute(domain, state, check, hidden=False):
    seen = set()

    def read(key):
        if not (hidden and key == "reference"):
            seen.add(key)
        return state[key]

    return evaluate(domain, check, read), seen


def plan(domain, before, after, mode):
    if mode not in MODES:
        raise ValueError(mode)
    changed = {k for k in before if after[k] != before[k]}
    ran = []
    for check in CHECKS:
        _, reads = execute(domain, before, check, hidden=mode in ("ambient", "guarded"))
        if mode == "freeze":
            deps = set()
        elif mode == "work_only":
            deps = {"work"}
        elif mode == "omission":
            deps = DECLARED[check] - {"reference"}
        elif mode == "declared":
            deps = DECLARED[check]
        else:
            deps = reads
        # The host knows which adapter reads outside the trace. If that
        # declaration is itself wrong, 'ambient' shows the remaining risk.
        if (
            mode == "recheck"
            or (mode == "guarded" and check == "reference")
            or deps & changed
        ):
            ran.append(check)
    return ran


def compare(domain, before, after, mode):
    ran = plan(domain, before, after, mode)
    return {
        k: execute(domain, after if k in ran else before, k)[0] for k in CHECKS
    }, ran


def study(n=1000):
    out = {}
    for domain in DOMAINS:
        counts = {m: Counter() for m in MODES}
        for i in range(n):
            before, after, _change = fixture(domain, i)
            gold = {k: evaluate(domain, k, after.__getitem__) for k in CHECKS}
            for mode in MODES:
                decisions, ran = compare(domain, before, after, mode)
                stats = counts[mode]
                stats["calls"] += len(ran)
                stats["wrong_pass"] += int(
                    all(decisions.values()) and not all(gold.values())
                )
                stats["wrong_hold"] += int(
                    not all(decisions.values()) and all(gold.values())
                )
                stats["wrong_conditions"] += sum(
                    decisions[k] != gold[k] for k in CHECKS
                )
        out[domain] = counts
    out["total"] = {
        m: {k: sum(out[d][m][k] for d in DOMAINS) for k in counts[m]} for m in MODES
    }
    return out


def crossover(n=2000, seed=2026):
    """Prospective test of transitions between good, failing and mixed states."""
    rng = Random(seed)
    totals = {m: Counter() for m in MODES}
    for d in DOMAINS:
        for i in range(n):
            states = [fixture(d, j, seed + 100 * i - j) for j in range(len(CHANGES))]
            base = states[0][0]

            def mixed(base=base, states=states):
                return {
                    k: rng.choice(
                        [base[k]]
                        + list(
                            dict.fromkeys(s[1][k] for s in states if s[1][k] != base[k])
                        )
                    )
                    for k in base
                }

            a, b = mixed(), mixed()
            truth = {k: evaluate(d, k, b.__getitem__) for k in CHECKS}
            for m in MODES:
                out, ran = compare(d, a, b, m)
                totals[m].update(
                    calls=len(ran),
                    wrong_pass=int(all(out.values()) and not all(truth.values())),
                    wrong_hold=int(not all(out.values()) and all(truth.values())),
                    wrong_conditions=sum(out[k] != truth[k] for k in CHECKS),
                )
    return totals


if __name__ == "__main__":
    import json

    print(json.dumps(study(), indent=2))
