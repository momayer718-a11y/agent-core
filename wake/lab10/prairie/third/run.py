"""Deterministic board search. Input order is 000 through 111."""
import csv
import io
from random import Random
from pathlib import Path

KEY = '.LRaAbBcCmM'
PORT = dict(W=(10,1), N=(2,2), E=(14,3), S=(22,0))
TARGET = '00010111'


def simulate(board, port='W'):
    out, steps, reads = [], [], []
    for x in range(8):
        i, d = PORT[port]
        bits = (x >> 2, x >> 1 & 1, x & 1, int(TARGET[x]))
        count = 0
        for t in range(1, 101):
            gate = board[i]
            if gate >= 3:
                count += gate >= 9
                j, inv = divmod(gate - 3, 2)
                turn = 1 if bits[j] ^ inv else -1
            else:
                turn = (0,-1,1)[gate]
            d = (d + turn) % 4
            if (i < 5, i % 5 == 4, i >= 20, i % 5 == 0)[d]:
                out.append('0110'[d])
                break
            i += (-5,1,5,-1)[d]
        else:
            out.append('X')
        steps.append(t)
        reads.append(count)
    return ''.join(out), steps, reads


def evaluate(board, fee):
    y, steps, reads = simulate(board)
    hits = sum(a == b for a,b in zip(y,TARGET))
    return 100*hits - sum(steps) - fee*sum(reads), hits, sum(reads)


def generate():
    tables = {}
    def table(name, titles):
        buf = tables[name+'.csv'] = io.StringIO()
        write = csv.writer(buf, lineterminator='\n').writerow
        write(titles.split())
        return write
    snap = table('boards','seed fee trial board score hits reads accepted first')
    probe = table('ports','seed fee port output steps reads')
    mix = table('shuffle','seed successes outcomes')
    for seed in range(42000,42032):
        rng = Random(seed)
        initial = rng.choices(range(11), k=25)
        edits = [(rng.randrange(25),rng.randrange(1,11)) for _ in range(4096)]
        for fee in (12,0):
            b = initial.copy()
            state = evaluate(b,fee)
            accepted, first = 0, -1
            for t in range(4097):
                if t:
                    i, shift = edits[t-1]
                    old = b[i]
                    b[i] = (old + shift) % 11
                    new = evaluate(b,fee)
                    if new[0] >= state[0]:
                        state = new
                        accepted += 1
                    else:
                        b[i] = old
                if first < 0 and state[1:] == (8,0):
                    first = t
                if t % 256 == 0:
                    snap([seed,fee,t,''.join(KEY[k] for k in b),*state,accepted,first])
                    accepted = 0
            for port in (*PORT,'cut'):
                y,s,r = (simulate(b,port) if port != 'cut' else
                         simulate([0 if k >= 9 else k for k in b]))
                probe([seed,fee,port,y,*(':'.join(map(str,v)) for v in (s,r))])
            if fee and state[1:] == (8,0):
                draw = Random(seed+100000)
                stream = ''
                for _ in range(128):
                    other = b[:10]+b[11:]
                    draw.shuffle(other)
                    other.insert(10,b[10])
                    stream += str(int(evaluate(other,fee)[1:] == (8,0)))
                mix([seed,stream.count('1'),stream])
    return {k:v.getvalue() for k,v in tables.items()}


if __name__ == '__main__':
    for name, data in generate().items():
        with Path(name).open('x') as f:
            f.write(data)
