"""A reversible mirror board, powered carts and edge films. Standard library only."""
from collections import Counter
from pathlib import Path
import csv
import io
import sys
from random import Random

ROOT = Path(__file__).resolve().parent
X,Y,K = 0,1,36
HEIGHTS = (8,16,24,32,64)
N = 8


def emit(name,fields,rows):
    buf = io.StringIO()
    csv.writer(buf,lineterminator='\n').writerows([fields.split(), *rows])
    content = buf.getvalue().encode()
    p = ROOT/name
    if sys.argv[1:]==["--write"]:
        with p.open('xb') as f:
            f.write(content)
    elif sys.argv[1:]:
        raise SystemExit("No arguments compare. --write creates new files only.")
    if content!=p.read_bytes():
        raise ValueError(name)
    print(name,len(rows),"rows",len(content),"bytes",flush=True)


def setup(seed,n=N):
    rng = Random(seed)
    return rng.getrandbits(n*n),rng.randrange(4*n*n)


def make_table(n):
    table = []
    for a in range(n*n):
        r,c = divmod(a,n)
        near = (r*n+(c+1)%n, ((r+1)%n)*n+c, r*n+(c-1)%n, ((r-1)%n)*n+c)
        for d in range(4):
            table.append(tuple(near[d^mask]*4+(d^mask) for mask in (3,1)))
    return table


NEXT = make_table(N)


def cycle(board,start,table=NEXT):
    seq = []
    z = start
    while True:
        seq.append(z)
        z = table[z][(board>>(z//4))&1]
        if z==start:
            return seq
        assert len(seq)<len(table)


def route(seq):
    return [min(a//4,b//4)*64+max(a//4,b//4)
            for a,b in zip(seq,seq[1:]+seq[:1],strict=True)]


def observe(path):
    visits = [t+1 for t,k in enumerate(path) if k==1]
    if not visits:
        return len(path),0,0
    gap = max(b-a for a,b in zip(visits,visits[1:]+[visits[0]+len(path)],strict=True))
    return len(path),visits[0],gap


def keeps(trip,h):
    return int(0<trip[1]<=h and trip[2]<=h)


def snapshot(seed):
    board,start = setup(seed)
    old = cycle(board,start)
    posts = {s//4 for s in old}
    paths = [route(old)]+[route(cycle(board^(1<<v),start)) for v in (Y,X,K)]
    a,b = map(set,paths[:2])
    trips = tuple(observe(r) for r in paths)
    row = (seed,f'{board:016x}',start,int(X in posts),int(Y in posts),
           *(v for t in trips for v in t),len(a-b),len(b-a))
    return row,trips


def main():
    rows = []
    counts = {h:Counter() for h in HEIGHTS}
    examples = []
    for seed in range(240000,256384):
        row,trips = snapshot(seed)
        rows.append(row)
        for h,c in counts.items():
            keep,y,x,k = (keeps(t,h) for t in trips)
            never = trips[0][1]==0
            n = never and y
            c['unseen'] += never
            c['no_ends'] += row[3]+row[4]==0
            c['initial'] += keep
            c['after'] += y
            c['new'] += n
            c['new_neither'] += n and not x and not k
            c['new_away'] += n and row[3]+row[4]==0
            c['new_x'] += never and x
            c['new_k'] += never and k
            c['loss'] += keep and not y
            c['gain'] += y and not keep
            if n and not x and not k and h==24 and len(examples)<3:
                examples.append(row)
    for h,c in counts.items():
        print(h,dict(c))
    print("first examples",examples)
    cols = ' '.join(f'{a}_{b}' for a in ('old','y','x','k') for b in ('period','first','gap'))
    emit('world.csv','seed board state at_x at_y '+cols+' missed added',rows)


if __name__=='__main__':
    main()
