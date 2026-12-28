"""A lamp-only lower bound using obligations on both continuations."""
from collections import deque
from itertools import combinations
from substitute import HIST, REAL, history, rule, step, write


def forks(r, q, mode):
    # Both one-step continuations must match from the same hidden state.
    lamps = tuple(step(REAL, r, q, x, mode, False)[1] for x in (0, 1))
    colors = [f for f in range(2) if
              tuple(rule(q, x, f, mode, False)[0] for x in (0, 1)) == lamps]
    for x in (0, 1):
        actions = {rule(q, x, f, mode, False)[1] for f in colors}
        if len(actions) == 1:
            t, v, b = step(REAL, r, q, x, mode, False)
            yield (t, v), str(x), str(b)


def proof(w, z, mode):
    todo = deque([(history(w, mode), history(z, mode), '', '', '')])
    while todo:
        a, b, x, y, path = todo.popleft()
        if a[1] == b[1] == 0 and REAL[a[0]][0] != REAL[b[0]][0]:
            return x+'1', y+'1', path, REAL[a[0]][0], REAL[b[0]][0]
        if len(path) < 4:
            for c, u, i in forks(*a, mode):
                for d, v, j in forks(*b, mode):
                    if i == j:
                        todo.append((c, d, x+u, y+v, path+i))
    return ('-',)*5


def branch():
    rows = [('mode','a','b','xa','xb','required_brakes_before_probe','lamp_a','lamp_b')]
    for mode in ('live','edit'):
        for w, z in combinations(HIST, 2):
            rows.append((mode, w, z, *proof(w, z, mode)))
    return {'branch.csv': rows}


if __name__ == '__main__':
    write(branch())
