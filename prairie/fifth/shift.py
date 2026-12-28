"""Cars are ordinary southbound cars, one in each column."""
from collections import Counter
from contact import demand, emit, geometry, move, rotate, table

ARMS = ('both','lights','cars','rotated')


def lanes(n, positions, phase, arm, tape=None, trace=None):
    row, _, _, _, offset = geometry(n)
    board = sum(1 << (n*r+c) for c, r in enumerate(positions))
    lamps = row*phase
    first = [0 if r == 0 else -1 for r in positions]
    unseen = row & ~board
    gates = []
    stable = -1
    speed = 0
    for tick in range(1, 4*n+1):
        if arm == 'rotated':
            gate = rotate(tape[tick-1], n, 1)
        else:
            edits = demand(n, lamps)
            if arm != 'lights':
                edits &= ~board
            lamps ^= edits
            if stable < 0 and not demand(n, lamps):
                stable = tick
            gate = edits if arm != 'cars' else 0
        gates.append(gate)
        _, board, k = move(n, 0, board, gate)
        if trace is not None:
            trace.append((lamps, gate, board, k))
        hit = board & unseen
        unseen ^= hit
        while hit:
            low = hit & -hit
            first[low.bit_length()-1] = tick
            hit ^= low
        if tick > 3*n:
            speed += k
    assert board.bit_count() == n
    if arm == 'rotated':
        stable = lamps = ''
    return (first, stable, lamps, speed), gates


def pattern(n, c):
    return [(i-c)%n+1 if i != c else 0 for i in range(n)]


def generate():
    for n in range(5, 41):
        for phase in (0, 1):
            for c in range(-1, n):
                position = [0 if i == c else n-1 for i in range(n)]
                record = None
                for arm in ARMS:
                    (first, settled, lamps, last), gates = lanes(n, position, phase, arm, record)
                    if arm == 'both':
                        record = gates
                    if c == -1:
                        check = all(t == -1 for t in first)
                    elif arm == 'cars':
                        check = all(t == 1 for t in first if t != 0)
                    elif arm == 'lights':
                        check = all(t == -1 for t in first if t != 0)
                    else:
                        check = first == pattern(n,c)
                    yield (n, phase, c, arm, settled, lamps, last, int(check), ' '.join(map(str, first)))


if __name__ == '__main__':
    rows = list(generate())
    emit('shift.csv', table('n phase lead arm settled final_lamps last_moves match first', rows))
    print(Counter((p,c<0,a,ok) for n,p,c,a,t,j,k,ok,x in rows))
    print('both', Counter((p,t>0,k==n*n) for n,p,c,a,t,j,k,ok,x in rows if a=='both' and c>=0))
