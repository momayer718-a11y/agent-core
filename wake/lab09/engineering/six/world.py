"""Generate paired work and replay the local rules on a two-inlet device."""

from itertools import product
from typing import NamedTuple

from habit import choose

SYMBOLS = "0123456789ABCDEFGHIJKLMNOPQRSTUV"
WARM = 5
STAGES = {"dev": (8, (2, 3, 4)), "test": (23, (5, 7, 10, 11))}
ARMS = ("direct", "keep", "drop", "loose", "one", "two",
        "hide1", "swap1", "hide2", "swap2", "plain")


class JobSet(NamedTuple):
    case: int
    lead: int
    pa: int
    fa: int
    pb: int
    fb: int
    A: str
    B: str

    def words(self):
        # Scoring order only. The later-priority inlet develops the wait.
        return (self.B, self.A) if self.lead == 0 else (self.A, self.B)


def inputs(stage):
    length, periods = STAGES[stage]
    menu = [(0, -1, "0"*length)]
    for p in periods:
        for f in range(p):
            word = "".join("1" if j % p == f else "0" for j in range(length))
            menu.append((p, f, word))
    for i, (a, b, lead) in enumerate(product(menu, menu, range(2))):
        yield JobSet(i, lead, a[0], a[1], b[0], b[1], a[2], b[2])


def dates(case, plain=False):
    pairs = []
    for i in range(WARM+len(case.A)):
        def at(side):
            if i == 0:
                return 2*int(side != case.lead)
            if plain or i < WARM:
                return 10*i
            return 10*i-int((case.A, case.B)[side][i-WARM])
        pairs.append((at(0), at(1)))
    return pairs


def service(lead, times, waits, shared):
    """Disjoint rounds and integral unit services. A tie alone incurs setup."""
    submitted = tuple(r+w for r, w in zip(times, waits, strict=True))
    if shared and submitted[0] == submitted[1]:
        return tuple(3+int(side != lead) for side in (0, 1))
    return (1, 1)


def pack(lead, waits, spans):
    assert not waits[lead] and waits[1-lead] in (0, 1)
    n = 16*waits[1-lead]+4*(spans[1-lead]-1)+spans[lead]-1
    return SYMBOLS[n]


def unpack(text):
    # In each tuple: wait, duration after sending by the habitual waiter,
    # duration after sending by the other party.
    return tuple((n//16, n//4 % 4+1, n % 4+1) for n in map(SYMBOLS.index, text))


def play(case, shared, mode, edit=None, *, job_times=None):
    if job_times is None:
        job_times = dates(case)
    assert len(job_times) == len(shared)
    history = [[], []]
    result = []
    for i, pair in enumerate(job_times):
        commands = []
        for s, now in enumerate(pair):
            local = [(t-now, w, returned) for t, w, returned in history[s]]
            if mode == "direct" or (mode == "drop" and i >= WARM):
                action = 0
            else:
                limit = {"keep": None, "drop": None, "loose": 1, "one": 1, "two": 2}[mode]
                action = choose(local, limit, accept_normal=mode == "loose")
            commands.append(action)
        # Both choices have been taken before using the connection or order.
        spans = service(case.lead, pair, commands, shared[i])
        result.append(pack(case.lead, commands, spans))
        for s, now in enumerate(pair):
            assert now+commands[s]+spans[s] < 10*(i+1)-1
            shown = spans[s]
            if edit is not None and (i, s) == edit[:2]:
                shown = edit[2]
            history[s].append((now, commands[s], shown))
    return "".join(result)


def series(case):
    size = len(case.A)
    wires = {"shared": [True]*(WARM+size), "split": [True]*WARM+[False]*size}
    results = {}
    for side, joined in wires.items():
        arm = {m: play(case, joined, m) for m in ARMS[:6]}
        arm["plain"] = play(case, joined, "keep", job_times=dates(case, plain=True))
        results[side] = arm
    first = case.words()[0].find("1")
    for side, paired in (("shared", "split"), ("split", "shared")):
        arm = results[side]
        other = unpack(results[paired]["keep"])
        for digit, rule in (("1", "one"), ("2", "two")):
            for label in ("hide", "swap"):
                if first == -1:
                    arm[label+digit] = arm[rule]
                    continue
                at = WARM+first
                edit = None if label == "hide" else other[at][1]
                arm[label+digit] = play(case, wires[side], rule, (at, 1-case.lead, edit))
                assert arm[rule][:at+1] == arm[label+digit][:at+1] == arm["keep"][:at+1]
    return results
