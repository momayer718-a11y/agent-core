"""Find a common sequence of ordinary rounds, or exhibit an obstruction."""
from array import array
from collections import deque
from limits import canonical
from returns import rides,GUIDES,ORDERS,digits
from springs import Springs
from yard import csv,yard

SEARCH = 2_000_000
BOUND = 4096


def starts(m):
    s0 = m.mask << m.d
    origin = set()
    for state in range(m.mask+1):
        seen = m.options(state|s0)[0][0]
        if m.read[state]!=m.read[seen&m.mask]:
            origin.update(q for q,_ in m.options(seen))
    return origin


def closure(origin,car):
    agenda = sorted(origin)
    found = set(agenda)
    rows = {}
    for u in agenda:
        row = []
        for i,j,k in ORDERS:
            v = car(car(car(u,i)[0],j)[0],k)[0]
            row.append(v)
            if v not in found:
                found.add(v)
                agenda.append(v)
        rows[u] = row
    labels = array('I',sorted(found))
    index = {x:i for i,x in enumerate(labels)}
    edges = tuple(array('I',(index[rows[x][k]] for x in labels)) for k in range(6))
    return labels,edges


class Board:
    def __init__(self,name,origin,car):
        self.name = name
        self.n0 = len(origin)
        self.labels,self.edges = closure(origin,car)
        self.n = len(self.labels)
        self.alive = range(self.n)
        self.note = ('-',)*3
        self.status = 'pending' if self.n>1 else 'merged'
        states = self.alive
        for column in self.edges:
            states = {column[s] for s in states}
        self.fixed = len(states)

    def flags(self):
        return (*self.name,self.n0,self.n,self.fixed,len(self.alive),self.status,*self.note)


def build():
    for L in (3,4):
        tables = yard(L)
        for g in (2,3):
            for r in range(2**L):
                m = Springs(L,g,canonical(r,L),tables)
                origin = starts(m)
                for guide in GUIDES:
                    car = rides(m,guide)
                    yield Board((L,g,r,digits(guide)),origin,car)
                    car.cache_clear()
                m.options.cache_clear()


def pair_search(board):
    a,b = sorted(board.alive)[:2]
    start = a,b
    queue = deque([start])
    source = {start:None}
    while queue:
        u,v = z = queue.popleft()
        for k,col in enumerate(board.edges):
            x,y = col[u],col[v]
            if x==y:
                path = [k]
                while source[z] is not None:
                    z,k = source[z]
                    path.append(k)
                return path[::-1]
            new = (x,y) if x<y else (y,x)
            if new not in source:
                if len(source)>=SEARCH:
                    board.status = 'pair_limit'
                    board.note = board.labels[a],board.labels[b],len(source)
                    return []
                source[new] = (z,k)
                queue.append(new)
    board.status = 'distinct'
    board.note = board.labels[a],board.labels[b],len(source)
    return []


def common(boards):
    active = [b for b in boards if b.n>1]
    history = []
    while active and len(history)<BOUND:
        before = sum(len(b.alive) for b in active)
        sizes = [sum(len({b.edges[k][u] for u in b.alive}) for b in active) for k in range(6)]
        take = [sizes.index(min(sizes))]
        kind = 'greedy'
        if min(sizes)==before:
            kind = 'pair'
            take = pair_search(active[0])
            if not take:
                active.pop(0)
                continue
        for k in take[:BOUND-len(history)]:
            rest = []
            for b in active:
                col = b.edges[k]
                b.alive = {col[u] for u in b.alive}
                if len(b.alive)==1:
                    b.status = 'merged'
                else:
                    rest.append(b)
            active = rest
            total = sum(len(b.alive)-1 for b in active)
            history.append((len(history)+1,digits(ORDERS[k]),kind,len(active),total))
    for b in active:
        b.status = 'word_limit'
    return history


def run():
    boards = list(build())
    assert len(boards)==1728
    word = common(boards)
    return {
        'erasure.csv':csv('round,order,choice,remaining,excess',word),
        'boards.csv':csv('L,g,rest_phase,guide,initial,closure,fixed,left,status,state1,state2,search',
                         (b.flags() for b in boards))}


if __name__=='__main__':
    print(run()['erasure.csv'])
