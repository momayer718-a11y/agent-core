"""Deterministic offline fork / review / repair simulator. One unit per action."""

from collections import deque
from dataclasses import dataclass
from math import ceil
from random import Random
from statistics import mean


@dataclass(frozen=True)
class Job:
    arrival: int
    width: int
    fault: int = 0  # first version only, 1-based child that discovers an invalidation
    delay: int = 0  # external wait after fork


@dataclass(frozen=True)
class Policy:
    limit: int
    returns: int = 0
    debt: int = 0
    fence: bool = False
    rotate: bool = False


POLICIES = {
    "fifo": Policy(10000),
    "window": Policy(8),
    "return": Policy(8, 2),
    "fence": Policy(8, 2, fence=True),
    "borrow": Policy(8, 2, 24, True),
    "rotate": Policy(8, 2, 24, True, True),
}


def generate(scene, seed=718, count=96):
    rng = Random(seed)
    jobs = []
    for i in range(count):
        if scene == "burst":
            jobs.append(
                Job(
                    i // 8,
                    rng.choice((8, 16, 24)),
                    rng.randint(1, 4) if rng.random() < 0.6 else 0,
                )
            )
        elif scene == "sparse":
            jobs.append(Job(i * 8, rng.choice((1, 2, 4)), 0))
        elif scene == "blocked":
            jobs.append(Job(i // 8, 2, 0, 72 if i < 8 else 0))
        elif scene == "mostly_small":
            jobs.append(Job(i // 8, 64 if i < 8 else 1))
        else:
            raise ValueError(scene)
    return jobs


def p95(values):
    return sorted(values)[ceil(0.95 * len(values)) - 1] if values else 0


def simulate(jobs, policy, workers=8, horizon=120):
    """Admit a window of roots. Sleeping roots may borrow bounded debt.

    Returning work gets a guaranteed minimum, then FIFO wins any unused
    capacity. All dispatches in a tick are simultaneous. No scheduler sees
    private faults before the corresponding child actually runs.
    """
    jobs = tuple(jobs)
    if (
        not jobs
        or workers < 1
        or policy.limit < 1
        or not 0 <= policy.returns < workers
        or policy.debt < 0
    ):
        raise ValueError("invalid experiment")
    if any(
        j.width < 1 or j.arrival < 0 or not 0 <= j.fault <= j.width or j.delay < 0
        for j in jobs
    ):
        raise ValueError("invalid workload")
    incoming = deque(sorted(range(len(jobs)), key=lambda i: jobs[i].arrival))
    active = set()
    sleeping = {}
    ready = deque()
    back = deque()
    elapsed = {}
    repairs = []
    invalidated = set()
    repaired = set()
    invalidated_at = {}
    tick = ops = discarded = avoidable = peak = peak_sleep = 0
    safe_bound = 1 + sum(j.arrival + j.delay + 2 * j.width + 3 for j in jobs)
    while len(elapsed) < len(jobs):
        if tick > safe_bound:
            raise RuntimeError("no progress")
        for i, t in list(sleeping.items()):
            if t <= tick:
                del sleeping[i]
                ready.append((tick, i, "scan", 0))
        bound = policy.limit + min(policy.debt, len(sleeping))
        while incoming and jobs[incoming[0]].arrival <= tick and len(active) < bound:
            i = incoming.popleft()
            active.add(i)
            ready.append((tick, i, "fork", 0))
        peak = max(peak, len(active))
        peak_sleep = max(peak_sleep, len(sleeping))
        # scan tasks are generated lazily, a single cursor represents all
        # remaining siblings. FIFO keeps the original fan-out position.
        batch = [back.popleft() for _ in range(min(policy.returns, len(back)))]
        while len(batch) < workers and (ready or back):
            if back and (not ready or back[0][0] <= ready[0][0]):
                batch.append(back.popleft())
            else:
                task = ready.popleft()
                batch.append(task)
                at, i, kind, k = task
                if kind == "scan" and k + 1 < jobs[i].width:
                    if policy.rotate:
                        ready.append((tick, i, kind, k + 1))
                    else:
                        ready.appendleft((at, i, kind, k + 1))
        ops += len(batch)
        for at, i, kind, k in batch:
            j = jobs[i]
            if kind == "fork":
                sleeping[i] = tick + 1 + j.delay
            elif kind == "repair":
                repairs.append(tick + 1 - at)
                # Original work is made stale at the end of this tick.
            elif kind == "finish":
                elapsed[i] = tick + 1
                active.remove(i)
            else:
                if i in invalidated and i not in repaired:
                    avoidable += int(invalidated_at[i] < tick)
                if k + 1 == j.fault and i not in invalidated:
                    invalidated.add(i)
                    invalidated_at[i] = tick
                    back.append((tick + 1, i, "repair", 0))
                if i in invalidated and i not in repaired:
                    discarded += int(k + 1 > j.fault)
                elif k + 1 == j.width:
                    back.append((tick + 1, i, "finish", 0))
        for _, i, kind, _ in batch:
            if kind == "repair":
                repaired.add(i)
                ready = deque(t for t in ready if t[1] != i)
                ready.append((tick + 1, i, "scan", 0))
        if policy.fence:
            ready = deque(
                t for t in ready if t[1] not in invalidated or t[1] in repaired
            )
        tick += 1
    latency = [t - jobs[i].arrival for i, t in elapsed.items()]
    useful = sum(j.width + 2 + j.fault + int(j.fault > 0) for j in jobs)
    if ops != useful + discarded or len(repairs) != sum(j.fault > 0 for j in jobs):
        raise AssertionError("lost or duplicated work")
    return {
        "done": sum(t <= horizon for t in elapsed.values()),
        "p95": p95(latency),
        "mean": mean(latency),
        "repair_p95": p95(repairs),
        "ticks": tick,
        "ops": ops,
        "discarded": discarded,
        "avoidable": avoidable,
        "peak": peak,
        "peak_sleep": peak_sleep,
    }


def tree(order, roots=8, workers=8, depth=7):
    """Execute an exact binary fork/join forest, one unit per turn.

    A parent waiting for both children either pins a worker or saves a
    continuation. FIFO and LIFO differ only in which ready turn runs next.
    """
    if (
        order not in ("pin", "fifo", "lifo")
        or roots < 1
        or workers < 1
        or not 0 <= depth <= 12
    ):
        raise ValueError("invalid forest")
    ready = deque((r, (), False) for r in range(roots))
    waiting = {}
    peak = first = done = turns = ticks = 0
    while ready:
        available = workers - len(waiting) if order == "pin" else workers
        if available == 0:
            break
        take = ready.pop if order == "lifo" else ready.popleft
        batch = [take() for _ in range(min(available, len(ready)))]
        ticks += 1
        turns += len(batch)
        for root, path, resume in batch:
            if len(path) < depth and not resume:
                waiting[root, path] = 2
                ready.extend((root, (*path, bit), False) for bit in (0, 1))
            elif path:
                parent = root, path[:-1]
                waiting[parent] -= 1
                if not waiting[parent]:
                    del waiting[parent]
                    ready.append((*parent, True))
            else:
                done += 1
                first = first or ticks
        peak = max(peak, len(waiting))
    return {
        "finished": done,
        "peak_waiting": peak,
        "first": first or None,
        "ticks": ticks,
        "turns": turns,
        "blocked": bool(ready),
    }


def study():
    out = {}
    for scene in ("burst", "sparse", "blocked", "mostly_small"):
        for name, policy in POLICIES.items():
            samples = [
                simulate(generate(scene, seed), policy)
                for seed in (7, 42, 718, 2026, 31415)
            ]
            out[scene + "/" + name] = {
                k: round(mean(s[k] for s in samples), 2) for k in samples[0]
            }
    for limit in (8, 16):
        out[f"short_cut/{limit}"] = simulate(
            generate("mostly_small"), Policy(limit, 2, 24, True, True), horizon=50
        )
    for order in ("pin", "fifo", "lifo"):
        out[f"tree/{order}"] = tree(order)
    return out


if __name__ == "__main__":
    import json

    print(json.dumps(study(), indent=2, sort_keys=True))
