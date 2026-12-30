"""Local decisions and the synthetic workbench. Time is integral."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations, permutations


GAPS = (5, 6, 7, 8)
WIRES = tuple((5, *p) for p in permutations((6, 7, 8)))
WARM = (5,) * 5
# Names for policies. 0 and 1 are real outlets, left and right.
LEARNERS = ("forever", "last", "same", "triple", "narrow", "consensus")
ALL = ("keep", *LEARNERS, "upper")
A, B, C = "ABC"


def join(word):
    return "".join(map(str, word))


def advice(action, elapsed):
    return action if elapsed == 1 else 1 - action


def latch(wire, gaps):
    """Environment only. Each adjacent pair in wire controls one vane."""
    state = [0, 0]
    outputs = []
    for g in gaps:
        slot, value = divmod(wire.index(g), 2)
        outputs.append(state[slot])
        state[slot] = value
    return tuple(outputs)


@lru_cache(None)
def masks(recent):
    return tuple(frozenset(group) for size in range(len(recent) + 1)
                 for group in combinations(sorted(recent), size))


@lru_cache(None)
def index(recent, mask):
    return next((x for x in recent if x in mask), None)


@dataclass(frozen=True)
class Decision:
    # Each surviving possibility contributes one vote, or a missing vote.
    votes: tuple
    state: str
    unanimous: int | None
    narrow: int | None


def resolve(votes):
    options = {v for m, v in votes}
    if len(options) == 1 and None not in options:
        return options.pop()
    return None


@lru_cache(32768)
def judge(recent, records):
    """Read only ranks before this item, and earlier records of this interval.

    Each record consists of an ordering by recency BEFORE that earlier item
    and the recommendation AFTER it. Duplicate equal records have no weight.
    """
    votes = []
    for group in masks(recent):
        book = {}
        for ranks, answer in records:
            key = index(ranks, group)
            if key in book and book[key] != answer:
                break
            book[key] = answer
        else:
            votes.append((group, book.get(index(recent, group))))
    answers = {v for _, v in votes}
    if not records:
        state = "N"                  # no record for today's interval
    elif not votes:
        state = "X"                  # no surviving explanation
    elif answers == {None}:
        state = "U"                  # all surviving keys are unseen
    elif len(answers - {None}) == 2:
        state = "D"                  # disagreement, even if some keys absent
    elif None in answers:
        state = "P"                  # partial evidence
    else:
        state = "A"                  # unanimous and covered
    size = len(votes[0][0]) if votes else 0
    small = tuple(v for v in votes if len(v[0]) == size)
    return Decision(tuple(votes), state, resolve(votes), resolve(small))


def move_front(recent, gap):
    return (gap,) + tuple(k for k in recent if k != gap)


def use(proposal, habit):
    return habit if proposal is None else proposal


class Memory:
    """The only inputs are own gaps, actual actions, and actual local costs."""

    def __init__(self):
        self.recent = ()
        self.ends = ()
        self.past = {}
        self.windows = {}
        self.habit = None
        self.last = None
        self.changed = False

    def inspect(self, gap):
        return judge(self.recent, frozenset(self.past.get(gap, ())))

    def choices(self, gap, decision):
        """All actions are generated before this job has any result."""
        h = self.habit
        if h is None:
            return (0,) * len(LEARNERS)
        entries = self.past.get(gap)
        return (1 - h if self.changed else h,
                self.last, entries[-1][1] if entries else h,
                self.windows.get(self.ends + (gap,), h),
                use(decision.narrow, h), use(decision.unanimous, h))

    def edits(self, gap):
        """One lookup only. Keep the interval sequence and the habit fixed."""
        entries = self.past.get(gap)
        if not entries:
            return None, None
        shortened = entries[:-1]
        proposal = judge(self.recent, frozenset(shortened)).unanimous
        drop = use(proposal, self.habit)
        ranks, latest = entries[-1]
        for j in reversed(range(len(shortened))):
            old_ranks, value = shortened[j]
            if value != latest:
                shortened[j] = (old_ranks, latest)
                shortened.append((ranks, value))
                swap = judge(self.recent, frozenset(shortened)).unanimous
                return drop, use(swap, self.habit)
        return drop, None

    def observe(self, gap, action, elapsed):
        value = advice(action, elapsed)
        if self.habit is None:
            self.habit = value
        self.changed |= value != self.habit
        self.past.setdefault(gap, []).append((self.recent, value))
        self.recent = move_front(self.recent, gap)
        key = self.ends + (gap,)
        self.windows[key] = value
        self.ends = key[-2:]
        self.last = value

    def fork(self):
        other = Memory()
        other.__dict__.update(vars(self))
        other.past = {key: entries.copy() for key, entries in self.past.items()}
        other.windows = self.windows.copy()
        return other


def decide(memory, gap, other):
    """The environment uses other only after the learner's choice."""
    decision = memory.inspect(gap)
    choices = memory.choices(gap, decision)
    selected = choices[-1]
    duration = 4 if selected == other else 1
    memory.observe(gap, selected, duration)
    # In this apparatus every action implies the same advice given other.
    for act in choices:
        if advice(act, 4 if act == other else 1) != memory.last:
            raise ValueError("policy-dependent advice")
    return decision, choices, duration


def start():
    memory = Memory()
    for g in WARM:
        decide(memory, g, 0)
    return memory


def service(gaps, a, b):
    """Explicit item ledger. The origin for C is two ticks after A and B."""
    if not len(gaps) == len(a) == len(b):
        raise ValueError("unaligned jobs")
    clock = 0
    raw, arrivals = [], []
    for i, (g, u, v) in enumerate(zip(gaps, a, b)):
        clock += g
        da, db = (4, 3) if u == v else (1, 1)
        raw.append(dict(item=i + 1, t=clock, gap=g, a=u, b=v,
                        local_A=da, local_B=db))
        arrivals += [(clock + da, 1, i, A), (clock + db, 0, i, B),
                     (clock + 2, 2, i, C)]
    free = 0
    for arrived, _, i, owner in sorted(arrivals):
        free = max(free, arrived) + 2
        origin = raw[i]["t"] + (2 if owner == C else 0)
        raw[i][owner] = free - origin
        raw[i]["end"] = free
    return raw


def trace(wire, tail):
    """Local-only actions and evidence for a given ordinary interval string."""
    memory = Memory()
    rows = []
    gaps = WARM + tuple(tail)
    for g, other in zip(gaps, latch(wire, gaps)):
        old = memory.habit
        drop, swap = memory.edits(g)
        decision, choices, duration = decide(memory, g, other)
        votes = " ".join((join(sorted(m)) or "_") + "=" +
                         ("?" if v is None else str(v)) for m, v in decision.votes)
        row = dict(gap=g, b=other, state=decision.state, votes=votes,
                   drop=drop, swap=swap, duration=duration, advice=memory.last)
        row.update(zip(LEARNERS, choices))
        row["keep"] = 0 if old is None else old
        row["upper"] = choices[-1] if len(rows) < len(WARM) else 1 - other
        rows.append(row)
    return rows
