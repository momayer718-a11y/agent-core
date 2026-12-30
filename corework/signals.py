"""Passive dependency candidates. The counts describe observations, not causes."""

import re
from collections import Counter, defaultdict
from collections.abc import Iterator

_Bundle = tuple[str, ...]


def _id(value: object) -> str:
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        raise ValueError("expected a valid ID")
    return value


def _ids(values: object) -> set[str]:
    if type(values) is not list:
        raise ValueError("expected a list of IDs")
    return {_id(v) for v in values}


def _pairs(bundles: list[_Bundle]) -> Iterator[tuple[str, _Bundle, _Bundle]]:
    """Yield each observed S, S+r pair once, without copying wide sets per r.

    Number exact prefixes and reversed suffixes by their extensions. A split
    identifies a whole sorted bundle. Skipping one entry between the two
    halves looks up its shorter neighbor, already indexed in length order.
    """
    links: dict[tuple[int, str], int] = {}
    splits: dict[tuple[int, int], _Bundle] = {}
    for names in sorted(bundles, key=len):
        tails = [0]
        for name in reversed(names):
            tails.append(links.setdefault((tails[-1], name), len(links) + 1))
        head = 0
        for name in names:
            splits[head, tails.pop()] = names
            shorter = splits.get((head, tails[-1]))
            if shorter is not None:
                yield name, shorter, names
            head = links.setdefault((head, name), len(links) + 1)
        splits[head, 0] = names


def suggest(traces: list[dict]) -> list[dict[str, str | int]]:
    """List every co-observed (resource, item) in lexical order.

    Rows contain exactly run (unique ID), reads and changed (ID lists).
    Within a run, repeats count once. Invalid input raises ValueError.

    support/read_only/change_only/neither partition the runs. twins counts
    other resources seen on exactly the same runs. rise/fall/flat/mixed
    count distinct matched backgrounds, never products of run counts.
    Compare a read set without and with this resource. If the item's change
    varies within either group, count mixed. Otherwise count 0->1, 1->0 or
    equal states. Unpaired groups add no contrast. Row order has no meaning.
    Timing, completeness and causation cannot be inferred from these counts.
    """
    if type(traces) is not list:
        raise ValueError("expected a list of traces")
    seen: set[str] = set()
    sizes: Counter[_Bundle] = Counter()
    groups: dict[_Bundle, Counter[str]] = defaultdict(Counter)
    reads: Counter[str] = Counter()
    changes: Counter[str] = Counter()
    for row in traces:
        if type(row) is not dict or row.keys() != {"run", "reads", "changed"}:
            raise ValueError("expected exactly run, reads and changed")
        run = _id(row["run"])
        if run in seen:
            raise ValueError("duplicate run")
        seen.add(run)
        names = tuple(sorted(_ids(row["reads"])))
        items = _ids(row["changed"])
        sizes[names] += 1
        groups[names].update(items)
        reads.update(names)
        changes.update(items)

    # Sharing exactly the same bundles is equivalent to sharing all runs.
    indices: dict[str, list[int]] = defaultdict(list)
    support: dict[str, Counter[str]] = defaultdict(Counter)
    for index, (names, items) in enumerate(groups.items()):
        for name in names:
            indices[name].append(index)
            support[name].update(items)
    if not any(support.values()):
        return []
    frequency = Counter(tuple(seq) for seq in indices.values())

    pairs: Counter[str] = Counter()
    rise: Counter[tuple[str, str]] = Counter()
    fall: Counter[tuple[str, str]] = Counter()
    mixed: Counter[tuple[str, str]] = Counter()
    for name, lo, hi in _pairs(list(groups)):
        pairs[name] += 1
        a, b = groups[lo], groups[hi]
        # Items absent on both sides are flat. Avoid a dense all-items scan.
        relevant = (a.keys() | b.keys() if len(a) + len(b) < len(support[name])
                    else support[name].keys())
        for item in relevant:
            if item not in support[name]:
                continue
            x, y = a[item], b[item]
            if 0 < x < sizes[lo] or 0 < y < sizes[hi]:
                mixed[name, item] += 1
            elif not x and y:
                rise[name, item] += 1
            elif x and not y:
                fall[name, item] += 1

    result = []
    for name in sorted(support):
        twins = frequency[tuple(indices[name])] - 1
        for item, count in sorted(support[name].items()):
            key = (name, item)
            result.append({
                "resource": name, "item": item, "support": count,
                "read_only": reads[name] - count, "change_only": changes[item] - count,
                "neither": len(traces) - reads[name] - changes[item] + count,
                "twins": twins, "rise": rise[key], "fall": fall[key],
                "flat": pairs[name] - rise[key] - fall[key] - mixed[key], "mixed": mixed[key],
            })
    return result
