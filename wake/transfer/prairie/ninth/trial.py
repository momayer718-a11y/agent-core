"""Window-by-window paired interventions. The state history contains no payload values."""
import csv
from math import lcm
from pulse import DIGITS, csv_text, model
from shapes import catalog


def unpack(s):
    return tuple(DIGITS.index(ch) for ch in s)


def arcs(edges, phi, p):
    return {(a,b) for u,v in edges for a,b in ((u,v),(v,u)) if (phi[b]-phi[a])%p==1}


def acyclic(links):
    g = set(links)
    while g:
        targets = {b for _,b in g}
        smaller = {(a,b) for a,b in g if a in targets}
        if smaller == g:
            return False
        g = smaller
    return True


def factors(edges, old, new, v, p, path):
    before,after = arcs(edges,old,p), arcs(edges,new,p)
    untouched = acyclic((a,b) for a,b in before if v not in (a,b))
    changed = acyclic(before & after)
    quiet = {tuple(sorted((a,b))) for a,b in zip(path,path[1:])
             if (a,b) not in before and (b,a) not in before}
    return untouched,changed,quiet


def follow(past, start, j, p, s, t, path, links, block):
    """past contains E up to and including -1. start is (E,R) at 0."""
    neighbors = [0]*(1+max(max(pair) for pair in links))
    n = max(len(neighbors), max(s,t)+1)
    neighbors.extend([0]*(n-len(neighbors)))
    for u,w in links:
        neighbors[u] |= 1<<w
        neighbors[w] |= 1<<u
    seen = {}
    seq = []
    bits = start
    for tick in range(129):
        if bits in seen:
            u = seen[bits]
            q = tick-u
            break
        seen[bits] = tick
        e,r = bits
        seq.append(e)
        e1 = 0
        for i,mask in enumerate(neighbors):
            if mask & e:
                e1 |= 1<<i
        bits = (e1 & ~(e|r|block),e)
    else:
        return (-1,0,0,'?','?',-1,-1)
    count = (u+j+p-1)//p + lcm(p,q)//p
    length = count*p-j
    pulses = past+seq[:u]+[seq[u+i%q] for i in range(length-u)]
    assert len(pulses) == count*p
    assert len(past) == j and pulses[0] & (1<<s)
    # 0 = clock failure, 1 = endpoint counts only, 2 = fresh, 3 = fresh via chosen path
    grade, first, bad, beatbad = 3, None, -1, -1
    for frame in range(count):
        batch = pulses[frame*p:(frame+1)*p]
        source = [i for i,x in enumerate(batch) if x & (1<<s)]
        output = [i for i,x in enumerate(batch) if x & (1<<t)]
        level = 0
        if source == [0] and len(output)==1:
            level = 1
            trace = [t]
            for k in range(output[0]-1,-1,-1):
                options = neighbors[trace[-1]] & batch[k]
                if options.bit_count()!=1:
                    break
                trace.append(options.bit_length()-1)
            else:
                if trace[-1]==s and len(set(trace))==len(trace):
                    level = 2+int(tuple(reversed(trace))==path)
        if first is None:
            first = level
        if level<2 and bad==-1:
            bad = frame
        if level<1 and beatbad==-1:
            beatbad = frame
        grade = min(grade,level)
    return (u,q,count,first,grade,bad,beatbad)


def paired(route, graph):
    n,_,edges = graph
    old,new,path,original = (unpack(route[x]) for x in ('old_phase','new_phase','new','old'))
    v,s,t,p = (int(route[x]) for x in ('v','S','T','P'))
    j = original.index(v)
    through,changed,quiet = factors(edges,old,new,v,p,path)
    assert bool(quiet)==bool(int(route['quiet']))
    update,_,snapshot,_ = model(n,edges)
    past = [snapshot(old,p,i)[0] for i in range(-j,0)]
    e,r = snapshot(old,p,-1)
    marked = [i for i in range(n) if (r>>i)&1]
    seen = {}
    def test(mask, links=edges, block=0):
        key = mask,links,block
        if key not in seen:
            e1,r1 = update((e,mask))
            assert e1 & (1<<v)
            # Removing quiet links at 0 makes no difference to that first E set.
            state = e1 ^ (1<<v),r1
            seen[key] = follow(past,state,j,p,s,t,path,links,block)
        return seen[key]
    d = {'miss':test(r), 'off':test(r,block=1<<v),
         'cut':test(r,tuple(e for e in edges if e not in quiet)), 'clear':test(0)}
    for i in marked:
        d['drop'+DIGITS[i]] = test(r ^ (1<<i))
        d['keep'+DIGITS[i]] = test(1<<i)
    qualifies = (bool(quiet) and int(route['away']) and through and changed and d['miss'][4]==3)
    marks = ''.join(DIGITS[i] for i in marked
                    if d['drop'+DIGITS[i]][4]==0 and d['keep'+DIGITS[i]][4]==3)
    strong = (qualifies and bool(marks) and d['off'][4] in (0,1) and d['cut'][4] in (0,1))
    return (int(through), int(changed),len(marked),int(qualifies),marks or '-',int(strong)),d


def tables(routes):
    shapes = catalog()
    table = [['case','all_through','no_shared_cycle','R','qualified','marks','strong',
              'miss','off','cut','clear']]
    trials = [['case','mode','transient','period','windows','first','all','bad','beatbad']]
    for i,row in enumerate(csv.DictReader(routes.splitlines())):
        desc,data = paired(row,shapes[int(row['id'])])
        table.append((i,*desc,*(data[x][4] for x in ('miss','off','cut','clear'))))
        for intervention,observed in data.items():
            trials.append((i,intervention,*observed))
    return csv_text(table),csv_text(trials)


if __name__ == '__main__':
    from pathlib import Path
    a,b = tables(Path('routes.csv').read_text())
    for name,content in [('service',a),('trials',b)]:
        print(name,len(content))
        if len(content)<3900000:
            Path(name+'.csv').write_text(content)
    data = list(csv.DictReader(a.splitlines()))
    for field in data[0]:
        if field not in ('case','marks'):
            print(field,Counter(x[field] for x in data))
    for typ in ('qualified','strong'):
        selected = [x for x in data if x[typ]=='1']
        print(typ,len(selected),selected[:2])
        for col in ('off','cut','clear','R','marks'):
            print(col,Counter(x[col] for x in selected))
