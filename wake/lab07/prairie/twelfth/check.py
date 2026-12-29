"""Independent material calculation. Does not import any primary model."""
from collections import Counter
from csv import DictReader
from itertools import permutations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
THREE = '012'
PI = tuple(''.join(z) for z in permutations(THREE))
SYMBOLS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'


def get(name):
    with (ROOT/(name+'.tsv')).open() as fp:
        yield from DictReader(fp,delimiter='\t')


def indexed(name,fields):
    result = {}
    for r in get(name):
        k = tuple(r[f] for f in fields.split())
        assert k not in result
        result[k] = r
    return result


def require(row,names,*args):
    for field,value in zip(names.split(),args,strict=True):
        assert str(value)==row[field], (row,field,value)


def pack(h):
    return ''.join(SYMBOLS[i] for i in h)


def unpack(text):
    return tuple(SYMBOLS.index(c) for c in text)


def answer(triple):
    x = min(triple)
    return str(triple.index(x)) if triple.count(x)==1 else '-'


def forward(h):
    return ''.join(answer(h[j:j+3]) for j in (0,3,6))


def backward(h):
    return ''.join(answer(h[j::3]) for j in range(3))


def steps(p,H,i,j,B,w):
    # Use each tick separately. Loose material spills after, not before, a hit.
    # The first pulse of a service sits at its reading instant.
    class Board:
        def __init__(self):
            self.spill = tuple(z+p if z+p<=H else 0 for z in range(H+1))
            self.delay = [tuple(range(H+1))]
            for _ in range(max(i,j,w)):
                self.delay.append(tuple(min(B,max(0,z-1)) for z in self.delay[-1]))
            self.memo = {}

        def slide(self,h,track,pause):
            x = list(h)
            for k in track:
                x[k] = self.spill[x[k]]
            return tuple(map(self.delay[pause].__getitem__,x))

        def operate(self,h,inlet,outlet,arm='both',pause=j):
            key = h,inlet,outlet,arm,pause
            if key not in self.memo:
                start = 3*int(inlet)
                x = self.slide(h,range(start,start+3) if arm in ('both','in') else (),i)
                self.memo[key] = self.slide(x,range(int(outlet),9,3) if arm in ('both','out') else (),pause)
            return self.memo[key]

        def demo(self,pi='012',order='01'):
            a,b = order
            x = self.operate((0,)*9,a,pi[int(a)])
            return self.operate(x,b,pi[int(b)],pause=w)
    return Board()


def given_inputs():
    for p in range(2,17):
        for cap in range(p,3*p+1):
            for i,j in product(range(1,5),range(1,9)):
                yield p,cap,i,j


def direct(p,H,i,j,law):
    # Compute each intersection from its own hit times instead of sliding nine cells.
    left,removed,spilled = [],0,0
    for r,c in product(range(3),repeat=2):
        events = []
        if r!=2:
            events.append((i+j)*r)
        if c!=2:
            events.append((i+j)*c+i)
        last = v = 0
        for t in sorted(events):
            removed += min(v,t-last)
            v = p+max(0,v-(t-last))
            if v>H:
                stay = H if law=='cap' else 0
                spilled += v-stay
                v = stay
            last = t
        dt = 2*i+j-last
        removed += min(v,dt)
        left.append(max(0,v-dt))
    assert sum(left)+removed+spilled==12*p
    return tuple(left),removed,spilled


def first():
    frames = get('initial')
    tally = Counter()
    selected = []
    for law in ('cap','drop'):
        for p,H,i,j in given_inputs():
            r = next(frames)
            h,s,t = direct(p,H,i,j,law)
            require(r,'law p H i j base wear shed',law,p,H,i,j,pack(h),s,t)
            for w in range(7):
                view = tuple(max(0,v-w) for v in h)
                turned = tuple(view[q] for q in (1,0,2,4,3,5,7,6,8))
                a,b,c = forward(view),backward(view),forward(turned)
                assert all(r[name].split(',')[w]==val for name,val in
                           [('rows',a),('cols',b),('swap',c),('stock',str(sum(view)))])
                tally[law,str(w),a,b,c] += 1
                success = law=='drop' and p>2*i+j+w and 2*p-j<=H<2*p-i
                assert (a==THREE)==success
                if success:
                    assert b==THREE and c=='102'
                    selected.append(((p,H,i,j,w),view))
    assert len(selected)==1530 and next(frames,None) is None
    for r in get('counts'):
        n = tally.pop(tuple(r[f] for f in 'law w rows cols swap'.split()))
        require(r,'combinations scenes',n,n*36)
    assert not tally
    return selected


def fixed_orders(selected):
    tests,tail,detail,anyorder = map(get,('orders','tail','steps','arbitrary'))
    active = Counter()
    for (p,H,i,j,w),initial in selected:
        b = steps(p,H,i,j,H,w)
        assert initial==b.demo()
        for arm in ('both','in','out','dry'):
            for order in PI:
                r = next(tests)
                tag = p,H,i,j,w,arm,order
                require(r,'p H i j w arm order',*tag)
                x,history,visited = initial,[],{}
                off,vector = 0,'.'
                while (x,len(history)%3) not in visited:
                    n = len(history)
                    ask = order[n%3]
                    v = forward(x)
                    if not off and v!=THREE:
                        off,vector = n+1,v
                    got = v[int(ask)]
                    if got!=ask:
                        require(r,'status start period','tie' if got=='-' else 'wrong','-','-')
                        break
                    visited[x,n%3] = n
                    history.append(x)
                    x = b.operate(x,ask,got,arm)
                    assert n<50000
                else:
                    at = visited[x,len(history)%3]
                    span = len(history)-at
                    require(r,'status start period','ok',at,span)
                    active[arm] += 1
                    yc = history[at:]
                    require(next(tail),'p H i j w arm order start period allRows allCols equalRows',
                            *tag,at,span,sum(forward(y)==THREE for y in yc),
                            sum(backward(y)==THREE for y in yc),sum(y[:3]==y[3:6]==y[6:] for y in yc))
                    for q,y in enumerate(history):
                        require(next(detail),'p H i j w arm order n cycle h mass query rows cols',
                                *tag,q,int(q>=at),pack(y),sum(y),order[q%3],forward(y),backward(y))
                require(r,'steps firstOff vector end last',len(history),off,vector,pack(x),forward(x))
        z = next(anyorder)
        require(z,'p H i j w status states',p,H,i,j,w,'fixed',0)
        word = z['witness']
        assert any((v*(1+len(word)//3)).startswith(word) for v in PI)
        board = initial
        for a in word[:-1]:
            assert forward(board)[int(a)]==a
            board = b.operate(board,a,a)
        assert forward(board)[int(word[-1])]!=word[-1]
        require(z,'end last',pack(board),forward(board))
    assert not any(next(stream,None) for stream in [tests,tail,detail,anyorder])
    assert active==dict(both=62,out=746)
    print('Direct balances and all 36,720 fixed trajectories checked.',flush=True)


def bound(p,H,i,j,B,w):
    small,large = min(p,B+1),min(H,B+1)
    old = 2*i+j+w
    if small<=old or H<p+small-j or H>=p+small-i:
        return -1
    if large>H-p+min(j,w):
        return 0
    return (small-old-1)//(i+j)


def admissible(word):
    longest = run = 0
    last = ''
    for a in word:
        run = run+1 if a==last else 1
        last = a
        longest = max(longest,run)
    return longest


def failed(b,h,d,r):
    # Validate the strings on the full sheet, then enumerate shorter inputs.
    z = r['prefix']
    w = r['challenge']
    assert admissible(z)==admissible(w)==d+1
    for i,word in enumerate((z,w[:-1])):
        x = h
        for a in word:
            m = forward(x)
            assert m[int(a)]==a and (i or m==THREE)
            x = b.operate(x,a,a)
        require(r,'end' if i else 'off',pack(x))
        v = forward(x)
        assert v!=THREE and (not i or v[int(w[-1])]=='-')
    items = [(h,'')]
    for x,word in items:
        if len(word)<len(z):
            assert forward(x)==THREE
        if len(word)+1>=len(w):
            continue
        for a in THREE:
            more = word+a
            if admissible(more)>d+1:
                continue
            assert forward(x)[int(a)]==a
            items.append((b.operate(x,a,a),more))


def brushing():
    grid,proof = get('brush'),get('limits1')
    total = 0
    groups = []
    count = Counter()
    effect = Counter()
    for p,H,i,j in given_inputs():
        r = next(grid)
        require(r,'p H i j',p,H,i,j)
        assert len(r['board'])==len(r['demand'])==7*H and r['board']==r['demand']
        for B in range(1,H+1):
            for w in range(7):
                d = bound(p,H,i,j,B,w)
                mark = r['board'][7*B-7+w]
                assert mark==('.' if d<0 else SYMBOLS[d]),(p,H,i,j,B,w,d,mark)
                total += 1
                count[d] += 1
                if B<H:
                    effect[r['board'][-7+w]!='.',d>=0] += 1
                if d<0:
                    continue
                spec = p,H,i,j,B,w
                test = next(proof)
                b = steps(*spec)
                h = b.demo()
                require(test,'p H i j B w h R U',*spec,pack(h),d,d)
                assert forward(h)==backward(h)==THREE
                failed(b,h,d,test)
                for n in range(1,d+1):
                    groups.append((spec,n))
    assert total==1400000 and next(grid,None) is next(proof,None) is None
    assert count=={-1:1378548,0:21285,1:146,2:20,3:1}
    assert effect=={(False,False):1299608,(False,True):2276,(True,False):16630,(True,True):17646}
    assert len(groups)==189
    print('Analytical bound checked for every brush setting, with 21,452 pairs of failure words.',flush=True)
    return groups


def inspect():
    fixed_orders(first())
    return brushing()
