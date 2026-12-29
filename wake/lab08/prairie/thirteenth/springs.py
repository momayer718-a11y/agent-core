"""Aging switches. The only input to an installed yard is a lane or an idle tick."""
from collections import Counter
from functools import cache
from limits import canonical
from yard import yard, csv, show

H = 6
LEVELS = ('worlds','unique','bits','ages','reset_D','reset_all','full','next_any','next_all')
CLAIMS = ('old','other')


class Springs:
    """Packed fields: position and masks for idle ages zero, one and (if g=3) two."""
    def __init__(self,L,g,rest,tables):
        self.L = L
        self.g = g
        self.rest = rest
        self.exits,step = tables
        self.read = [row[0] for row in self.exits]
        self.d = d = 2*L
        self.mask = mask = (1<<d)-1

        @cache
        def options(state):
            s = state & mask
            u = (state>>d) & mask
            v = (state>>(2*d)) & mask
            result = []
            for after in (*step[s],s):
                used = after^s
                one = u & ~used
                two = v & ~used if g==3 else 0
                drop = mask ^ (used | one | two)
                pos = after ^ ((after^rest) & drop)
                nxt = pos | (used<<d) | (one<<(2*d)) | (two<<(3*d))
                result.append((nxt,drop))
            return result

        self.options = options

    def plane(self,D):
        return sum(D << (k*self.d) for k in range(1+self.g))

    def setup(self,p):
        a = canonical(p,self.L)
        root = a | (self.mask<<self.d)
        survey = self.options(root)[0][0]
        b = self.read[survey&self.mask]
        D = self.options(survey)[0][0]>>self.d & self.mask
        shots = tuple(q for q,r in self.options(survey))
        assert not (shots[0]^shots[4]) & ~self.plane(D)
        assert self.read[a]==0
        return b,D,shots

    def ages(self,frame):
        flags = [(frame>>(k*self.d)) & self.mask for k in range(1,self.g+1)]
        return tuple(next((a for a,m in enumerate(flags) if m>>i&1),self.g)
                     for i in range(self.d))


def season(L,g,tables):
    size = 4**L
    mask = size-1
    exits,step = tables
    read = [a[0] for a in exits]
    add = [2**L*3**(H-h) for h in range(H+1)]
    bins = {(h,c,r):[0]*len(LEVELS) for h in range(H+1) for c in CLAIMS for r in (0,1)}
    samples = {}
    bills = Counter()
    starts = 0

    def visit(f,x,y,z,n,fell,down,h,word,moved):
        # Only the exit reached by F can advance. Every other target
        # is still included at level zero in the denominators below.
        j = read[f&mask]
        level = 0
        keep = []
        a,b1,c,u = read[x&mask],read[y&mask],read[z&mask],read[n&mask]
        if j not in (bad,e,a,b1,c,u):
            level = 1
            if not (f^n)&D:
                level = 2
                if not (f^n)&area:
                    level = 3
                    if fell&down&D==D:
                        level = 4
                        if fell&down==mask:
                            level = 5 + (read[rest]!=j)
        if level:
            name = 'old' if j==0 else 'other'
            count = bins[h,name,int(read[rest]==j)]
            weight = add[h]
            for k in range(1,level+1):
                count[k] += weight
            if level==6:
                for lane in (1,2,3):
                    uf = opts(f)[lane][0]
                    vn = opts(n)[lane][0]
                    if ((uf^vn)&area or read[uf&mask]!=j or read[vn&mask]==j):
                        continue
                    if all(read[opts(state)[lane][0]&mask]!=j for state in (x,y,z)):
                        keep.append(lane)
                count[7] += weight*bool(keep)
                count[8] += weight*(len(keep)==3)
                bills[h,name,moved,len(keep)] += weight
            key = h,name,level,len(keep)
            value = p,rest,word or '-',j,bad,e,D,f&mask,n&mask,u,show((a,b1,c)),fell,down,moved,show(keep) or '-'
            if key not in samples or value<samples[key]:
                samples[key] = value
        if h==H:
            return
        left,r1,r2,r3,right = opts(f),opts(x),opts(y),opts(z),opts(n)
        for i in (1,2,3):
            uf,qf = left[i]
            vn,qn = right[i]
            visit(uf,r1[i][0],r2[i][0],r3[i][0],vn,
                  fell|qf if h+1>=g else 0, down|qn if h+1>=g else 0,
                  h+1,word*10+i,moved+(exits[f&mask][i]!=exits[n&mask][i]))

    for rest in range(size):
        machine = Springs(L,g,rest,tables)
        opts = machine.options
        for p in range(2**L):
            bad,D,shots = machine.setup(p)
            if bad==0:
                continue
            starts += 2**L
            area = machine.plane(D)
            e = read[shots[0]&mask]
            for j in range(4):
                if j==bad:
                    continue
                c = 'old' if not j else 'other'
                for h in range(H+1):
                    bins[h,c,int(read[rest]==j)][0] += add[0]
            visit(*shots,0,0,0,0,0)
        opts.cache_clear()

    rows = []
    for h in range(H+1):
        for c in CLAIMS:
            combined = [x+y for x,y in zip(bins[h,c,0],bins[h,c,1])]
            assert combined[0]==starts*3**H*(1+(c=='other'))
            assert combined[0]==bins[h,c,1][0]*4
            assert combined[6]==sum(v for k,v in bills.items() if k[:2]==(h,c))
            for r,count in [('all',combined),('miss',bins[h,c,0]),('hit',bins[h,c,1])]:
                assert all(x>=y for x,y in zip(count,count[1:]))
                rows.append((L,g,h,c,r,*count))
    examples = [(L,g,*k,*v) for k,v in sorted(samples.items())]
    costs = [(L,g,*k,v) for k,v in sorted(bills.items())]
    return rows,examples,costs


def run():
    data = [[],[],[]]
    for L in (3,4):
        tables = yard(L)
        for g in (2,3):
            for dest,rows in zip(data,season(L,g,tables)):
                dest.extend(rows)
    return {
        'spring.csv':csv('L,g,h,claim,rest,'+','.join(LEVELS),data[0]),
        'spring_examples.csv':csv('L,g,h,claim,level,next_count,p,rest,word,j,b,immediate,D,F,N,'
                                  'exit_N,alt_exits,fell_F,fell_N,moved,keep',data[1]),
        'spring_cost.csv':csv('L,g,h,claim,moved,next_count,cases',data[2])}


if __name__=='__main__':
    print(run()['spring.csv'])
