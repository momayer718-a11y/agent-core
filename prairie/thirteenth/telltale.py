"""Selected by the fixed ordering of the second study. Output global state before and after pickup."""
from fractions import Fraction
from wheels import graph, advance, at_rest, sys, publish
from impact import launch


def run():
    rows = [["j", "coupled", "tick", "arms_3", "arms_1", "recipient", "den",
             *["x"+str(i) for i in range(6)], *["v"+str(i) for i in range(6)],
             "carried_speed"]]
    g = graph(6, 659)
    for j in (8, 10):
        for linked in (0, 1):
            state = at_rest(6, (5,))
            pending = [(3, 2, 0), (1, 4, 3)]
            status = [2, 2]
            stops = []
            for t in range(129):
                if t:
                    state = advance(g, *state)
                x, v, q = state
                cargo = []
                for i, (b, c, e) in enumerate(pending):
                    if status[i] != 2:
                        continue
                    left = [a for a in (c, e) if abs(x[b]-x[a])*16 <= j*q]
                    if len(left) <= 1:
                        status[i] = len(left)
                        cargo.extend(left)
                        stops.append((t, *left))
                if not linked:
                    assert x[3] == x[4] and v[3] == v[4]
                    assert 0 <= 2*(x[4]-x[1]) <= q
                    assert x[4]-x[1] == 6*(q-v[4])
                if linked:
                    state = launch(state, cargo)
                assert len(cargo) <= 1
                load = str(Fraction(v[cargo[0]], 2*q)) if linked and cargo else ""
                rows.append([j, linked, t, *status, *([cargo[0]] if cargo else [""]), q,
                             *x, *v, load])
            assert stops == ([(7, 2), (18, 4)] if j == 10 else [(6, 2), (15, 3)])[:1+linked]
    return {"disks.csv": rows}


if __name__ == "__main__":
    publish(run(), sys.argv[1])
