"""Check each decision using raw five-row histories and equality witnesses."""

from functools import cache

from audit_cart import SUBSETS, UNIT, coincide, evidence, survivors
from crosscheck import check, same


EVERY = (1 << 100) - 1
ACTIVE = ("quiet", "once", "echo", "older", "brake")
MODES = ACTIVE + ("wide", "link")
NAMES = MODES + ("keep", "now", "oracle")


def at(rows, j):
    return tuple(rows[j - d][0] for d in range(5))


@cache
def viable(entries):
    return survivors(tuple(entries), EVERY)


@cache
def decode(entries, x):
    live = viable(entries)
    good, bad = evidence(x, entries)
    ready = len({label for _, label in entries}) == 2
    remains = 0
    agreement = 0
    for j in range(4):
        consider = live & (UNIT << (25 * j))
        if consider:
            remains += 2**j
            if ready and not (consider & ~good):
                agreement += 2**j
        check(not (consider & good & bad), "live comparison contradicted")
    return remains, agreement


def choose(entries, x, mode="quiet"):
    all_live, all_quick = decode(entries, x)
    if mode in ("link", "wide"):
        mask = all_live & (7 if mode == "link" else 15)
        return mask, int(not mask or mask & all_quick != mask)
    first = all_live & -all_live
    return first.bit_length(), int(not (first & all_quick))


def duplicate(old, new):
    check(old <= new, "forgotten observation")
    return all(evidence(x, old)[int(not fast)] == EVERY for x, fast in new - old)


def physical(meta):
    s = sum(1 << int(k) for k in meta["wire"])
    return 1 << (25 * (meta["lag"] - 1) + SUBSETS.index(tuple(sorted((s, 15 - s)))))


def replay(idx, meta, mode, rows, wanted, edits):
    width = len(meta["tempo"])
    archive = plain = without_first = frozenset()
    best = None
    habit = spent = False
    levels = []
    state = []
    real = physical(meta)
    for j, (x, w, d) in enumerate(rows):
        if j in (12 + 4 * width, 12 + 5 * width):
            state.append((archive, (best, habit, spent, at(rows, j - 1)[:
                          5 if mode == "older" else 4])))
        if not habit:
            answer, step = 0, 0
        elif mode == "brake" and spent:
            answer, step = 1, 0
        else:
            key = at(rows, j)
            step, answer = choose(archive, key, mode)
            if mode == "echo" and j >= len(rows) - 5:
                no_depth, omit = choose(without_first, key)
                prev_depth, mute = choose(plain, key)
                same(next(edits), dict(id=idx, pos=j + 5 - len(rows), depth=step, wait=answer,
                                       omit_depth=no_depth, omit=omit, mute_depth=prev_depth,
                                       mute=mute), "omission")
        check(w == answer, ("scope vote", idx, mode, j))
        if j >= 12:
            levels.append(step)
        severe = best is not None and d >= best + 2 and not w
        if habit:
            check((w < wanted[j]) == severe, ("receipt does not match error", idx, j))
            if w:
                event = (at(rows, j), d == best)
                archive = archive | {event}
                plain = plain | {event}
                without_first = without_first | {event}
            elif severe:
                if mode == "echo":
                    event = (at(rows, j), False)
                    archive = archive | {event}
                    if spent:
                        without_first = without_first | {event}
                if mode in ("older", "once") and not spent:
                    archive = archive | {(at(rows, j - int(mode == "older")), False)}
                if mode in ("older", "once", "brake", "echo"):
                    spent = True
            if mode in ("quiet", "once", "echo", "wide"):
                check(viable(archive) & real, "real delay outside surviving comparisons")
            if mode == "echo" and severe:
                check(step < meta["lag"], ("false at real lag", idx, j))
                check(not (viable(archive) & ((1 << (25 * step)) - 1)), "not eliminated")
        habit |= severe
        best = min(best, d) if best is not None else d

    before, after = state
    # Echo never consults the spent flag. It is only for rereading the first reply.
    fields = lambda t: t[:2] + t[3:] if mode == "echo" else t
    proven = fields(before[1]) == fields(after[1]) and duplicate(before[0], after[0])
    if proven:
        check(rows[-2 * width:-width] == rows[-width:], "repeated state")
    return levels, int(proven)


def payments(rows, j):
    x, w, elapsed = rows[j]
    return w + elapsed, int(not w and elapsed > 3)


def outcome(meta, mode, records, goals, depth, proven):
    quiet = records["quiet"]
    path = records[mode]
    n = len(path)
    width = len(meta["tempo"])
    actions = [r[1] for r in path]
    control = [r[1] for r in quiet]
    original = [i for i in range(12, n) if not control[i] and goals[i]]
    errors = [i for i in range(12, n) if actions[i] < goals[i]]
    k = original[0] if original else None
    check(mode not in ("wide", "echo") or len(errors) <= (0 if mode == "wide" else meta["lag"] - 1),
          "excess cost")
    if mode in ACTIVE:
        stop = n if k is None else k + 1
        check(path[:stop] == quiet[:stop], "mismatched initial trajectory")
    stats = dict(cases=1, at_risk=0, mistakes=len(errors),
                 missed=sum(actions[i] > goals[i] for i in range(12, n)),
                 changed=sum(x != y for x, y in zip(depth, depth[1:])),
                 hits=sum(actions[i] == goals[i] == 0 for i in range(12, n)),
                 first_cost_p=0, first_cost_f=0, remaining=0, censored=0, future_bad=0,
                 repeats=0, fixed=0, later_single=0, quiet_again=0, joint=0, clean=0,
                 future_p=0, future_f=0, proved=proven,
                 recurring=int(proven and any(i >= n - width for i in errors)),
                 same_end_diff=int(actions[-5:] == control[-5:] and len(errors) != len(original)))
    if k is None or mode not in ACTIVE:
        return stats, k, errors
    others = {j for j in original[1:] if j % width == k % width and at(quiet, j) == at(quiet, k)}
    changed = any(actions[j] for j in others)
    local = any(actions[j - 1:j + 2] == [1, 0, 1] and goals[j] == 0 for j in range(k + 2, n - 1))
    joint = changed and local and errors == [k]
    prices = [0, 0]
    clean = True
    for j in range(k + 1, n):
        # The fast gap in these calendars always spans at least four
        # ticks. In a tie F's completion follows P's by two ticks
        # under both choices. Neither party can add a collector delay.
        q, qp = payments(quiet, j)
        a, p = payments(path, j)
        prices[0] += qp - p
        prices[1] += q - a
        clean &= q >= a and qp >= p
    stats.update(at_risk=1, first_cost_p=1, first_cost_f=1, remaining=n - k - 1,
                 censored=int(k == n - 1), future_bad=len(errors) - 1,
                 repeats=len(others), fixed=int(changed), later_single=int(local),
                 quiet_again=int(bool(others)), joint=int(joint), clean=int(joint and clean),
                 future_p=prices[0], future_f=prices[1])
    return stats, k, errors
