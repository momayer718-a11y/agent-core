"""A closed local blackboard. Claims are offers, never evidence of delivery."""

from dataclasses import dataclass
from functools import cache
from random import Random

MODES = ("fixed", "one", "round", "cut", "priced", "full")
SCENARIOS = ("stable", "shift", "crowd", "gap")


@dataclass(frozen=True)
class Plan:
    jobs: tuple[int, ...]  # index = worker, -1 means unmatched
    queries: int
    rounds: int
    offers: int

    @property
    def covered(self):
        return sum(v >= 0 for v in self.jobs)


def solve(rows):
    """Maximum cardinality, then minimum disclosed cost, then deterministic tie."""
    n = len(rows)

    @cache
    def best(i, taken):
        if i == n:
            return (0, 0, ())
        options = []
        for job, cost in [(-1, 0), *rows[i].items()]:
            bit = 0 if job < 0 else 1 << job
            if not bit & taken:
                neg, price, alloc = best(i + 1, taken | bit)
                options.append((neg - int(job >= 0), price + cost, (job,) + alloc))
        return min(options)

    return best(0, 0)[2]


def alternating(rows, jobs):
    """Reachability from unmatched workers in the known graph."""
    workers = {w for w, j in enumerate(jobs) if j < 0}
    while True:
        goals = {g for w in workers for g in rows[w]}
        extra = {w for w, g in enumerate(jobs) if g in goals} - workers
        if not extra:
            return workers, goals
        workers.update(extra)


def propose(private, exclude):
    """Local demand oracle. The coordinator receives one concrete route or none."""
    return min(
        (j for j in private if j not in exclude),
        key=lambda j: (private[j], j),
        default=None,
    )


def dual(known, jobs):
    """Solve v[j] - v[k] <= c[w,j] - c[w,k] where k is w's current job."""
    prices = [0] * len(jobs)
    for _ in jobs:
        changed = False
        for w, row in enumerate(known):
            k = jobs[w]
            for j, amount in row.items():
                estimate = prices[k] + amount - row[k]
                if estimate < prices[j]:
                    prices[j] = estimate
                    changed = True
        if not changed:
            return prices
    raise ValueError("improving cycle in disclosed solution")


def improve(row, job, prices):
    """Private pricing oracle. Never expose the complete row to the coordinator."""
    best = min(row, key=lambda j: (row[j] - prices[j], j))
    return best if row[best] - prices[best] < row[job] - prices[job] else None


def allocate(rows, mode):
    n = len(rows)
    if not n or any(
        type(k) is not int or not 0 <= k < n or type(c) is not int or c < 0
        for row in rows
        for k, c in row.items()
    ):
        raise ValueError("invalid finite route table")
    if mode not in MODES:
        raise ValueError(mode)
    if mode == "fixed":
        return Plan(
            tuple(i if i in row else -1 for i, row in enumerate(rows)),
            n,
            1,
            sum(i in row for i, row in enumerate(rows)),
        )
    if mode == "full":
        return Plan(solve(rows), n, 1, sum(map(len, rows)))
    known = [{} for _ in rows]
    jobs = (-1,) * n
    exhausted = set()
    queries = rounds = offers = 0
    while -1 in jobs:
        if mode in ("cut", "priced"):
            ask, exclude = alternating(known, jobs)
        else:
            ask, exclude = set(range(n)), set()
        ask = ask - exhausted
        if not ask:
            break
        rounds += 1
        before = offers
        for w in sorted(ask):
            queries += 1
            job = propose(rows[w], exclude | set(known[w]))
            if job is None:
                if mode == "round":
                    exhausted.add(w)
                continue
            known[w][job] = rows[w][job]
            offers += 1
        if offers == before:
            break
        jobs = solve(known)
        if mode == "one":
            break
    if mode == "priced" and -1 not in jobs:
        while True:
            prices = dual(known, jobs)
            queries += n
            rounds += 1
            before = offers
            for w, row in enumerate(rows):
                j = improve(row, jobs[w], prices)
                if j is not None:
                    if j in known[w]:
                        raise AssertionError("dual infeasible")
                    known[w][j] = row[j]
                    offers += 1
            if before == offers:
                break
            jobs = solve(known)
    return Plan(jobs, queries, rounds, offers)


def accept(rows, plan, expected_revision, receipts):
    """Trusted verifier checks the final assignment, independently of bidding."""
    n = len(rows)
    return (
        n > 0
        and len(plan.jobs) == n
        and set(plan.jobs) == set(range(n))
        and len(receipts) == n
        and all(
            j in rows[w] and receipts[w] == (expected_revision, w, j)
            for w, j in enumerate(plan.jobs)
        )
    )


def fixture(scenario, seed, n=6):
    rng = Random(seed)
    rows = []
    for w in range(n):
        if scenario == "crowd":
            row = {j: j + 1 for j in range(n)}
        else:
            row = {j: rng.randint(2, 30) for j in range(n) if rng.random() < 0.62}
            if scenario == "stable":
                row[w] = 1
            if scenario == "gap":
                row.pop(n - 1, None)
        rows.append(row)
    return rows


def cost(rows, plan):
    return sum(rows[w][j] for w, j in enumerate(plan.jobs) if j != -1)


def study(samples=128, n=6):
    result = {}
    for scenario in SCENARIOS:
        totals = {
            k: {
                "complete": 0,
                "covered": 0,
                "paid": 0,
                "queries": 0,
                "offers": 0,
                "rounds": 0,
                "gap": 0,
            }
            for k in MODES
        }
        for seed in range(718, 718 + samples):
            rows = fixture(scenario, seed, n)
            full = allocate(rows, "full")
            for mode in MODES:
                plan = allocate(rows, mode)
                if mode in ("cut", "round", "priced") and plan.covered != full.covered:
                    raise AssertionError("coverage drift")
                if (
                    mode == "priced"
                    and plan.covered == n
                    and cost(rows, plan) != cost(rows, full)
                ):
                    raise AssertionError("optimality drift")
                proofs = [(seed, w, j) for w, j in enumerate(plan.jobs)]
                s = totals[mode]
                s["complete"] += int(accept(rows, plan, seed, proofs))
                s["paid"] += cost(rows, plan)
                s["covered"] += plan.covered
                s["offers"] += plan.offers
                s["rounds"] += plan.rounds
                s["queries"] += plan.queries
                if plan.covered == full.covered:
                    s["gap"] += cost(rows, plan) - cost(rows, full)
        result[scenario] = totals
    return result


if __name__ == "__main__":
    import json

    print(json.dumps(study(), indent=2, sort_keys=True))
