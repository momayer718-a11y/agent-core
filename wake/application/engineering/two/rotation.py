"""Synthetic daily batches. A set bit means that port installed new bytes."""

import itertools
from pathlib import Path
from tempfile import TemporaryDirectory

import blocks


def partitions(n: int):
    """Enumerate unlabelled groupings as canonical group numbers per port."""
    def extend(prefix, groups):
        if len(prefix) == n:
            yield prefix
        else:
            for label in range(groups + 1):
                yield from extend(prefix + (label,), max(groups, label + 1))
    yield from extend((), 0)


def rotations(n: int) -> list[tuple]:
    ring = tuple(range(n))
    return [ring[start:] + ring[:start] for start in range(n)]


def schedules(n: int) -> dict:
    ring = rotations(n)
    return {
        "fixed": [ring[0]] * n,
        "mirror": [ring[0] if t % 2 == 0 else ring[0][::-1] for t in range(n)],
        "stride2": [ring[(2 * t) % n] for t in range(n)],
        "stride1": ring,
    }


def unseen(n: int) -> list[tuple]:
    ring = rotations(n)
    reserved = set(ring + [row[::-1] for row in ring])
    return [row for row in itertools.permutations(range(n)) if row not in reserved]


def visits(order: tuple):
    earlier = 0
    for port in order:
        yield port, earlier
        earlier |= 1 << port


def outcome(mapping: tuple, order: tuple, skip=None) -> int:
    seen = set()
    first = 0
    for port in order:
        if port != skip and mapping[port] not in seen:
            first |= 1 << port
            seen.add(mapping[port])
    return first


def masks(mapping: tuple) -> tuple:
    return tuple(sum(1 << j for j, other in enumerate(mapping) if other == group)
                 for group in mapping)


def actual(mapping: tuple, order: tuple, *, neighbor=False, skip=None) -> int:
    """A fresh directory per independent batch. Only primary returns are visible.

    In the alternative world each job also leaves a marker at the next port,
    whether or not its own primary record already existed.
    """
    with TemporaryDirectory() as name:
        paths = [Path(name) / str(cell) for cell in mapping]
        result = 0
        for port in order:
            if port == skip:
                continue
            if blocks.install(paths[port], b"same"):
                result |= 1 << port
            if neighbor:
                blocks.install(paths[(port + 1) % len(order)], b"same")
        return result


def replies(order: tuple, first: int) -> str:
    return "".join("+" if first & (1 << port) else "-" for port in order)
