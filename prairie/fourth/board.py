"""Reproduce the third batch gate board; compare secondary functions. Python 3.14."""
import csv
import io
import subprocess
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
OLD = '327f85ff8f26e3c28333158d0f93f6cc82402ccd:wake/lab10/prairie/third/'
KEY = '.LRaAbBcCmM'
GOAL = '00010111'
PORTS = {'W': 41, 'N': 10, 'E': 59, 'S': 88}  # 4*cell + incoming direction


def transition(x, state, gate):
    cell, facing = divmod(state, 4)
    if gate < 3:
        rotation = (0, -1, 1)[gate]
    else:
        bit, inv = divmod(gate-3, 2)
        val = (x >> 2, x >> 1 & 1, x & 1, int(GOAL[x]))[bit]
        rotation = 1 if val ^ inv else -1
    d = (facing + rotation) % 4
    row, col = divmod(cell, 5)
    if (row == 0, col == 4, row == 4, col == 0)[d]:
        return -1 - int(d in (1, 2))
    return 4 * (cell + (-5, 1, 5, -1)[d]) + d


NEXT = [[[transition(x, s, g) for g in range(11)] for s in range(100)]
        for x in range(8)]


def score(board, fee):
    total = 0
    for x, table in enumerate(NEXT):
        s = 41
        while s >= 0:  # for fixed input local turns are invertible, no reachable loop
            gate = board[s >> 2]
            total -= 1 + (fee if gate >= 9 else 0)
            s = table[s][gate]
        total += 100 * (-s-1 == int(GOAL[x]))
    return total


def search(seed, fee):
    rng = Random(seed)
    initial = rng.choices(range(11), k=25)
    b, neutral = list(initial), list(initial)
    best = score(b, fee)
    for _ in range(4096):
        i, shift = rng.randrange(25), rng.randrange(1, 11)
        neutral[i] = (neutral[i] + shift) % 11
        prev = b[i]
        b[i] = (prev + shift) % 11
        candidate = score(b, fee)
        if candidate >= best:
            best = candidate
        else:
            b[i] = prev
    shuffled = list(b)
    Random(seed+900000).shuffle(shuffled)
    return [initial, b, neutral, shuffled]


def probe(board, port):
    out, reads, paths = '', 0, []
    for table in NEXT:
        s = PORTS[port]
        path = []
        while s >= 0:
            i = s // 4
            path.append(i)
            g = board[i]
            reads += g >= 9
            s = table[s][g]
        out += str(-1-s)
        paths.append(path)
    return out, reads, paths


def qualifies(out, reads):
    return reads == 0 and out not in (GOAL, GOAL[::-1]) and all(
        any(out[i] != out[i ^ b] for i in range(8)) for b in [4, 2, 1])


def reference():
    def rows(name):
        raw = subprocess.check_output(['git', '-C', str(ROOT), 'show', OLD+name+'.csv'])
        return csv.DictReader(raw.decode().splitlines())
    boards = {(int(r['seed']), int(r['fee'])): r['board']
              for r in rows('boards') if r['trial'] == '4096'}
    ports = {(int(r['seed']), int(r['fee']), r['port']): r for r in rows('ports')}
    return boards, ports


def make():
    boards, ports = reference()
    doors, routes = io.StringIO(), io.StringIO()
    row = csv.writer(doors, lineterminator='\n').writerow
    step = csv.writer(routes, lineterminator='\n').writerow
    row('seed arm board W w_reads w_cells N n_reads E e_reads S s_reads extra contained'.split())
    step('seed fee port out private_cells complete_inputs edits changed first_change paths'.split())

    def record(seed, arm, board, old_fee=None):
        name = ''.join(KEY[g] for g in board)
        if old_fee is not None:
            assert boards[seed, old_fee] == name
        west = probe(board, 'W')
        used = set().union(*west[2])
        fields = [seed, arm, name, *west[:2], len(used)]
        found, contained = '', ''
        for port in 'WNES':
            out, reads, paths = probe(board, port)
            if old_fee is not None:
                ref = ports[seed, old_fee, port]
                assert out == ref['output']
                assert reads == sum(map(int, ref['reads'].split(':')))
                assert list(map(len, paths)) == list(map(int, ref['steps'].split(':')))
            if port == 'W':
                continue
            fields.extend((out, reads))
            if not qualifies(out, reads):
                continue
            found += port
            private = sorted(set().union(*paths) - used)
            if not private:
                contained += port
            if old_fee is None:
                continue
            changed = 0
            witness = ''
            for i in sorted(set(range(25)) - used):
                for g in range(11):
                    if g == board[i]:
                        continue
                    m = board.copy()
                    m[i] = g
                    assert probe(m, 'W') == west
                    new = probe(m, port)[0]
                    if new != out:
                        changed += 1
                        if not witness:
                            witness = f'{i}:{KEY[board[i]]}>{KEY[g]}:{new}'
            step([seed, old_fee, port, out, ' '.join(map(str, private)),
                  sum(set(path) <= used for path in paths), 10*(25-len(used)),
                  changed, witness, '/'.join(' '.join(map(str, p)) for p in paths)])
        row(fields + [found, contained])

    for seed in range(42000, 42032):
        for fee in (12, 0):
            record(seed, 'old'+str(fee), search(seed, fee)[1], fee)
    assert len(routes.getvalue().splitlines()) == 5
    print('Original 64 end boards and four hits agree.', flush=True)
    for seed in range(61000, 61512):
        for arm, b in zip(['start', 'fee', 'all', 'shuffle'], search(seed, 12), strict=True):
            record(seed, arm, b)
    return {'doors.csv': doors.getvalue(), 'routes.csv': routes.getvalue()}


if __name__ == '__main__':
    import sys
    if not __debug__ or sys.argv[1:] not in ([], ['--write']):
        raise SystemExit('python3.14 -B board.py [--write]')
    for file, data in make().items():
        path = ROOT / file
        if sys.argv[1:]:
            with path.open('xb') as stream:
                stream.write(data.encode())
        assert path.read_bytes() == data.encode(), file
        print(file, len(data.splitlines())-1, 'rows')
