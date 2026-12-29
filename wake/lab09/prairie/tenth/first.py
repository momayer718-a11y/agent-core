"""One extra toggle. Length includes the launch response."""
from itertools import product
import csv
import sys


def ports(n):
    return [j for j in range(1,n+1) if j!=(n+1)//2]


def wirings(n):
    ps = ports(n)
    for i,j in product(ps,repeat=2):
        yield 'fixed',(i,j),(((i,0),(j,0)),)
        yield 'shared',(i,j),(((i,1),(i,1)),((j,0),(j,0)))
    for i,j,k in product(ps,repeat=3):
        yield 'on0',(i,j,k),(((i,1),(k,0)),((j,0),(k,1)))
        yield 'on1',(i,j,k),(((k,0),(i,1)),((k,1),(j,0)))


def machine(n,short,controller):
    # The integer at comparison time is (previous total + entry - modulus).
    M = n+1-short
    transitions = []
    for row in controller:
        for residue in range(-M+1,M):
            y = int(residue>=0)
            j,b = row[y]
            j -= short and j>n//2+1
            v = residue+j-M*y
            assert -M<v<M
            transitions.append((y,b*(2*M-1)+M-1+v))
    initial = [list(range(s*(2*M-1)+n//2-1,s*(2*M-1)+n//2-1+M))
               for s in range(len(controller))]
    return transitions,initial


def paired(n,controller):
    a,ia = machine(n,0,controller)
    b,ib = machine(n,1,controller)
    # Functional graph. A negative depth marks an infinite common word.
    size = len(b)
    depths = [0]*(len(a)*size)

    def depth(i,j):
        path = []
        k = i*size+j
        while not depths[k]:
            depths[k] = -2
            y,p = a[i]
            z,q = b[j]
            if y!=z:
                depths[k] = 1
                break
            path.append(k)
            i,j = p,q
            k = i*size+j
        d = depths[k]
        for v in reversed(path):
            d = d+1 if d>0 else -1
            depths[v] = d

    result = []
    for left,right in product(ia,ib):
        longest = blind = 0
        for i in left:
            off = i*size
            for j in right:
                if not depths[off+j]:
                    depth(i,j)
                v = depths[off+j]
                if v<0:
                    blind += 1
                elif v>longest:
                    longest = v
        result.append(('inf' if blind else longest,blind))
    return result


def tables():
    raw = [['n','kind','wiring','known','unknown','equal_forever_known','equal_forever_unknown']]
    summary = [['n','kind','wirings','blind_known','blind_unknown','best_known','best_unknown',
                'example_known','example_unknown']]
    for n in range(3,18,2):
        groups = {}
        for tag,pins,m in wirings(n):
            r = paired(n,m)
            known = r[0][0]
            unknown = 'inf' if any(blind for _,blind in r) else max(t for t,_ in r)
            row = [n,tag,' '.join(map(str,pins)),known,unknown,r[0][1],sum(b for _,b in r)]
            raw.append(row)
            groups.setdefault(tag,[]).append(row)
        for tag,items in groups.items():
            best = [min(((r[k],r[2]) for r in items if r[k]!='inf'),default=('inf','')) for k in (3,4)]
            summary.append([n,tag,len(items),*(sum(r[k]=='inf' for r in items) for k in (3,4)),
                            *(v[0] for v in best),*(v[1] for v in best)])
    return raw,summary


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[int(sys.argv[1])])
