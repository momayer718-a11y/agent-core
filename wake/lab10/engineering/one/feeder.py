"""Generate public synthetic schedules and observations. No state outside memory."""

from collections import defaultdict
from csv import DictWriter
from io import StringIO
from itertools import product
from math import prod

from signals import suggest

NAMES = "ABCD"
WIRES = tuple("".join(name for i, name in enumerate(NAMES) if mask & (1 << i))
              for mask in range(1, 16))


def operate(periods, capacity):
    """No routing argument. Record through the last tick before state recurrence."""
    remaining = (0, 0, 0, 0)
    cursor = 0
    previous = ""
    seen = {}
    releases = []
    blocked = 0
    while (state := (remaining, cursor, previous)) not in seen:
        if len(seen) >= 64 * prod(periods):
            raise ValueError(("state bound", periods, capacity))
        seen[state] = len(releases)
        ready = [(cursor + i) % 4 for i in range(4) if not remaining[(cursor + i) % 4]]
        served = ready[:capacity]
        blocked += len(ready) - len(served)
        if served:
            cursor = (served[-1] + 1) % 4
        previous = "".join(NAMES[i] for i in sorted(served))
        releases.append(previous)
        remaining = tuple(periods[i] - 1 if i in served else max(0, ticks - 1)
                          for i, ticks in enumerate(remaining))
    start = seen[state]
    if set("".join(releases[start:])) != set(NAMES):
        raise ValueError(("no cyclic service", periods, capacity))
    return releases, start, blocked


def arrive(releases, wired, delay):
    """A unit of weight per connected discharge. No removal from the tray."""
    pending = weight = 0
    changes = []
    for batch in releases:
        load = sum(name in wired for name in batch)
        old = weight
        if delay:
            weight += pending
            pending = load
        else:
            weight += load
        changes.append(weight > old)
    if weight + pending != sum("".join(releases).count(name) for name in wired):
        raise ValueError("unbalanced delivery")
    return tuple(changes)


def observe(rows):
    """This observer receives only the public trace schema."""
    candidates = suggest(rows)
    def ids(keep):
        return "".join(c["resource"] for c in candidates if keep(c)) or "-"
    return (ids(lambda c: True),
            ids(lambda c: c["rise"] and not c["fall"] and not c["mixed"]),
            ids(lambda c: c["rise"]), ids(lambda c: c["fall"]), ids(lambda c: c["mixed"]))


def replay(releases):
    """Model-dependent retrospective bound using original tick order."""
    fits = defaultdict(set)
    for delay in (0, 1):
        for trial in WIRES:
            signature = tuple(False if t < delay else bool(set(releases[t - delay]) & set(trial))
                              for t in range(len(releases)))
            fits[delay, signature].add(trial)
    return fits


def bounds(family):
    must = "".join(x for x in NAMES if family and all(x in t for t in family))
    may = "".join(x for x in NAMES if any(x in t for t in family))
    return len(family), must or "-", may or "-"


def schedule_row(periods, q, releases, start, blocked):
    return ("".join(map(str, periods)), q, start, len(releases) - start, len(releases),
            releases.count(""), blocked, *("".join(releases).count(x) for x in NAMES),
            "|".join(batch or "-" for batch in releases))


def world_rows(periods, q, releases):
    fits = replay(releases)
    for delay in (0, 1):
        for wired in sorted(WIRES):
            changes = arrive(releases, wired, delay)
            rows = [{"run": str(t), "reads": list(batch), "changed": ["tray"] if change else []}
                    for t, (batch, change) in enumerate(zip(releases, changes, strict=True))]
            complete = observe(rows)
            busy = observe([row for row in rows if row["reads"]])
            now, later = fits[0, changes], fits[1, changes]
            if wired not in fits[delay, changes]:
                raise ValueError("true wiring did not replay")
            yield ("".join(map(str, periods)), q, delay, wired,
                   "".join("x" if c else "." for c in changes), *complete, *busy,
                   "|".join(sorted(now)) or "-", "|".join(sorted(later)) or "-",
                   *bounds(now), *bounds(now | later))


SCHEDULE = "periods q start cycle ticks idle blocked A B C D release".split()
WORLD = ("periods q lag wired change co strict rise fall mixed "
         "busy_co busy_strict busy_rise busy_fall busy_mixed "
         "now later now_count now_must now_may both_count both_must both_may").split()


def table(columns, records):
    out = StringIO()
    writer = DictWriter(out, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for row in records:
        writer.writerow(dict(zip(columns, row, strict=True)))
    return out.getvalue().encode("ascii")


def build():
    """Recompute the tables in memory, with a separate file per capacity."""
    files = {}
    schedules = []
    for q in range(1, 5):
        worlds = []
        for periods in product(range(2, 7), repeat=4):
            releases, start, blocked = operate(periods, q)
            schedules.append(schedule_row(periods, q, releases, start, blocked))
            worlds.extend(world_rows(periods, q, releases))
        if len(worlds) != 18750:
            raise ValueError("incomplete world grid")
        files[f"worlds{q}.csv"] = table(WORLD, worlds)
    files["schedules.csv"] = table(SCHEDULE, schedules)
    return files
