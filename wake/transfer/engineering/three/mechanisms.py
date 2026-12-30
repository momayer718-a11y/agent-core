"""Two synthetic clocks. The host alone sees physical state and interventions."""

from itertools import product

from lookahead import diverge

ALPHABET = "0123456789abcdefghijklmnopqrstuv"
ACTIONS = range(4)
FAMILIES = ("shift", "stock")


def step(kind, state, request):
    work, gate = divmod(request, 2)
    if kind == "shift":
        y = gate * (state >> 2)
        z = (state * 2 + work) % 8
        g = z.bit_count()
    elif kind == "stock":
        y = int(gate and state >= 2)
        z = min(4, max(0, state + 2 * work - 1))
        g = min(z, 4-z)
    else:
        raise ValueError(kind)
    return y, g, z


def training(kind):
    tapes = []
    for script in product(ACTIONS, repeat=6):
        x = 0
        row = ""
        for q in script:
            y, g, x = step(kind, x, q)
            row += ALPHABET[8*q+4*y+g]
        tapes.append(row)
    return tapes


def physical(kind):
    table = {x: tuple(step(kind, x, q) for q in ACTIONS)
             for x in range(8 if kind == "shift" else 5)}
    model = {str(x): {str(q): [str(y), str(z)] for q, (y, _, z) in enumerate(row)}
             for x, row in table.items()}
    split = {}
    for a, b in product(table, repeat=2):
        word = diverge(model, sorted({str(a), str(b)}))
        split[a, b] = "".join(word) if word else "-"
    return table, split


def scenarios(length, starts, switch, doubled):
    out = [("clean", 0), ("switch", switch)]
    for t in starts:
        out.extend((("single", t), ("decoy", t)))
        if doubled:
            out.append(("double", t))
    if any(t > length for _, t in out):
        raise ValueError("late intervention")
    return out
