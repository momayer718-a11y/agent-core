"""Can a batch of individually valid edits survive as a single document?

An edit replaces one row of a catalogue, possibly changing its category.
A citation relies on the ORIGINAL category of another row, except when the
host explicitly allows a template to render it from the final catalogue.
Each initial category must remain represented in the final catalogue.
No data, side effects or external workers. All proposals have equal value.
"""

import json
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from random import Random


@dataclass(frozen=True)
class Edit:
    row: int
    category: int
    cite: int | None = None
    template: bool = False


def indices(mask):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def materialize(base, edits, mask, *, late=False):
    """Only a pure template can substitute an updated category."""
    rows = list(base)
    for i in indices(mask):
        e = edits[i]
        rows[e.row] = e.category
    text = {}
    for i in indices(mask):
        e = edits[i]
        if e.cite is not None:
            text[i] = rows[e.cite] if late and e.template else base[e.cite]
    return rows, text


def audit(base, edits, mask, *, late=False):
    """Independent reference check by rebuilding the final catalogue."""
    rows, text = materialize(base, edits, mask, late=late)
    missing = not set(base) <= set(rows)
    stale = any(rows[edits[i].cite] != label for i, label in text.items())
    return missing, stale


@dataclass(frozen=True)
class Bound:
    # For any chosen mask S, |S & taking| - |S & giving| <= slack.
    taking: int
    giving: int
    slack: int

    def holds(self, mask):
        return (mask & self.taking).bit_count() - (
            mask & self.giving
        ).bit_count() <= self.slack


def compile_bounds(base, edits, *, late=False):
    """The host derives obligations from the typed edits against one snapshot."""
    counts = Counter(base)
    out, inc, writers = Counter(), Counter(), {}
    for i, e in enumerate(edits):
        if (
            not 0 <= e.row < len(base)
            or e.row in writers
            or e.category not in counts
            or (e.cite is not None and not 0 <= e.cite < len(base))
            or (e.template and e.cite is None)
            or (
                e.category != base[e.row]
                and (counts[base[e.row]] < 2 or e.cite == e.row)
            )
        ):
            raise ValueError("expected distinct, individually valid replacements")
        writers[e.row] = i
        old = base[e.row]
        if old != e.category:
            out[old] |= 1 << i
            inc[e.category] |= 1 << i
    bounds = {
        Bound(out[k], inc[k], n - 1)
        for k, n in counts.items()
        if out[k].bit_count() > n - 1
    }
    for i, e in enumerate(edits):
        if late and e.template:
            continue
        j = writers.get(e.cite)
        if j is not None and edits[j].category != base[e.cite]:
            bounds.add(Bound((1 << i) | (1 << j), 0, 1))
    return tuple(sorted(bounds, key=lambda b: (b.taking, b.giving, b.slack)))


def components(size, bounds):
    parts = [1 << i for i in range(size)]
    for b in bounds:
        linked = b.taking | b.giving
        rest = []
        for group in parts:
            if group & linked:
                linked |= group
            else:
                rest.append(group)
        parts = rest + [linked]
    return parts


def sequential(mask, valid, *, retry):
    chosen = 0
    while True:
        before = chosen
        for i in indices(mask ^ chosen):
            more = chosen | (1 << i)
            if valid(more):
                chosen = more
        if not retry or chosen == before:
            return chosen


def select(size, bounds, *, split=True, limit=14):
    """Maximize retained edits. Ties favor earlier offers. Bound exact search."""
    groups = components(size, bounds) if split else [(1 << size) - 1]
    chosen = checks = fallback = 0
    for group in groups:
        local = [b for b in bounds if (b.taking | b.giving) & group]

        def valid(mask, local=local):
            nonlocal checks
            checks += 1
            return all(b.holds(mask) for b in local)

        if not local or valid(group):
            chosen |= group
        elif group.bit_count() > limit:
            fallback += 1
            chosen |= sequential(group, valid, retry=True)
        else:
            for count in reversed(range(group.bit_count())):
                best = next(
                    (
                        s
                        for subset in combinations(indices(group), count)
                        if valid(s := sum(1 << i for i in subset))
                    ),
                    None,
                )
                if best is not None:
                    chosen |= best
                    break
    return chosen, checks, max(map(int.bit_count, groups), default=0), fallback


def alternatives(base, edits):
    """Match against a global search and four classes of simpler admission."""
    n = len(edits)
    all_rows = (1 << n) - 1

    def safe(mask):
        return not any(audit(base, edits, mask))

    # Distinct row revisions all match. Checking only current reads can be
    # serializable, yet a later edit can make already written text inaccurate.
    yield "rows", all_rows
    once = pairs = 0
    for i, e in enumerate(edits):
        more = once | (1 << i)
        if not audit(base, edits, more)[0] and all(
            edits[j].row != e.cite or edits[j].category == base[e.cite]
            for j in indices(once)
        ):
            once = more
        if all(safe((1 << i) | (1 << j)) for j in indices(pairs)):
            pairs |= 1 << i
    yield "read_once", once
    yield "pairwise", pairs
    yield "serial", sequential(all_rows, safe, retry=False)
    yield "retry", sequential(all_rows, safe, retry=True)
    yield (
        "late_retry",
        sequential(
            all_rows, lambda m: not any(audit(base, edits, m, late=True)), retry=True
        ),
    )


def fixture(seed, local):
    rng = Random(seed)
    base = tuple(i // 3 for i in range(12))
    order = list(range(len(base)))
    rng.shuffle(order)
    edits = []
    syntax = Random(seed + 1536)
    for row in order:
        scope = range(row // 6 * 6, row // 6 * 6 + 6) if local else range(len(base))
        dest = base[row]
        if rng.random() < 0.85:
            dest = rng.choice(sorted({base[i] for i in scope} - {base[row]}))
        cite = None
        if rng.random() < 0.4:
            cite = rng.choice([i for i in scope if i != row])
        edits.append(Edit(row, dest, cite, cite is not None and syntax.random() < 0.5))
    return base, tuple(edits)


def run(local, trials=128):
    scores = {}
    work = {
        k: Counter()
        for k in (
            "global",
            "split",
            "limit6",
            "late_global",
            "late_split",
            "unsafe_rebind",
        )
    }
    for seed in range(718, 718 + trials):
        base, edits = fixture(seed, local)
        bounds = compile_bounds(base, edits)
        late_bounds = compile_bounds(base, edits, late=True)
        # Negative control. Ignoring every citation also discards premises.
        unsafe = compile_bounds(base, [Edit(e.row, e.category) for e in edits])
        choices = dict(alternatives(base, edits))
        for key, costs in work.items():
            mask, checks, width, fallback = select(
                len(edits),
                unsafe
                if key == "unsafe_rebind"
                else late_bounds
                if key.startswith("late_")
                else bounds,
                split=not key.endswith("global"),
                limit=6 if key == "limit6" else 14,
            )
            choices[key] = mask
            costs["checks"] += checks
            costs["widest"] = max(costs["widest"], width)
            costs["fallback"] += fallback
        if any(choices[p + "split"] != choices[p + "global"] for p in ("", "late_")):
            raise AssertionError("split changed the winner")
        for key, mask in choices.items():
            late = key.startswith("late_") or key == "unsafe_rebind"
            lost, stale = audit(base, edits, mask, late=late)
            if (lost or stale) and key not in (
                "read_once",
                "rows",
                "pairwise",
                "unsafe_rebind",
            ):
                raise AssertionError("invalid merge")
            if (
                not (lost or stale)
                and mask.bit_count()
                > choices["late_global" if late else "global"].bit_count()
            ):
                raise AssertionError("outperformed exhaustive search")
            row = scores.setdefault(key, Counter())
            row["edits"] += mask.bit_count()
            row["invalid"] += int(lost or stale)
            row["missing"] += int(lost)
            row["stale"] += int(stale)
            if late:
                _, text = materialize(base, edits, mask, late=True)
                row["refreshed"] += sum(
                    label != base[edits[i].cite] for i, label in text.items()
                )
    return {"batches": trials, "outcomes": scores, "search": work}


if __name__ == "__main__":
    print(json.dumps({"scoped": run(True), "mixed": run(False)}, indent=2))
