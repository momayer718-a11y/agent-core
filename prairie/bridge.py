"""Probe a bounded input/output interpretation of ordinary patches."""
from pulse import N, STEPS, Random, pulse


def patches(seed):
    rng = Random(seed)
    field = [rng.choice((-1, 1)) for _ in range(N*N)]
    for _ in range(128):
        pulse(field, (rng.randrange(N), rng.randrange(N), rng.randrange(4)))
    for y in range(0, N, 4):
        for x in range(0, N, 4):
            g = [field[i*N+x:i*N+x+4] for i in range(y, y+4)]
            for corner in range(4):
                yield x, y, corner, tuple(v for row in g for v in row)
                g = list(zip(*g))[::-1]


def read(block, bit, live):
    cells = list(block)
    x = y = 0
    d = bit
    for _ in range(32):
        i = x + y*4
        d = (d + cells[i]) % 4
        if live:
            cells[i] *= -1
        dx, dy = STEPS[d]
        x, y = x + dx, y + dy
        if x < 0 or x >= 4:
            return int(x >= 4), tuple(cells)
        if y < 0 or y >= 4:
            break
    return None, tuple(cells)


def test(block, live):
    gate = tuple(read(block, b, live)[0] for b in (0, 1))
    if set(gate) != {0, 1}:
        return '-', '-'
    # Breadth-first traversal. A failed prefix defeats every extension.
    states = {block: ''}
    for _ in range(8):
        following = {}
        for state, prefix in states.items():
            for b in (0, 1):
                result, changed = read(state, b, live)
                word = prefix + str(b)
                if gate[b] != result:
                    return str(gate[0])+str(gate[1]), word
                following.setdefault(changed, word)
        states = following
    return str(gate[0])+str(gate[1]), 'ok'


if __name__ == '__main__':
    print('seed','x','y','corner','live','bad_prefix','fixed','fixed_bad',sep='\t')
    for seed in range(7100, 7164):
        for x, y, corner, block in patches(seed):
            print(seed,x,y,corner,*test(block,True),*test(block,False),sep='\t')
