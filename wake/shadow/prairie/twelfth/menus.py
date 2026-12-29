"""Quotient by the cyclic signal name. Each menu is one bit during path search."""
from csv import DictReader
from itertools import combinations, permutations, product
from first import label


def csv(*fields):
    return ','.join(map(str,fields))


def choices(n):
    digits = ''.join(map(str,range(n)))
    orders = [''.join(o) for o in permutations(digits)]
    targets = ['0'+''.join(v) for v in permutations(digits[1:])]
    menus = [(o,) for o in orders]+list(combinations(orders,2))
    return orders,targets,menus


def rename(order,target):
    return ''.join(target[int(i)] for i in order)


class Relative:
    """Use S[0] as station zero, rotating R in the same coordinate change."""
    def __init__(self,n):
        self.n = n
        self.size = m = 2*n**(2*n-1)
        self.goals = []
        self.moves = [list(range(m)) for _ in range(n)]
        self.fork = []
        weight = [2*n**i for i in reversed(range(2*n))]
        for k,v in enumerate(product(range(n),repeat=2*n-1)):
            i = k*2
            s = (0,)+v[:n-1]
            r = v[n-1:]
            if r[0]==0:
                self.fork.append(None)
                if all(r[y]==x for x,y in enumerate(s)):
                    self.goals.extend([i,i+1])
            else:
                hold = i+weight[n]*(1 if r[0]<n-1 else 1-n)
                forward = 0
                for x in s[1:]:
                    forward = n*forward + (x-1)%n
                for value in r[1:]:
                    forward = n*forward + value
                forward = n*forward+(r[0]+1)%n
                self.fork.append((hold,2*forward))
            for x,y in enumerate(s):
                if x and r[y]!=x:
                    j = i+weight[x]*(1 if y<n-1 else 1-n)
                    j += weight[n+y]*(1 if r[y]<n-1 else 1-n)
                    self.moves[x][i] = j
                    self.moves[x][i+1] = j+1

    def configure(self,rule):
        c0,c1,e0,e1,a0,a1 = map(int,rule)
        special = self.moves[0]
        for k,row in enumerate(self.fork):
            i = 2*k
            if row:
                special[i] = row[a0]+e0
                special[i+1] = row[a1]+e1
            else:
                special[i],special[i+1] = i+c0,i+c1

    def columns(self,orders):
        prefixes = {}
        for order in orders:
            for end in range(1,len(order)+1):
                key = order[:end]
                if key not in prefixes:
                    f = self.moves[int(key[-1])]
                    prefixes[key] = f if end==1 else [f[i] for i in prefixes[key[:-1]]]
        return {key:prefixes[key] for key in orders}


def solve(graph,orders,menus,columns):
    all_bits = (1<<len(menus))-1
    selectors = [sum(1<<k for k,menu in enumerate(menus) if o in menu) for o in orders]
    parents = [[] for _ in range(graph.size)]
    for source,row in enumerate(zip(*(columns[o] for o in orders))):
        gathered = {}
        for target,mask in zip(row,selectors):
            if target!=source:
                gathered[target] = gathered.get(target,0) | mask
        for t,m in gathered.items():
            parents[t].append((source,m))
    paths = [0]*graph.size
    ahead = graph.goals.copy()
    for i in ahead:
        paths[i] = all_bits
    while ahead:
        later = []
        marked = bytearray(graph.size)
        for i in ahead:
            bits = paths[i]
            for j,m in parents[i]:
                if paths[j]==all_bits:
                    continue
                val = paths[j] | (bits & m)
                if paths[j]!=val:
                    paths[j] = val
                    if not marked[j]:
                        marked[j] = 1
                        later.append(j)
        ahead = later
    return paths


def recorded(paths,n,menus):
    first = ['']*len(menus)
    outstanding = (1<<len(menus))-1
    for i,bits in enumerate(paths):
        new = outstanding & ~bits
        outstanding &= bits
        while new:
            least = new & -new
            first[least.bit_length()-1] = label(n,i)
            new -= least
    return dict(zip(menus,first))


def namesets(targets,menus):
    return {menu:[tuple(sorted(rename(w,t) for w in menu)) for t in targets] for menu in menus}


def candidates(data,n):
    return [row['cea'] for row in DictReader(data['rounds'])
            if row['n']==str(n) and row['almost_sure']==row['states']]


def experiment(data,verbose=False):
    rows = ['n,cea,k,orders,identity_ok,identity_failed,targets_ok,targets,robust']
    counts = ['n,cea,k,menus,identity_ok,robust,first_robust']
    for n in (2,3,4):
        graph = Relative(n)
        orders,targets,menus = choices(n)
        aliases = namesets(targets,menus)
        for rule in candidates(data,n):
            graph.configure(rule)
            paths = solve(graph,orders,menus,graph.columns(orders))
            failed = recorded(paths,n,menus)
            for size in (1,2):
                total = known = robust = 0
                first = ''
                for menu in menus:
                    if len(menu)!=size:
                        continue
                    key = '+'.join(menu)
                    passed = sum(not failed[t] for t in aliases[menu])
                    ok = int(passed==len(targets))
                    rows.append(csv(n,rule,size,key,int(not failed[menu]),failed[menu],
                                    passed,len(targets),ok))
                    total += 1
                    known += int(not failed[menu])
                    robust += ok
                    if ok and not first:
                        first = key
                counts.append(csv(n,rule,size,total,known,robust,first))
                if verbose and n>2:
                    print(n,rule,size,total,known,robust,first,flush=True)
    return {'menus':rows,'counts':counts}


if __name__=='__main__':
    from pathlib import Path
    data = {'rounds':Path('rounds.csv').read_text().splitlines()}
    for stem,rows in experiment(data,True).items():
        Path(stem+'.csv').write_text('\n'.join(rows)+'\n')
