"""Exact substitution when the only required output is the lamp."""
from itertools import permutations, product
from collections import deque, Counter
from wheel import START, bit, motion, write, first

REAL = tuple((bit(19, r), (r-1) % 7, (r+3+bit(97, r)) % 7) for r in range(7))
HIST = ('', '0', '1', '01', '11', '011', '111')


def rule(q, x, f, mode, force):
    i = 4*q+2*x+f
    return bit(0x38, i), 0 if force else bit(0x29 if mode == 'edit' else 0x2b, i)


def step(machine, s, q, x, mode, force):
    lamp, brake = rule(q, x, machine[s][0], mode, force)
    return machine[s][1+brake], lamp, brake


def matches(machine, s, mode, origin=4):
    stack = [(origin, s, 1, mode == 'once')]
    seen = set()
    while stack:
        p = stack.pop()
        if p in seen:
            continue
        seen.add(p)
        r, t, q, left = p
        for x in (0, 1):
            for force in range(1+left):
                a, v, _ = step(REAL, r, q, x, mode, force)
                b, u, _ = step(machine, t, q, x, mode, force)
                if v != u:
                    return False
                stack.append((a, b, v, left-force))
    return True


def census():
    rows = [('mode','size','tested','pass','first','initial','also_from_0')]
    for n in range(1, 4):
        alphabet = list(product(range(2), range(n), range(n)))
        for mode in ('live', 'edit', 'once'):
            total = ok = extra = 0
            code = start = '-'
            for machine in product(alphabet, repeat=n):
                for s in range(n):
                    total += 1
                    if matches(machine, s, mode):
                        ok += 1
                        if code == '-':
                            code = ' '.join('%d%d%d' % u for u in machine)
                            start = s
                        if any(matches(machine, t, mode, 0) for t in range(n)):
                            extra += 1
            rows.append((mode, n, total, ok, code, start, extra))
    return rows


def history(w, mode):
    r, q = 4, 1
    for x in w:
        r, q, _ = step(REAL, r, q, int(x), mode, False)
    return r, q


def extend(state, mode):
    r, q, left = state
    for x, force in product((0, 1), range(1+left)):
        a, v, b = step(REAL, r, q, x, mode, force)
        # A hidden substitute color may be different. Infer only forced actions.
        choices = {d for u, d in (rule(q, x, f, mode, force) for f in (0, 1)) if u == v}
        if choices == {b}:
            yield (a, v, left-force), str(x), str(force), str(b)


def separate(w, z, mode):
    left = int(mode == 'once')
    start = (*history(w, mode), left), (*history(z, mode), left)
    todo = deque([(*start, '', '', '', '', '')])
    while todo:
        a, b, x, y, i, j, actions = todo.popleft()
        if a[1] == b[1] == 0 and REAL[a[0]][0] != REAL[b[0]][0]:
            return x+'1', y+'1', i+'0', j+'0', actions, REAL[a[0]][0], REAL[b[0]][0]
        if len(actions) == 4:
            continue
        for s, u, h, e in extend(a, mode):
            for t, v, k, d in extend(b, mode):
                if d == e:
                    todo.append((s, t, x+u, y+v, i+h, j+k, actions+e))
    return ('-',)*7


def pairs():
    rows = [('mode','a','b','ra','rb','xa','xb','force_a','force_b',
             'required_brakes_before_probe','lamp_a','lamp_b')]
    for mode in ('live','edit','once'):
        for n, w in enumerate(HIST):
            for z in HIST[n+1:]:
                rows.append((mode, w, z, history(w, mode)[0], history(z, mode)[0],
                             *separate(w, z, mode)))
    return rows


def difference(key, mode):
    a, b = motion(key), motion(key, mode)
    todo = deque([(1, 1, '')])
    seen = set()
    while todo:
        s, t, w = todo.popleft()
        if (s, t) in seen:
            continue
        seen.add((s, t))
        if s % 2 != t % 2:
            return w
        for x in (0, 1):
            todo.append((a[s][x], b[t][x], w+str(x)))
    return '-'


def short_paths(data):
    scores = [v[1] for v in data['census.csv'][1:]]
    targets = [int(v[0], 16) for v in data['controls.csv'][1:]]
    length = min((START ^ t).bit_count() for t in targets)
    rows = [('goal','order','scores','nondecreasing','dark','light','free','first_gain')]
    for t in targets:
        bits = [i for i in range(16) if bit(START ^ t, i)]
        if len(bits) != length:
            continue
        for order in permutations(bits):
            seq = [START]
            for i in order:
                seq.append(seq[-1] ^ (1 << i))
            gains = [scores[k] for k in seq]
            changes = [next((j for j, k in enumerate(seq) if difference(k, m) != '-'), '-')
                       for m in (0, 1, 'free')]
            rows.append((f'{t:04x}', ''.join(f'{j:x}' for j in order),
                         ' '.join(map(str, gains)), int(gains == sorted(gains)),
                         *changes, next(i for i, v in enumerate(gains) if v > gains[0])))
    return rows


def substitutes(data):
    return {'substitutes.csv': census(), 'pairs.csv': pairs(), 'short.csv': short_paths(data)}


if __name__ == '__main__':
    write(substitutes(first()))
