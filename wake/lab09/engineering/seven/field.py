"""First study. Exact prefix enumeration, no random inputs, no file writes."""

from collections import Counter
from dataclasses import dataclass
from itertools import product
import json

from bills import Accounts, initial
from interleave import ALL, GAPS, LEARNERS, WIRES, decide, join, start


def json_text(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


@dataclass(frozen=True)
class Record:
    word: str
    needs: int
    actions: tuple
    state: str
    drop: str
    swap: str

    def line(self):
        return ",".join((self.word, format(self.needs, "02x"),
                         *(format(a, "02x") for a in self.actions[1:-1]),
                         self.state, self.drop, self.swap))


def bit(action):
    return "-" if action is None else str(1 - action)


def enumeration(n):
    """The six wirings differ only by a permutation of 6,7,8.

    Use 5678 as the canonical order. For each leaf all six translations
    go to the physical bill, where the absolute interval lengths matter.
    """
    def branch(prefix, vanes, memory, needs, actions, states, drops, swaps):
        if len(prefix) == n:
            yield Record(prefix, needs, (0, *actions, needs), states, drops, swaps)
            return
        for gap in GAPS:
            sub = memory.fork()
            chart = list(vanes)
            slot, setting = divmod(gap - 5, 2)
            other = chart[slot]
            chart[slot] = setting
            drop, swap = sub.edits(gap)
            decision, choices, _ = decide(sub, gap, other)
            new = tuple((old << 1) + 1 - action
                        for old, action in zip(actions, choices))
            yield from branch(prefix + str(gap), chart, sub, 2*needs + other,
                              new, states + decision.state,
                              drops + bit(drop), swaps + bit(swap))

    yield from branch("", [0, 0], start(), 0, (0,) * len(LEARNERS), "", "", "")


def metrics(records):
    """Unweighted canonical history counts; each occurs on all six wirings."""
    counts = Counter()
    hist = Counter()
    changes = dict(drop=Counter(), swap=Counter())
    methods = {p: Counter() for p in ALL}
    examples = {}
    returns = Counter()

    def sample(key, r, i):
        if key not in examples:
            examples[key] = [r.word, i + 1]

    for r in records:
        n = len(r.word)
        needs, selected = r.needs, r.actions[-2]
        counts["worlds"] += 1
        counts["no_need"] += not needs
        counts["no_departure"] += not selected
        counts["any_miss"] += bool(needs & ~selected)
        counts["any_wrong"] += bool(selected & ~needs)
        counts["events"] += n
        first = n - needs.bit_length()
        triple_seen = False
        for method, act in zip(ALL, r.actions):
            m = methods[method]
            m["departures"] += act.bit_count()
            m["wrong"] += (act & ~needs).bit_count()
            m["miss"] += (needs & ~act).bit_count()
            m["hit"] += (act & needs).bit_count()
            m["clashes"] += (act ^ needs).bit_count()
            m["no_error_paths"] += act == needs
            m["worse_paths"] += (act ^ needs).bit_count() > needs.bit_count()
        for i in range(n):
            bit_i = 1 << (n - 1 - i)
            need, act = int(bool(needs & bit_i)), int(bool(selected & bit_i))
            tag = ("hit" if need else "wrong") if act else ("miss" if need else "old")
            hist[r.state[i] + "_" + tag] += 1
            if i == first:
                counts["first_need"] += 1
                counts["first_miss"] += not act
            for kind, edit in (("drop", r.drop[i]), ("swap", r.swap[i])):
                if edit == "-":
                    changes[kind]["unavailable"] += 1
                elif int(edit) == act:
                    changes[kind]["same"] += 1
                else:
                    direction = "better" if act != need else "worse"
                    changes[kind][direction] += 1
                    sample(kind + "_" + direction, r, i)
            if act and need:
                sample("hit", r, i)
                if i == n - 1:
                    returns["ends_on_hit"] += 1
                elif needs & (bit_i >> 1):
                    returns["still_needed_next"] += 1
                elif selected & (bit_i >> 1):
                    returns["failed_return"] += 1
                else:
                    later = needs & ((bit_i >> 1) - 1)
                    if not later:
                        returns["back_no_further_need"] += 1
                    elif selected & (1 << (later.bit_length() - 1)):
                        returns["back_then_hit"] += 1
                        sample("back_then_hit", r, i)
                    else:
                        returns["back_then_miss"] += 1
            if i + 2 < n:
                pattern = 7 << (n - 3 - i)
                wish = 5 << (n - 3 - i)
                if needs & pattern == selected & pattern == wish:
                    sample("101", r, i)
                    counts["101_windows"] += 1
                    triple_seen = True
        counts["101_paths"] += triple_seen

    def expand(c):
        return {k: v * len(WIRES) for k, v in c.items()}

    return dict(grid=expand(counts), evidence=expand(hist), returns=expand(returns),
                methods={p: expand(t) for p, t in methods.items()},
                changes={p: expand(t) for p, t in changes.items()},
                first_examples_5678=examples)


def ambiguity(n):
    """Exact classes of the observation before the current choice.

    Given chosen actions and durations, prior recommendations encode prior
    vane outputs bijectively. No current outcome may enter a group key.
    """
    table, samples = [], {}
    for length in range(1, n + 1):
        suffixes = 4 ** (n - length)
        classes, unavoidable, tied = Counter(), 0, 0
        for word in product(GAPS, repeat=length):
            groups = {}
            for wire in WIRES:
                old = [0, 0]
                past = 0
                for g in word[:-1]:
                    slot, value = divmod(wire.index(g), 2)
                    past = 2*past + old[slot]
                    old[slot] = value
                current = old[wire.index(word[-1]) // 2]
                groups.setdefault(past, ([], []))[current].append(wire)
            for history, (left, right) in groups.items():
                x, y = len(left), len(right)
                classes[f"{x}_{y}"] += 1
                if x and y:
                    tied += x + y
                    unavoidable += min(x, y)
                    if length not in samples:
                        samples[length] = dict(word=join(word),
                                               past=format(history, f"0{length-1}b"),
                                               need_zero=join(left[0]),
                                               need_one=join(right[0]))
        table.append(dict(depth=length, classes=dict(classes),
                          ambiguous=tied * suffixes, minimum_errors=unavoidable * suffixes,
                          suffix_weight=suffixes))
    return {"depths": table, "examples": samples,
            "ambiguous": sum(t["ambiguous"] for t in table),
            "minimum_errors": sum(t["minimum_errors"] for t in table)}


def physical(records):
    accounts = Accounts()
    for wire in WIRES:
        trans = str.maketrans("5678", join(wire))
        for r in records:
            raw = r.word.translate(trans)
            accounts.add(tuple(map(int, raw)), r.needs, r.actions, key=(join(wire), raw))
    return accounts.report()


def outputs(n):
    if n not in (6, 8):
        raise ValueError("registered lengths only")
    records = list(enumeration(n))
    csv = ",".join(("word", "needs", *LEARNERS, "state", "drop", "swap")) + "\n"
    csv += "".join(r.line() + "\n" for r in records)
    scores = metrics(records)
    costs = physical(records)
    blind = ambiguity(n)
    return {f"short{n}.csv": csv,
            f"scores{n}.json": json_text(scores),
            f"bills{n}.json": json_text(costs),
            f"blind{n}.json": json_text(blind),
            **({"opening.json": json_text(initial())} if n == 6 else {})}
