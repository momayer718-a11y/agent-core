"""Independent reconstruction using a chronological list of strikes and two timers."""

from collections import Counter, namedtuple
import csv
import io


Spec = namedtuple("Spec", "key period radius drift tail lead load extra event lag")
Trace = namedtuple("Trace", "a b hits")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def compare(actual, expected, label=""):
    if any(actual.get(k) != str(v) for k, v in expected.items()):
        raise ValueError((label, actual.get("pair"), {k: (actual.get(k), v)
                          for k, v in expected.items() if actual.get(k) != str(v)}))


def read(data, name):
    return csv.DictReader(io.StringIO(data[name + ".csv"].decode("ascii")))


def write(rows):
    output = io.StringIO()
    writer = csv.DictWriter(output, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("ascii")


def grid(batch):
    """Unrank the Cartesian product without using either study iterator."""
    dev = batch == "dev"
    require(dev or batch == "hold", "unknown census")
    widths = (2, 2, 2, 3, 3, 2, 2, 2, 2) if dev else (2, 2, 3, 4, 4, 2, 2, 2, 3)
    for i in range(1152 if dev else 4608):
        pos = i
        indices = []
        for base in reversed(widths):
            pos, digit = divmod(pos, base)
            indices.insert(0, digit)
        p, r, h, z, l, b, c, e, k = indices
        period = (16 if dev else 20) + 3*p
        radius = 4 + r*(1 if dev else 2)
        shift = (1, 3)[h] if dev else 2**h
        event = 8 + 2*e if dev else 7 + 4*e
        yield Spec(("D" if dev else "H")+str(i).zfill(4), period, radius, shift, z, l, b,
                   c if dev else 2*c, event, (0, period-3, period+1)[k])


def requests(spec, away, plain=False):
    a, b = [], []
    for i in range(spec.event+8):
        t = i * spec.period
        other = t - (spec.drift if away and i > 5 else 0)
        stamp = t + spec.radius
        setup = 0
        if i == spec.event:
            stamp -= 0 if plain else spec.lead
            setup += spec.load
        elif i == spec.event+1:
            setup += spec.extra
        a.append((stamp, setup))
        b.append((other, 0))
    return tuple(a), tuple(b)


def unpack(code, n):
    require(len(code) == n+1 and code[0] == "x" and set(code[1:]) <= {"0", "1"},
            "malformed moves")
    return tuple(map(int, code[1:]))


def clock(spec, times, actions, arm, donor=None):
    """The previous strike is eligible until its short deadline, inclusive.

    The two longer deadlines are consumed separately. At no point are choices
    computed from a material state.
    """
    n = len(times[0])
    strikes = []
    for q in range(2):
        for i, (a, setup) in enumerate(times[q]):
            w = actions[q][i]
            strikes.append((a+setup+w, q, i, a, w))
    strikes.sort()
    rows = ([], [])
    contact = [0] * n
    expiry = [-1, -1]
    loads = [0, 0]
    previous = None
    for t, q, i, a, w in strikes:
        require(len(rows[q]) == i and (not i or rows[q][-1][3] <= a), "drive overlap")
        require(previous is None or previous[0] < t, "tie between strikes")
        end = t + 1
        if t <= expiry[q]:
            end += loads[q]
        expiry[q] = -1
        rows[q].append((a, w, t, end, end+spec.lag))
        if previous is not None and t <= previous[0]+spec.radius:
            _, earlier, earlier_index = previous
            require(earlier != q and earlier_index == i, "unexpected interaction")
            contact[i] = 1
            loads[earlier], loads[q] = 1, 2
            expiry[earlier] = expiry[q] = t + spec.period + spec.tail
        previous = t, q, i
        if q == 0 and i == spec.event:
            if arm == "cool":
                expiry[0] = -1
            if arm == "other":
                expiry[1] = -1
            if arm == "body":
                require(donor.a[i][2] == t, "mismatched donor")
                loads[0] = 2
                expiry[0] = t + spec.period + spec.tail if donor.hits[i] else -1
    for i in range(1, n):
        require(max(s[i-1][3] for s in rows) <= min(s[i][0] for s in rows), "unfinished work")
    return Trace(tuple(rows[0]), tuple(rows[1]), tuple(contact))


def history(seq, i, change=None):
    """Project actual events onto one relative timeline, in order of arrival."""
    now = seq[i][0]
    prior = []
    for j in range(i):
        a, w, s, d, k = seq[j]
        if change is not None and j == change[0]:
            d, k = change[1]
        record = (now-a, w, s-a if now >= s else None)
        prior.append(record + ((d-a, k-a) if k is not None and now >= k else (None, None)))
    return tuple(prior)


def oracle(frame, variant):
    """An independent decision test using a set of visible consecutive pairs.

    Find the most recent costly zero-offset pair and look for a later valid
    refutation. No running score is needed.
    """
    if len(frame) < 2:
        return 0
    first = -frame[0][0]
    period = -frame[1][0] - first
    struck = [(w if variant == "proxy" else s) - age for age, w, s, _, _ in frame]
    slow, one, fast = [], [], []
    for i in range(1, len(frame)):
        if frame[i][3] is None:
            continue
        slot = struck[i-1] - (first + (i-1)*period)
        amount = frame[i][3] - frame[i][2]
        equal = frame[i][1] == frame[i-1][1]
        width = struck[i] - struck[i-1]
        if slot == 1 and equal:
            one.append(amount)
        if slot == 0 and amount > 2:
            slow.append((i, width, equal, amount))
        if slot == 0 and amount <= 2 and equal:
            fast.append((i, width))
    last = next((r for r in reversed(slow) if r[2]), None)
    if last is None or last[-1] <= 1 + (one[-1] if one else 1):
        return 0
    for i, span in fast:
        if i <= last[0]:
            continue
        if variant == "base" or any(j < i and gap >= span and
                                   (same or variant != "constant") for j, gap, same, _ in slow):
            return 0
    return 1


class Audit:
    def __init__(self):
        self.answers = {}
        self.uses = Counter()
        self.waits = Counter()
        self.forced = Counter()

    def choices(self, spec, trace, variant, arm, donor=None):
        for side, seq in enumerate((trace.a, trace.b)):
            change = None
            if side == 0 and arm in ("hide", "message"):
                j = spec.event+1
                change = (j, (None, None) if arm == "hide" else donor.a[j][3:])
            for i, job in enumerate(seq):
                if arm == "now" or (not side and i >= spec.event+2 and
                                    arm in ("keep", "plain", "quit")):
                    require(job[1] == int(arm in ("keep", "plain")), "forced choice")
                    self.forced[variant] += 1
                    continue
                key = variant, history(seq, i, change)
                if key not in self.answers:
                    self.answers[key] = oracle(key[1], variant)
                require(self.answers[key] == job[1], ("decision", spec.key, i, arm, variant))
                self.uses[variant] += 1
                self.waits[variant] += job[1]

    def results(self):
        n = Counter(v for v, _ in self.answers)
        return [dict(rule=v, use=self.uses[v], unique=n[v],
                     wait=self.waits[v], fixed=self.forced[v]) for v in sorted(n)]


def duration(x):
    return x[3]-x[0]


def totals(seq):
    values = list(map(duration, seq))
    return sum(values), max(values), len([x for x in values if x >= 3])


def verify_row(record, trace, reference):
    computed = {"hit": "x"+"".join(map(str, trace.hits))}
    for s in ("a", "b"):
        seq = getattr(trace, s)
        differences = [duration(x)-duration(y) for x, y in zip(seq, getattr(reference, s))]
        change = "".join("s" if d > 0 else "f" if d < 0 else "." for d in differences)
        wait = sum(j[1] for j in seq)
        spent = sum(j[3] - j[2] for j in seq)
        known = sum(j[4] for j in seq) - sum(j[3] for j in seq)
        total, worst, late = totals(seq)
        fields = {"delta": change, "intent": wait, "prep": total-wait-spent, "active": spent,
                  "notice": known, "total": total, "worst": worst, "late": late,
                  "end": max(j[3] for j in seq), "known": max(j[4] for j in seq),
                  "work": "x"+"".join(str(j[3]-j[2]) for j in seq)}
        computed.update({k+"_"+s: v for k, v in fields.items()})
    compare(record, computed, "account")
