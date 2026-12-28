"""Finite pulse scattering. No model, controller or external state."""
from random import Random

N = 24
STEPS = ((1, 0), (0, 1), (-1, 0), (0, -1))
BANDS = ((0, 64), (64, 448), (448, 512))


def pulse(field, source, write=True, trace=None):
    x, y, direction = source
    for _ in range(32):
        i = x + y*N
        direction = (direction + field[i]) % 4
        if write:
            field[i] *= -1
        dx, dy = STEPS[direction]
        x, y = (x + dx) % N, (y + dy) % N
        if trace is not None:
            trace.append((x, y, direction))
    return x, y, direction


def distance(a, b):
    return sum(x != y for x, y in zip(a, b, strict=True))


def trial(seed):
    rng = Random(seed)
    field = [rng.choice((-1, 1)) for _ in range(N*N)]
    incoming = [(rng.randrange(N), rng.randrange(N), rng.randrange(4))
                for _ in range(641)]
    for source in incoming[:128]:
        pulse(field, source)
    x, y, d = incoming[128]
    left, right = field.copy(), field.copy()
    pulse(left, (x, y, d))
    pulse(right, (x, y, (d + 2) % 4))
    yield seed
    yield distance(left, right)
    for mode in ('live', 'fixed', 'reset'):
        a, b = (field.copy(), field.copy()) if mode == 'reset' else (left.copy(), right.copy())
        diff = [pulse(a, s, mode != 'fixed') != pulse(b, s, mode != 'fixed')
                for s in incoming[129:]]
        if mode == 'reset' and (any(diff) or a != b):
            raise ValueError(seed)
        for start, end in BANDS:
            yield sum(diff[start:end])
        yield distance(a, b)


def table():
    cols = ['seed', 'initial'] + [m+'_'+k for m in ('live','fixed','reset')
                                  for k in ('early','mid','late','cells')]
    yield '\t'.join(cols)
    for seed in range(6100, 6164):
        yield '\t'.join(map(str, trial(seed)))


if __name__ == '__main__':
    print(*table(), sep='\n')
