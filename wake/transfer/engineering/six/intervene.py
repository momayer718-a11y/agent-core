"""Record the downstream actions, then intervene at one boundary at a time."""

from crossings import START, STOP, TIME, WAIT, crossing, jobs


EXTRA = "FPJUV"


def one_round(row, a, active, baseline, cut):
    # incoming is the arrival time of the in-transit job at the current gate.
    incoming = row[0] + 1 + (a >> 1) + 2*(a & 1)
    state = a
    next_active = []
    for lane in range(3):
        if lane == cut:
            source = (0, 2, 3)[lane]
            incoming = row[source] + TIME[baseline][source] - 1
        incoming, letter = crossing(row[lane+2], incoming, active[lane])
        next_active.append(letter % 2)
        state = 4*state + letter
    return state, next_active


def interventions(orders, keep, local):
    """F locks waits, P allows just the first release, J/U/V replace incoming times."""
    if keep == local:
        return {arm: keep for arm in EXTRA}
    first = next(n for n in range(START, STOP) if WAIT[local[n]][0] != WAIT[keep[n]][0])
    result = {}
    for arm, cut in zip(EXTRA, (-1, -1, 0, 1, 2), strict=True):
        record = bytearray(keep[:first])
        active = WAIT[keep[first]][2:]
        for n in range(first, STOP):
            if arm == "F":
                active = WAIT[keep[n]][2:]
            a = (keep[n] if arm == "P" and n != first else local[n]) >> 6
            state, active = one_round(orders[n], a, active, keep[n], cut)
            record.append(state)
            if cut >= 0:
                mask = (1 << (6-2*cut)) - 1
                if state != ((local[n] & ~mask) | (keep[n] & mask)):
                    raise ValueError("cut did not block exactly the expected suffix")
        result[arm] = bytes(record)
    return result


def signals(orders, keep, local, h):
    """A's past as of the next decision and an intentionally stronger audit view."""
    keep_rows = list(jobs(orders, keep))
    ask = orders[h+1][0]
    personal = []
    for entry in keep_rows[:h+1]:
        at, wait, send, done, known = entry[0]
        if known > ask:
            raise ValueError("unavailable receipt")
        personal.append([ask-at, wait, send-at, done-at, known-at])
    complete = [k[0]+k[1]+l[0]+l[1] for k, l in zip(keep_rows, jobs(orders, local))]
    return personal, complete


def change_summary(lk, fk, pk):
    from measure import gain, harm, total

    l, f, p = total(lk), total(fk), total(pk)
    c, d, e = (x.total for x in lk[2:])
    return dict(n=1, live_up=l > 0, fixed_up=f > 0, both_up=l > 0 and f > 0,
                live_only=l > 0 and f <= 0, fixed_only=f > 0 and l <= 0,
                neither=l <= 0 and f <= 0, live_worse=l > f, live_better=l < f,
                live_same=l == f, pulse_up=p > 0, pulse_down=p < 0,
                live_harm=any(map(harm, lk[2:])), fixed_harm=any(map(harm, fk[2:])),
                pulse_harm=any(map(harm, pk[2:])), three_up=min(c, d, e) > 0,
                increasing=0 < c < d < e, three_down=max(c, d, e) < 0,
                three_gain=all(map(gain, lk[2:])),
                a_c_gain_d_e_lose=gain(lk[0]) and gain(lk[2]) and d > 0 and e > 0,
                net_l=l, net_f=f, net_p=p)
