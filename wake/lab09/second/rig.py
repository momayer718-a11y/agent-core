"""Two synchronous cells. Only the recorder sees the stimulus."""
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRAIN = range(1, 17)
TEST = range(101, 165)
WIRES = ('01', '11', '00')
ATOMS = tuple(k + side for k in 'SMFX' for side in '01')
PAIRS = tuple(op for i, j in ('01', '10') for op in
              (f'S{i}+F{i}', f'M{i}+F{i}', f'S{i}+M{j}', f'X{i}+M{j}'))
OPS = ATOMS + PAIRS


def bits(seed):
    deck = list(range(256))
    random.Random(909).shuffle(deck)
    return format(deck[seed - 1], '08b')


def run(stimulus, wire, op=''):
    """Return both output strings plus a replayable trace for each tick."""
    active = set(op.split('+'))
    cells = stimulus[:2]
    result = ['', '']
    trace = []
    for tick in range(3):
        tape = stimulus[2 + 2*tick:4 + 2*tick]
        reads, inputs, writes, after = '', '', '', ''
        for i, side in enumerate('01'):
            s = 0 if 'S'+side in active else int(cells[int(wire[i])])
            m = 0 if 'M'+side in active else int(tape[i])
            v = int(s != m) if 'X'+side in active else s ^ m
            reads += str(s)
            inputs += str(m)
            writes += str(v)
            after += cells[i] if 'F'+side in active else str(v)
            result[i] += str(v)
        trace.append([cells, reads, inputs, writes, after])
        cells = after
    return result, trace


def delta(base, actual):
    return ''.join(str(int(a != b)) for a, b in zip(base, actual, strict=True))


def training():
    rows = []
    for seed in TRAIN:
        x = bits(seed)
        base = run(x, '01')[0]
        rows.append({a: delta(base, run(x, '01', a)[0]) for a in ATOMS})
    return rows
