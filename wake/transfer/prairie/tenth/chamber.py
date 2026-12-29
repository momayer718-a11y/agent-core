"""One carrier at a time. Internal address: 4 * site + incoming side N,E,S,W."""
from functools import cache

A = 19
N = 1 << 16
DEADLINE = 32
GAP = 1 << 24


def move(exit_side):
    cell, face = divmod(exit_side, 4)
    y,x = divmod(cell, 4)
    y += (-1,0,1,0)[face]
    x += (0,1,0,-1)[face]
    if min(x,y)<0 or max(x,y)>=4:
        return exit_side
    return 4*(4*y+x) + (face^2)


WALL = tuple(i for i in range(64) if move(i)==i)


@cache
def kernel(doors):
    assert set(doors)<=set(WALL)
    return tuple(-i-1 if i in doors else move(i) for i in range(64))


def shot(board, entry=A, doors=(A,), flip=True):
    """Return time, board at exit and exit address. -1 = trapped, -2 = capped."""
    hops = kernel(doors)
    assert entry in doors and 0<=board<N
    side = entry
    limit = 64*N if flip else 64
    seen = set()
    for time in range(1,limit+1):
        state = (board<<6) + side
        if state in seen:
            return -1,board,-1
        seen.add(state)
        mask = 1<<(side>>2)
        out = side ^ (3 if board&mask else 1)
        if flip:
            board ^= mask
        side = hops[out]
        if side<0:
            return time,board,-side-1
    return (-1 if (board<<6)+side in seen else -2),board,-1


def csv_text(rows):
    return ''.join(','.join(map(str,r))+'\n' for r in rows)


def one():
    # Index the complete deterministic response law. Healthy catches and idle time are identity.
    response = [shot(b) for b in range(N)]
    frozen = [shot(b,flip=False) for b in range(N)]
    rows = [('board','after','after2','first','second','control','erase','copy','frozen')]
    for b,(t,c,exit_side) in enumerate(response):
        ft,fc,fe = frozen[b]
        assert fc==b
        if t<=0:
            rows.append((b,'-','-',t,'-','-','-','-',ft))
            continue
        assert exit_side==A and t<GAP
        trained = response[c]
        control = response[b]
        # Reset every changed orientation, or transfer exactly those changes.
        erase = response[c^(b^c)]
        copy = response[b^(b^c)]
        assert erase==control and copy==trained and frozen[fc]==frozen[b]
        u,d,_ = trained
        rows.append((b,c,d if u>0 else '-',t,u,control[0],erase[0],copy[0],ft))
    return rows


if __name__=='__main__':
    from collections import Counter
    from pathlib import Path
    table = one()
    text = csv_text(table)
    print(len(text))
    if len(text)<3900000:
        Path('one.csv').write_text(text)
    a = table[1:]
    print('unreturned',sum(r[3]<=0 for r in a))
    print('distinct after',len({r[1] for r in a}))
    print('change',Counter((r[4]>r[3])-(r[4]<r[3]) for r in a))
    print('deadlines',Counter((r[3]<=DEADLINE,r[4]<=DEADLINE) for r in a))
    print('totals',*[sum(row[i] for row in a) for i in range(3,9)])
    print('range',min(r[3] for r in a),max(r[3] for r in a))
    print('first cases',a[:4])
