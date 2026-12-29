"""Complete permutations as single edges. All endpoints carry the memory bit."""
from collections import Counter
from csv import DictReader
from itertools import permutations, product
from first import label


def line(*values):
    return ','.join(map(str,values))


class Rounds:
    def __init__(self,n):
        self.n = n
        self.size = size = 2*n**(2*n)
        self.solved = bytearray(size)
        self.orders = list(permutations(range(n)))
        self.moves = [list(range(size)) for _ in range(n)]
        self.special = []
        unit = [2*n**k for k in reversed(range(2*n))]
        for j,v in enumerate(product(range(n),repeat=2*n)):
            i = j*2
            ok = True
            for x,y in enumerate(v[:n]):
                r = v[n+y]
                ds = unit[x]*(1-n if y==n-1 else 1)
                dr = unit[n+y]*(1-n if r==n-1 else 1)
                if x==0:
                    self.special.append((i,r==x,ds,dr))
                if x!=r:
                    ok = False
                    self.moves[x][i] = i+ds+dr
                    self.moves[x][i+1] = i+ds+dr+1
            if ok:
                self.solved[i]=self.solved[i+1]=1
        self.goals = [i for i,x in enumerate(self.solved) if x]

    def configure(self,rule):
        bits = tuple(map(int,rule))
        f = self.moves[0]
        for i,ok,ds,dr in self.special:
            if ok:
                f[i] = i+bits[0]
                f[i+1] = i+bits[1]
            else:
                f[i] = i+dr+ds*bits[4]+bits[2]
                f[i+1] = i+dr+ds*bits[5]+bits[3]

    def columns(self):
        def visit(sofar,rest):
            if not rest:
                yield sofar
            for x in rest:
                f = self.moves[x]
                layer = f if sofar is None else [f[j] for j in sofar]
                yield from visit(layer,[i for i in rest if i!=x])
        return list(visit(None,list(range(self.n))))

    def fixed(self,edge):
        # -2 unknown, -1 provisional failure, overwritten if its path succeeds.
        d = [-2]*self.size
        for i in self.goals:
            d[i] = 0
        for i in range(self.size):
            if d[i]!=-2:
                continue
            path = []
            while d[i]==-2:
                path.append(i)
                d[i] = -1
                i = edge[i]
            if d[i]>=0:
                cost = d[i]
                for j in reversed(path):
                    cost += 1
                    d[j] = cost
        lost = d.count(-1)
        if not lost:
            return self.size,max(d),'','','',''
        start = i = d.index(-1)
        seen = {}
        while i not in seen:
            seen[i] = len(seen)
            i = edge[i]
        return (self.size-lost,max(d),label(self.n,start),seen[i],
                label(self.n,i),len(seen)-seen[i])

    def varying(self,columns):
        back = [[] for _ in range(self.size)]
        exits = [0]*self.size
        for i,edges in enumerate(zip(*columns)):
            if self.solved[i]:
                continue
            for j in set(edges):
                back[j].append(i)
                exits[i] += 1
        queue = self.goals.copy()
        steps = [-1]*self.size
        for i in queue:
            steps[i] = 0
        for j in queue:
            for i in back[j]:
                if steps[i]<0:
                    steps[i] = steps[j]+1
                    queue.append(i)
        bad = [i for i,t in enumerate(steps) if t<0]
        risky = bytearray(k<0 for k in steps)
        for j in bad:
            for i in back[j]:
                if not risky[i]:
                    risky[i] = 1
                    bad.append(i)
        safe = self.goals.copy()
        for j in safe:
            for i in back[j]:
                exits[i] -= 1
                if not exits[i]:
                    safe.append(i)
        types = []
        for i,t in enumerate(steps):
            types.append('G' if t==0 else 'N' if t<0 else 'M' if risky[i]
                         else 'A' if exits[i]==0 else 'P')
        return steps,types,(len(queue),self.size-len(bad),len(safe))


def experiment(data,verbose=False):
    fixed = ['n,cea,order,reach,max_finite,failed,prefix,entry,period']
    varying = ['n,cea,states,reachable,almost_sure,all_orders,max_finite,fixed_pass,fixed_min,fixed_max']
    details = ['n,cea,class,rounds,count,first']
    for n in (2,3,4):
        graph = Rounds(n)
        rules = [r['cea'] for r in DictReader(data['first'])
                 if int(r['n'])==n and r['states']==r['almost_sure']]
        for rule in rules:
            graph.configure(rule)
            columns = graph.columns()
            counts = []
            for perm,jump in zip(graph.orders,columns,strict=True):
                result = graph.fixed(jump)
                counts.append(result[0])
                fixed.append(line(n,rule,''.join(map(str,perm)),*result))
            steps,types,outcome = graph.varying(columns)
            del columns
            row = (n,rule,graph.size,*outcome,max(steps),counts.count(graph.size),
                   min(counts),max(counts))
            varying.append(line(*row))
            freq = Counter(zip(types,steps))
            first = {}
            for i,key in enumerate(zip(types,steps)):
                first.setdefault(key,i)
            for key in sorted(freq):
                details.append(line(n,rule,*key,freq[key],label(n,first[key])))
            if verbose and n>2:
                print(*row,flush=True)
    return {'fixed':fixed,'rounds':varying,'round_distance':details}


if __name__=='__main__':
    from pathlib import Path
    for stem,rows in experiment({'first':Path('first.csv').read_text().splitlines()},True).items():
        Path(stem+'.csv').write_text('\n'.join(rows)+'\n')
