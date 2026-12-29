"""Build low-cost launches with only original undirected contacts."""
from fractions import Fraction
from common import code, graph, listed, new, table
from contact import profile
from phase import delta, tick
from reach import ring_edges, unbacked, winding

FOUR = (-1, -1, 1, 1)
THREE = (0, -1, 1)
SIX = (-1, -1, -1, 1, 1, 1)


def design(n, w, rounds):
    target = max(0, 4*w-n)
    price = target if rounds == 1 else (target+1)//2
    ordinary = w-price
    paired = min(price, ordinary) if rounds == 2 else 0
    parts = [SIX]*paired + [FOUR]*(ordinary-paired) + [THREE]*(price-paired)
    differences = [q for part in parts for q in part]
    assert len(differences) <= n
    differences += [0]*(n-len(differences))
    x = [0]
    for d in differences[:-1]:
        x.append((x[-1]+d) % 3)
    assert delta(x[-1], x[0]) == differences[-1]
    edges = ring_edges(n)
    active = [[] for _ in range(rounds)]
    offset = 0
    for part in parts:
        if part in (FOUR, SIX):
            active[0].append(edges[offset])
        if part == SIX:
            active[0].append(edges[offset+1])
        if part in (SIX, THREE):
            point = offset+1
            edges.append((point, len(x)))
            x.append((x[point]+(2 if part == SIX else 1)) % 3)
            active[-1].append(edges[-1])
        offset += len(part)
    return tuple(x), edges, active, (parts.count(FOUR), parts.count(THREE), paired), price


def evaluate(n, goal, rounds):
    x, edges, contacts, blocks, predicted = design(n, goal, rounds)
    near = graph(len(x), edges)
    natural, before, _ = profile(near, x, 4*n*n)
    spent = off = 0
    states = [code(x)]
    for retain in contacts:
        assert set(retain) <= set(edges) and len(retain) == len(set(retain))
        y = tick(graph(len(x), retain), x)
        needs = unbacked(x, n)
        spent += sum(x[i] != y[i] and (needs >> i & 1) for i in range(n))
        off += len(edges)-len(retain)
        x = y
        states.append(code(x))
    reached = winding(x, n)
    speed, after, period = profile(near, x, 4*n*n)
    cut = natural is None or speed is None
    error = (natural != 0 or spent != predicted or reached != goal
             or speed != Fraction(3*goal, n))
    return (n, goal, rounds, *blocks, len(x)-n, spent, predicted, off, before, reached,
            str(speed), after, period, int(cut), int(error), *states,
            *([None] if rounds == 1 else []))


def outputs():
    rows, summary = [], []
    for rounds in (1, 2):
        batch = [evaluate(n, w, rounds) for n in range(3, 91) for w in range(n//3+1)]
        rows.extend(batch)
        summary.append((rounds, len(batch), sum(r[7] for r in batch),
                        sum(r[9] for r in batch), sum(r[15] for r in batch),
                        sum(r[16] for r in batch)))
    return {
        "launch.csv": table("n goal rounds four three six leaves S predicted off natural_lead "
                            "w speed lead period cut error start first second", rows),
        "launch_summary.csv": table("rounds cases S off cut error", summary),
    }


if __name__ == "__main__":
    new(outputs())
