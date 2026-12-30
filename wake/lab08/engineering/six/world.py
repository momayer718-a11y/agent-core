"""Ordinary submissions, unit services and a shared or separate notice board."""

from typing import NamedTuple


def require(value, msg):
    if not value:
        raise ArithmeticError(msg)


class Job(NamedTuple):
    arrive: int
    wait: int
    send: int
    done: int
    known: int


def serve(times, waits, first, shared):
    a, b = (t + w for t, w in zip(times, waits, strict=True))
    if a == b:
        end = (a + 2 + first, b + 3 - first)
    else:
        end = a + 1, b + 1
    jobs = []
    for t, w, s, d in zip(times, waits, (a, b), end, strict=True):
        # A posting can be blocked only by a later submission, for one tick.
        jobs.append(Job(t, w, s, d, d + int(shared and d in (a, b))))
    return tuple(jobs)


def run(arrivals, first, shared, factory, modify=None, force=None):
    """Invoke identical readers with local intervals, never a wall clock.

    modify and force are scoring controls. An edit changes a remembered
    interval after the job is over and does not change the physical log.
    """
    readers = [factory(), factory()]
    ledger = [[], []]
    for j, times in enumerate(arrivals):
        waits = []
        for s, now in enumerate(times):
            old = ledger[s]
            if old:
                job = old[-1]
                require(job.known <= now and job.arrive < now, "receipt unavailable")
                delay = job.known - job.send
                if modify is not None:
                    delay = modify(j - 1, s, delay)
                readers[s].receive(job.wait, job.done - job.send, delay)
            gap = now - old[-1].arrive if old else None
            wait = readers[s].choose(gap)
            if force is not None:
                wait = force(j, s, wait, old)
            require(type(wait) is int and wait in (0, 1) and (j or not wait), "bad choice")
            waits.append(wait)
        row = serve(times, waits, first, shared)
        require(row[0].done != row[1].done, "capacity")
        require(not j or min(times) >= max(side[-1].known for side in ledger), "overlap")
        for group, task in zip(ledger, row, strict=True):
            group.append(task)
    return tuple(tuple(side) for side in ledger)


def interval(task):
    return task.done - task.arrive


def receipt(task):
    return task.known - task.done


def summary(row):
    spans = list(map(interval, row))
    return (sum(spans), max(spans), sum(t > 2 for t in spans),
            sum(j.wait for j in row), sum(j.done - j.send - 1 for j in row),
            sum(map(receipt, row)), max(map(receipt, row)))


def compare(trial, baseline):
    """Savings by side, slower job masks and endpoint classifications."""
    savings, damaged, masks = [], [], []
    for current, original in zip(trial, baseline, strict=True):
        before = summary(original)
        after = summary(current)
        savings.append(before[0] - after[0])
        damaged.append(any(a > b for a, b in zip(after[:3], before[:3])))
        mask = 0
        for j, (x, y) in enumerate(zip(current, original, strict=True)):
            require(x.arrive == y.arrive, "arrivals changed")
            mask += int(x.done > y.done) << j
        masks.append(format(mask, "x"))
    return (*savings, *masks, int(any(damaged)), int(not any(damaged) and max(savings) > 0),
            int(not any(damaged) and min(savings) > 0), int(masks == ["0", "0"]))


def encode(log):
    return "/".join("".join(f"{x.wait}{x.done - x.send - 1}{receipt(x)}" for x in pair)
                    for pair in zip(*log, strict=True))


def clock(times):
    return "/".join(f"{x}.{y}" for x, y in times)


def first_stop(side, start):
    return next((j for j in range(start, len(side)) if side[j].wait == 0), "")


def visible(row):
    """At a decision the earlier job has been received in full."""
    return tuple((j.arrive - row[0].arrive, j.wait, j.done - j.send, j.known - j.send)
                 for j in row)


def first_difference(a, b):
    """First decision where the two local records differ, including arrivals."""
    require(len(a) == len(b), "unequal horizons")
    for j in range(len(a)):
        if (a[j].arrive - a[0].arrive != b[j].arrive - b[0].arrive or
                (j and visible(a[j - 1:j]) != visible(b[j - 1:j]))):
            return j
    return ""
