"""Independent settlement of frozen actions, including every downstream route."""

from collections import Counter, defaultdict
from itertools import chain

from receipt_check import (bits, check, event_masks, generate, lines, load, raw_pull,
                           settings, validate)


RULES = {
    "initial": ["keep", "linear"],
    "sums": ["coupled", "complete", "repeat", "current", "permanent"],
    "contest": ["peak", "limited"],
}
BRANCHES = ["reverse", "omit", "clear", "rotate", "swap"]
PEOPLE = ["press", "clamp", "cart", "chain"]


def tickets(rows, q):
    """Job durations measured from each separate raw arrival."""
    press = [r[4] for r in rows]
    leave = [r[5] for r in rows]
    unload = [t+q+3 if t+q == a else t+q for t, a in zip(leave, press)]
    return (press, [t+8 for t in leave], [end-t for end, t in zip(unload, leave)],
            [end+8 for end in unload])


def compare(key, q, old, new, start, at, totals):
    _, _, _, _, _, w, k, reserve, work, _, _ = key
    deadlines = (reserve+work+w, k+8, q, k+8+q)
    lost_masks = []
    benefited = False
    for side, prices, costs, limit in zip(PEOPLE, old, new, deadlines, strict=True):
        c = totals[side]
        former, latter = sum(prices), sum(costs)
        w0, w1 = max(prices), max(costs)
        l0 = sum(a > limit for a in prices)
        l1 = sum(b > limit for b in costs)
        change = former-latter
        single = prices[at]-costs[at] if at is not None else 0
        bad = good = up = down = 0
        for j, (a, b) in enumerate(zip(prices, costs, strict=True)):
            if b > a:
                bad += 2**j
                down += b-a
            elif b < a:
                good += 1
                up += a-b
        check(up-down == change, "sum of payments")
        c.update(total_old=former, total_new=latter, worst_old=w0, worst_new=w1,
                 late_old=l0, late_new=l1, faster=good, slower=bad.bit_count(), saved=up,
                 lost=down, startup=sum(prices[:start]), first_saving=single,
                 remaining_saving=change-single, cases_slower=int(bool(bad)),
                 cases_worse_tail=int(w1 > w0), cases_extra_late=int(l1 > l0), net=change)
        lost_masks.append(bad)
        benefited |= bool(good)
    return lost_masks, benefited


def entry(f, slow, n):
    costs = any(slow)
    data = dict(cases=1, jobs=n, engaged=bool(f["old"]), habit_proved=bool(f["protected"]),
                no_opportunity=not f["opportunity"], changed=bool(f["changed"]),
                wrong=bool(f["mistake"]), missed=bool(f["missed"]), gain=bool(f["gain"]),
                harmful=costs, gain_clean=bool(f["gain"]) and not costs,
                clean_upstream_cart_loss=bool(f["gain"] and not slow[0] and slow[2]),
                slot=bool(f["bracket"]), fresh_slot=bool(f["fresh_bracket"]),
                recurrent_slot=bool(f["repeated"]), target=bool(f["target"]),
                primary=bool(f["target"]) and not costs, pending_after_last=bool(f["pending"]),
                changed_at_end=f["changed"] >= 2**(n-1), no_change=not f["changed"])
    data.update({k+"_jobs": v.bit_count() for k, v in f.items()})
    return data


def edits(key, cut, base, actual, trial, masks, test, q, receipts, totals):
    start = next((i for i, job in enumerate(base) if job[2]), len(base))
    actual_bill, changed_bill = tickets(actual, q), tickets(trial, q)
    slow, faster = compare(key, q, actual_bill, changed_bill, start, cut, totals)
    more = any(r > s for u, v in zip(receipts, changed_bill) for s, r in zip(u, v))
    before = any(r > s for u, v in zip(receipts, actual_bill) for s, r in zip(u, v))
    on = bool(masks["target"]) and not before
    alt = bool(test["target"]) and not more
    diff = [j for j, (a, b) in enumerate(zip(actual, trial)) if a[2] != b[2]]
    check(not diff or (cut is not None and min(diff) >= cut), "earlier change")
    return dict(cases=1, cut=cut is not None, cut_changed=cut in diff,
                later_changed=any(j != cut for j in diff), any_changed=bool(diff),
                changed_jobs=len(diff), wrong_jobs=test["mistake"].bit_count(),
                wrong=bool(test["mistake"]), primary=alt, harm_vs_old=more,
                primary_lost=on and not alt, primary_added=alt and not on,
                harm_vs_real=any(slow), gain_vs_real=faster)


def audit_schedule(index, key, base_record, actions, branch, routes, summary, expenses,
                   changes, branch_bills, stages):
    check(list(key) == base_record["rig"], "schedule key")
    base = generate(key, actions["keep"]["events"]["actual"])
    check(base_record["rows"] == base and raw_pull(key, base) == base_record["pull"], "raw clocks")
    check(actions["complete"] == actions["repeat"], "complete versus direct memory")
    start = next((i for i, job in enumerate(base) if job[2]), len(base))
    receipts = {q: tickets(base, q) for q in routes}
    kind = "one" if key[2] is None else "two"
    groups = ("all", kind, key[4], "lag_"+str(key[-1]))
    for name, card in actions.items():
        check(card["index"] == index, "action index")
        rows = generate(key, card["events"]["actual"])
        observed, cut = event_masks(base, rows)
        check(observed == card["events"], (name, "event masks"))
        data = validate(key, rows, name, cut=cut if name == "peak" else None)
        if name == "peak":
            actual, masks, when, info = rows, observed, cut, data
        first = next((i for i, (a, b) in enumerate(zip(base, rows)) if a[2] != b[2]), None)
        cart, passes = [], []
        for q in routes:
            slow, _ = compare(key, q, receipts[q], tickets(rows, q), start, first, expenses[name])
            check(slow[0] == slow[1] == observed["mistake"], "unnoticed loss")
            cart.append(slow[2])
            result = entry(observed, slow, len(base))
            if result["primary"]:
                passes.append(q)
            for group in (*groups, kind+"_"+key[4], "k_"+str(key[6]), "w_"+str(key[5]), "q_"+str(q)):
                summary[name][group].update(result)
        check(cart == card["cart_slow"] and passes == card["primary_routes"], "route results")
    check(index == branch["index"] and set(branch["action"]) == set(BRANCHES), "fork index")
    check(all(branch[k] == value for k, value in info.items()), "competition history")
    stats = Counter(upstream=1, latch=int(start < len(base)), cut=int(when is not None))
    for tag, (_, leaders, _) in info["markers"].items():
        number = leaders.bit_count()
        for size, yes in (("unique", number == 1), ("multiple", number > 1), ("empty", not number)):
            stats[tag+"_"+size] += yes
    for vote, positions in info["votes"].items():
        stats[vote+"_jobs"] += positions.bit_count()
    for group in groups:
        stages[group].update(stats)
    for mode, action in branch["action"].items():
        changed = generate(key, action)
        validate(key, changed, "peak", cut=when, mode=mode)
        test, _ = event_masks(base, changed)
        check(when is not None or changed == actual, "intervention without cut")
        if when is not None:
            check(changed[:when] == actual[:when], "changed prefix")
        for q in routes:
            result = edits(key, when, base, actual, changed, masks, test, q, receipts[q],
                           branch_bills[mode])
            for group in groups:
                changes[mode][group].update(result)


def inspect(held=False):
    routes = list(range(12, 20)) if held else [6, 12, 15]
    tags = list(chain.from_iterable(RULES.values()))
    plan = {"held": tags} if held else RULES
    base, branches = ("held", "held") if held else ("initial", "contest")
    files = [lines(prefix+"_"+name) for prefix, names in plan.items() for name in names]
    summary = {name: defaultdict(Counter) for name in tags}
    bills = {name: defaultdict(Counter) for name in tags}
    changes = {name: defaultdict(Counter) for name in BRANCHES}
    branch_bills = {name: defaultdict(Counter) for name in BRANCHES}
    stages = defaultdict(Counter)
    counts = Counter()
    batch = zip(settings(held), lines(base+"_base"), lines(branches+"_forks"), *files, strict=True)
    for j, (key, raw, branch, *cards) in enumerate(batch):
        audit_schedule(j, key, raw, dict(zip(tags, cards, strict=True)), branch, routes,
                       summary, bills, changes, branch_bills, stages)
        counts["upstream"] += 1
        counts["plates"] += len(raw["rows"])
        counts["checked_decisions"] += len(raw["rows"])*(len(tags)+len(BRANCHES))
        counts["cases_per_rule"] += len(routes)
    check(counts["upstream"] == (1440 if held else 80), "complete grid")
    for prefix, names in plan.items():
        document = load(prefix)
        check(document["routes"] == routes and document["upstream"] == counts["upstream"], "sample")
        for name in names:
            check(document["counts"][name] == summary[name], (name, "totals"))
            check(document["costs"][name]["all"] == bills[name], (name, "payments"))
    forks = load(branches+"_forks")
    check(stages == forks["upstream"], "decision moments")
    check(changes == forks["counts"], "branch effects")
    check(branch_bills == forks["relative_costs"], "branch payments")
    return dict(coverage=counts, primary={t: summary[t]["all"]["primary"] for t in tags},
                immediate_switches={k: v["all"]["cut_changed"] for k, v in changes.items()})


if __name__ == "__main__":
    import json
    print(json.dumps(inspect(), sort_keys=True, indent=2))
