"""Synthesize tests and a sender/reader pair in finite languages.
Does not import any trial law, score or target fixture.
"""

from functools import lru_cache
from itertools import combinations_with_replacement, pairwise, product
from random import Random

from .aggregate import admit, eligible
from .channel import compile_feature, read
from .prism_v2 import _choose
from .wave import _compile, _extract
from .wave_v2 import _fold

ITEMS = tuple(product((False, True), repeat=5))


def candidates(selector):
    # A reader operating on an ordered list of per-item observations.
    for reduction in ("any", "all", "either_end", "both_ends"):
        yield ("list", reduction, selector)
    for index in (*range(1, 7), *range(-1, -7, -1)):
        for short in ("any", "all"):
            yield ("list", (index, short), selector)
    # A differently placed calculation. Only a single decision bit leaves
    # the source, which can inspect arbitrary authorized fields on a bag.
    normal = ("atleast", 1, selector)
    for n in range(2, 12):
        for field in (True, *(range(5)), *(("not", i) for i in range(5))):
            yield ("bag", None, ("or", normal, ("atleast", n, field)))
    different = [
        ("and", ("atleast", 1, i), ("atleast", 1, ("not", i))) for i in range(5)
    ]
    for mask in range(1, 32):
        for op in ("or", "and"):
            part = _fold(op, (d for i, d in enumerate(different) if mask >> i & 1))
            yield ("bag", None, ("or", normal, part))


def interpret(reduction, values):
    if not values:
        return False
    if reduction == "any":
        return any(values)
    if reduction == "all":
        return all(values)
    if reduction == "either_end":
        return values[0] or values[-1]
    if reduction == "both_ends":
        return values[0] and values[-1]
    index, short = reduction
    if len(values) < abs(index):
        return interpret(short, values)
    return values[index - 1 if index > 0 else index]


def render(xs):
    return (335, (("C", 311),) + tuple(("A", 311 + i) for i in range(len(xs)))), (
        None,
        *xs,
    )


def scripts(good):
    negative = tuple(x for x in ITEMS if x not in good)
    yield from combinations_with_replacement(negative, 2)
    markers = negative[:1] + tuple(x for x in ITEMS if x in good)[:1]
    for n in range(2, 7):
        yield from product(markers, repeat=n)
    for n in range(2, 12):
        for item in negative:
            yield (item,) * n
        if negative:
            yield tuple(negative[i % len(negative)] for i in range(n))


def evaluate(program):
    kind, decoder, expr = program
    if kind == "bag":
        return admit(expr)[0]
    select = compile_feature(expr)
    return lambda xs: interpret(decoder, read(xs, select))


@lru_cache(maxsize=16)
def design(table):
    # Cache only the purely enumerated curriculum, never manager replies.
    good = {x for x, v in zip(ITEMS, table, strict=True) if v}
    pool = tuple(dict.fromkeys(scripts(good)))
    by_behavior = {}
    for program in candidates(_compile(table)):
        op = evaluate(program)
        signature = bytes(map(op, pool))
        by_behavior.setdefault(signature, program)
    return pool, tuple(by_behavior.items())


def learn(history, ask, *, mode="tree"):
    known = _extract(history)
    left = 24
    for item in ITEMS:
        if item not in known:
            if not left:
                return None, {"reason": "insufficient-singletons"}
            late = ask(*render((item,)))
            if late is None:
                return None, {"reason": "service"}
            known[item] = not late
            left -= 1
    pool, programs = design(tuple(known[x] for x in ITEMS))
    frontier = list(programs)
    options = list(range(len(pool)))
    if mode == "random":
        Random(984137).shuffle(options)
    sizes = [len(frontier)]
    examples = []
    while left and len(frontier) > 1 and options:

        def score(i, live=frontier):
            n = sum(sig[i] for sig, _ in live)
            return (-min(n, len(live) - n), len(pool[i]), i)

        if mode == "tree":
            columns = {}
            for index in sorted(options, key=score):
                mask = sum(sig[index] << j for j, (sig, _) in enumerate(frontier))
                if mask not in (0, (1 << len(frontier)) - 1):
                    columns.setdefault(mask, index)
            if not columns:
                break
            i = columns[_choose((1 << len(frontier)) - 1, columns, left)]
        elif mode == "greedy":
            i = min(options, key=score)
        elif mode == "random":
            i = options[-1]
        else:
            raise ValueError("strategy")
        options.remove(i)
        xs = pool[i]
        answer = ask(*render(xs))
        if answer is None:
            break
        examples.append(tuple(ITEMS.index(x) for x in xs))
        left -= 1
        frontier = [(sig, p) for sig, p in frontier if sig[i] != answer]
        sizes.append(len(frontier))
    program = frontier[0][1] if len(frontier) == 1 else None
    if len(frontier) > 1:
        # Partial identification. The same one-bit stream supports all list
        # decoders. An "any" witness suffices for every bag formula here.
        readouts = tuple(
            dict.fromkeys(p[1] if p[0] == "list" else None for _, p in frontier)
        )
        program = ("partial", readouts, _compile(tuple(known[x] for x in ITEMS)))
    return program, {
        "sizes": sizes,
        "mixed": examples,
    }


def deploy(program):
    if program is not None:
        kind, reduction, expr = program
        if kind == "bag":
            owner = admit(expr)[0]
        else:
            select = compile_feature(expr)

    def apply(ticket, flags):
        now, events = ticket
        end = min(t for k, t in events if k == "C") + 10
        if now <= end or any(k == "H" and t <= end for k, t in events):
            return False
        indices = [i for i, (k, t) in enumerate(events) if k == "A" and t <= end]
        if not indices:
            return True
        if program is None:
            return None
        if kind == "bag":
            return not owner(eligible(ticket, flags))
        observations = read(flags, select)
        ordered = sorted((events[i][1], observations[i]) for i in indices)
        if reduction not in ("any", "all") and any(
            x[0] == y[0] and x[1] != y[1] for x, y in pairwise(ordered)
        ):
            return None
        values = [value for _, value in ordered]
        if kind == "partial":
            votes = set()
            for op in reduction:
                if op is None:
                    if not any(values) and len(values) > 1:
                        return None
                    votes.add(any(values))
                else:
                    votes.add(interpret(op, values))
            return not votes.pop() if len(votes) == 1 else None
        return not interpret(reduction, values)

    return apply
