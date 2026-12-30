"""Per-job costs and evidence for the preregistered whole-schedule test."""

from collections import Counter
from typing import NamedTuple

from rig import mask, require, waiting


class Bill(NamedTuple):
    total_old: int
    total_new: int
    worst_old: int
    worst_new: int
    late_old: int
    late_new: int
    faster: int
    slower: int
    saved: int
    lost: int
    startup: int
    first_saving: int
    remaining_saving: int


SIDES = ("press", "clamp", "cart", "chain")


def costs(job, route):
    trip = route + 3 * (job.finish == job.exit + route)
    clamp = job.exit + 8
    require(trip + job.exit < 56, "transport overlap")
    return job.finish, clamp, trip, clamp + trip


def limits(rig, route):
    return rig.r + rig.d + rig.w, 8 + rig.k, route, 8 + rig.k + route


def low(bits):
    return (bits & -bits).bit_length()-1 if bits else None


def flags(rig, old, new):
    """Encode event masks, retaining the terminal and unrepeated cases."""
    n = rig.count()
    require(len(old) == len(new) == n, "length")
    normal, actual = waiting(old), waiting(new)
    all_jobs = (1 << n)-1
    require(not (actual & ~normal), "introduced delay")
    require(not normal or normal == all_jobs ^ ((1 << low(normal))-1), "latch")
    changed = normal ^ actual
    opened = mask(r.release < 0 for r in old)
    need = normal & ~opened
    eligible = normal & opened
    protected = actual & need
    gained = changed & opened
    wrong = changed & need
    bracket = gained & (protected << 1) & (protected >> 1)
    appeared, future = set(), set()
    first, again = 0, 0
    for i, row in enumerate(old):
        if row.pattern not in appeared:
            first |= 1 << i
        appeared.add(row.pattern)
    for i in range(n-1, -1, -1):
        code = old[i].pattern
        if code in future:
            again |= 1 << i
        if gained & (1 << i):
            future.add(code)
    pending = mask(i*64+row.known > (n-1)*64 for i, row in enumerate(new))
    return dict(old=normal, actual=actual, opportunity=eligible, necessary=need,
                first_pattern=first, protected=protected, changed=changed,
                gain=gained, mistake=wrong, missed=eligible & actual,
                bracket=bracket, fresh_bracket=bracket & first, repeated=bracket & again,
                target=bracket & first & again, pending=pending)


def bill(old, new, f, route, threshold):
    """Group only equal physical pairs. No offsetting of losses against gains."""
    n = len(old)
    change = low(f["changed"])
    groups = {}
    for i, (a, b) in enumerate(zip(old, new, strict=True)):
        key = a.release, a.wait, b.wait
        if key not in groups:
            groups[key] = [0, costs(a, route), costs(b, route)]
        groups[key][0] |= 1 << i
    panels = []
    for side, limit in enumerate(threshold):
        total0 = total1 = worst0 = worst1 = late0 = late1 = faster = slower = 0
        saved = lost = startup = first = 0
        for bits, x, y in groups.values():
            a, b = x[side], y[side]
            count = bits.bit_count()
            total0 += a*count
            total1 += b*count
            worst0 = max(worst0, a)
            worst1 = max(worst1, b)
            late0 += count if a > limit else 0
            late1 += count if b > limit else 0
            startup += a * (bits & ~f["old"]).bit_count()
            if change is not None and bits & (1 << change):
                first = a-b
            if a > b:
                faster |= bits
                saved += (a-b)*count
            elif a < b:
                slower |= bits
                lost += (b-a)*count
        require(total0-total1 == saved-lost and (faster | slower) < 1 << n, "bill")
        panels.append(Bill(total0, total1, worst0, worst1, late0, late1, faster,
                           slower, saved, lost, startup, first, saved-lost-first))
    return panels


def outcome(rig, old, new, f, route):
    panels = bill(old, new, f, route, limits(rig, route))
    a, b, c, chain = panels
    require(a.faster == f["gain"] and a.slower == b.slower == f["mistake"], "local effects")
    slow = a.slower | b.slower | c.slower | chain.slower
    protected = f["protected"]
    end = 1 << (len(old)-1)
    any_good = bool(f["gain"])
    cts = dict(cases=1, jobs=len(old), engaged=int(bool(f["old"])),
               habit_proved=int(bool(protected)), no_opportunity=int(not f["opportunity"]),
               changed=int(bool(f["changed"])), wrong=int(bool(f["mistake"])),
               missed=int(bool(f["missed"])), gain=int(any_good), harmful=int(bool(slow)),
               gain_clean=int(any_good and not slow),
               clean_upstream_cart_loss=int(any_good and not a.slower and bool(c.slower)),
               slot=int(bool(f["bracket"])), fresh_slot=int(bool(f["fresh_bracket"])),
               recurrent_slot=int(bool(f["repeated"])), target=int(bool(f["target"])),
               primary=int(bool(f["target"]) and not slow),
               pending_after_last=int(bool(f["pending"])),
               changed_at_end=int(bool(end & f["changed"])),
               no_change=int(not f["changed"]))
    for name, bits in f.items():
        cts[name+"_jobs"] = bits.bit_count()
    return cts, panels


def costs_update(target, panels):
    for side, panel in zip(SIDES, panels, strict=True):
        record = target[side]
        for key, number in zip(Bill._fields, panel, strict=True):
            record[key] += number.bit_count() if key in ("faster", "slower") else number
        record["cases_slower"] += bool(panel.slower)
        record["cases_worse_tail"] += panel.worst_new > panel.worst_old
        record["cases_extra_late"] += panel.late_new > panel.late_old
        record["net"] += panel.total_old - panel.total_new


def fresh_costs():
    return {name: Counter() for name in SIDES}
