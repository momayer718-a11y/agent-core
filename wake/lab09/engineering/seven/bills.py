"""Event-level and one-intervention accounting, including the outside job."""

from collections import Counter
from functools import lru_cache

from interleave import ALL, WARM, service


# Code 2*s + j records first downstream start relative to this delivery
# (s) and whether the upstream exits coincided (j).
def codes(gaps, clashes, tail):
    entries = []
    bit = 1 << len(gaps)
    for gap in gaps:
        bit >>= 1
        j = int(bool(clashes & bit))
        first = max(1 + j, tail - gap)
        entries.append(2 * first + j)
        tail = first + 6
    return tuple(entries)


@lru_cache(None)
def charge(code):
    s, jam = divmod(code, 2)
    if jam:
        return 4, 3, s + 6, s + 4, s
    return 1, 1, s + 4, s + 2, s + 4


def initial():
    b = (0,) * len(WARM)
    changed = service(WARM, (0, 1, 1, 1, 1), b)
    kept = service(WARM, b, b)
    return {"learn": changed, "always_left": kept}


def initial_tail():
    warm = initial()["learn"]
    return warm[-1]["end"] - warm[-1]["t"]


def amounts(freq):
    """Separate each participant, local times, tails, deadlines and signs."""
    result = {}
    for i, name in enumerate(("local_A", "local_B", "A", "B", "C")):
        sums = Counter()
        for (base, chosen), count in freq.items():
            v = charge(chosen)[i]
            old = charge(base)[i]
            sums["items"] += count
            sums["total"] += count * v
            sums["delta"] += count * (v - old)
            sums["max"] = max(sums["max"], v)
            sums["over6"] += count * (v > 6)
            sums["faster" if old > v else "slower" if old < v else "equal"] += count
        result[name] = {k: sums[k] for k in (
            "items", "total", "delta", "max", "over6", "faster", "equal", "slower")}
    return result


def marginal(gaps, entries, tail, i):
    """Put a successful deviation back on its old exit for one job only.

    At that job the first start shifts by zero or one. A one-tick delay
    propagates until a downstream idle interval absorbs it. Return the shift
    and number of later triples shifted. This is a controlled replay.
    """
    prev = tail if not i else entries[i - 1] // 2 + 6
    if entries[i] % 2:
        raise ValueError("an application must have avoided a collision")
    delta = max(prev - gaps[i], 2) - entries[i] // 2
    n = 0
    if delta:
        for k in range(i + 1, len(entries)):
            if entries[k - 1] // 2 + 6 - gaps[k] < 1 + entries[k] % 2:
                break
            n += 1
    return delta, n


def one_job(freq):
    """Each delta is actual minus reverting only this application."""
    result = []
    for (shift, n), times in sorted(freq.items()):
        result.append(dict(cases=times, shift=shift, later_triples=n,
                           local_A=-3, local_B=-2, A=-2-shift,
                           B=-2-shift, C=4-shift,
                           later_each_person=-n))
    return result


class Accounts:
    def __init__(self):
        self.pairs = {k: Counter() for k in ALL}
        self.drain = {k: Counter() for k in ALL}
        self.phase = {k: Counter() for k in
                      ("first_need", "use", "miss_again", "wrong_use", "old")}
        self.single = Counter()
        self.worst = None
        self.rows = 0
        self.tail = initial_tail()

    def add(self, gaps, needs, actions, *, tail=None, key=None):
        """Bit 1 in actions means a departure. A jam is needs XOR action."""
        self.rows += 1
        if tail is None:
            tail = self.tail
        ledgers = {0: codes(gaps, needs, tail)}
        base = ledgers[0]
        end = sum(gaps)
        for name, act in zip(ALL, actions, strict=True):
            if act not in ledgers:
                ledgers[act] = codes(gaps, needs ^ act, tail)
            values = ledgers[act]
            self.pairs[name].update(zip(base, values))
            self.drain[name][end + values[-1] // 2 + 6] += 1
        selected = actions[-2]
        used = ledgers[selected]
        first = len(gaps) - needs.bit_length()
        bits = needs | selected
        for i, (u, v) in enumerate(zip(base, used)):
            bit = 1 << (len(gaps) - 1 - i)
            if not bits & bit:
                group = "old"
            elif not needs & bit:
                group = "wrong_use"
            elif i == first:
                group = "first_need"
            elif selected & bit:
                group = "use"
            else:
                group = "miss_again"
            self.phase[group][u, v] += 1
            if needs & selected & bit:
                change = marginal(gaps, used, tail, i)
                self.single[change] += 1
                shift, n = change
                if self.worst is None or n > self.worst["later_triples"]:
                    self.worst = dict(key=key, item=i+1, shift=shift, later_triples=n)

    def report(self):
        result = dict(worlds=self.rows,
                      vs_keep={k: amounts(v) for k, v in self.pairs.items()},
                      phase={k: amounts(v) for k, v in self.phase.items()},
                      drain={}, single=one_job(self.single), longest=self.worst)
        for name, d in self.drain.items():
            result["drain"][name] = dict(total=sum(t * n for t, n in d.items()),
                                         latest=max(d), earliest=min(d))
        return result
