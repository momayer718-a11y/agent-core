"""Repeat the open witness and compare two possible first crossings."""
from pathlib import Path
from itertools import product
from counts import graphs
from opening import word


def repeat(h):
    print('blocks A B cut0 cut1 states0 states1', file=h)
    for m in range(1, 33):
        routes = []
        n = 4*m
        for seq in ('bCaBdAcBd','dBbBdAaCc'):
            cells = list('1100'*m)
            states = []
            logs, net = [0]*(2*n), [0]*n
            for letter in seq:
                b = letter.islower()
                for j in range(m):
                    i = ord(letter.lower())-97 + 4*j
                    window = ''.join(cells[q % n] for q in range(i-1,i+3))
                    if b:
                        assert window in ('1100','0011')
                    else:
                        assert window[1:3] == ('01' if i % 4 == 3 else '10')
                    net[i] += 1 if cells[i] == '1' else -1
                    logs[i+n*b] += 1
                    l = (i+1) % n
                    cells[l],cells[i] = cells[i],cells[l]
                assert ''.join(cells) == ''.join(cells[:4])*m
                states.append(''.join(cells[:4]))
            assert states[-1] == '1010'
            routes.append((logs,net,','.join(states)))
        a, b = routes
        assert a[0] == b[0] and all(u-v == 2 for u,v in zip(a[1],b[1]))
        print(m, sum(a[0][:n]), sum(a[0][n:]), a[1][0], b[1][0], a[2], b[2], file=h)


def network():
    g = graphs('+++++++-')[4]
    out = {}
    for x, a, b in product(g, range(8), range(8)):
        links = out[x,a,b] = []
        for k in (a, 8+b):
            y, d = next(((y,d) for y,j,d in g[x] if j == k), (x,0))
            z = y, (a+(k<8)) % 8, (b+(k>=8)) % 8
            # + class needs B at 1 and 5 before the respective traps open.
            # - class needs B at 7 opening both at once.
            mode = 'both'
            if (x & 192 == 0 and y & 192) or (x & 3 == 3 and y & 3 != 3):
                mode = 'plus' if k in (9,13) else 'minus' if k == 15 else 'neither'
            links.append((z, k if d else None, mode))
    return out


def travel(g, start, mode):
    queue, paths = [start], {start: ''}
    for z in queue:
        for w, (y, k, flag) in zip('AB',g[z]):
            if flag in ('both',mode) and y not in paths:
                paths[y] = paths[z]+w
                queue.append(y)
    return paths


def reach(h):
    g = network()
    print('start A0 B0 states0 states1 exits0 exits1 common',file=h)
    for x,a,b in sorted(g):
        if x & 3 != 3 or x & 192:
            continue
        paths = [travel(g,(x,a,b),mode) for mode in ('plus','minus')]
        ends = [{v for v in p if v[0]&3 != 3 and v[0]&192} for p in paths]
        print(word(x,8),a,b,*map(len,paths),*map(len,ends),len(ends[0]&ends[1]),file=h)


if __name__ == '__main__':
    with Path('copies.txt').open('x') as f:
        repeat(f)
    with Path('reach.txt').open('x') as f:
        reach(f)
