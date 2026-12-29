"""Explicit time lines for the registered illustrations and the first rate alias."""
from audit import decode, read, Orbit, word, padded, wake, transmit
from topology import parse, neighbors
from pulse import csv_text


def emit(rows,case,mode,t,e,r,adj):
    text = lambda a:word(sorted(a)) or '-'
    parents = '|'.join(text([i])+'<'+text(adj[i]&r) for i in sorted(e))
    rows.append((case,mode,t,text(e),text(r),parents or '-'))


def records(data):
    graphs = read(data('graphs.csv'))
    routes = read(data('routes.csv'))
    out = [['case','mode','t','E','R','inputs']]
    def graph(row):
        g = graphs[int(row['id'])]
        return neighbors(int(g['n']),parse(int(g['n']),g['shape']))
    for k in (3303,1833,1823,8):
        row = routes[k]
        adj = graph(row)
        s,t,p,v = (int(row[name]) for name in ('S','T','P','v'))
        old = decode(row['old_phase'])
        x,y = decode(row['old']),decode(row['new'])
        j = x.index(v)
        active = lambda h:frozenset(i for i,f in enumerate(old) if f==h%p)
        cut = {(a,b) for a,b in zip(y,y[1:]) if old[a]==old[b]}
        r = active(-2)
        cases = [('normal',adj,r),('miss',adj,r),('off',padded(adj,removed=v),r),
                 ('cut',padded(adj,cut=cut),r),('clear',adj,set())]
        if k==3303:
            cases.extend([('keep0',adj,{0}),('keep6',adj,{6})])
        for name,links,keep in cases:
            before = active(-1)
            changed = wake(links,before,keep)
            if name!='normal':
                changed = changed-{v}
            run = Orbit(links,changed,before)
            for h in range(-p,3*p):
                e = active(h) if h<0 else run.fire(h)
                last = active(h-1) if h<=0 else run.fire(h-1)
                # At -1 the R set is altered after arrival. It is not the parent set.
                emit(out,k,name,h,e,last,adj if h<0 else links)
                if h==-1:
                    out[-1] = (*out[-1][:4],word(sorted(keep)) or '-',out[-1][-1])
            first = [active(h) if h<0 else run.fire(h) for h in range(-j,p-j)]
            path = transmit(links,first,s).get(t)
            if k==1823 and name=='cut':
                assert path == (3,9,2,4,0,1)
            if k==8 and name=='miss':
                assert not any(t in block for block in first)
    events,rates = read(data('events.csv')),read(data('rates.csv'))
    idx = next(i for i,r in enumerate(rates)
               if r['miss_p']!=r['P'] and r['miss_rate']=='1/'+r['P'])
    assert idx==1706
    event = events[idx]
    adj = graph(event)
    a,b = decode(event['seed'])
    v = int(event['v'])
    run = Orbit(adj,{b},{a})
    offset = next(h for h in range(run.start,run.start+run.p) if v in run.fire(h))+run.p
    run = Orbit(adj,run.fire(offset)-{v},run.fire(offset-1))
    assert (run.start,run.p)==(0,8)
    for h in range(16):
        emit(out,'event1706','miss',h,run.fire(h),run.fire(h+7),adj)
    return csv_text(out)


if __name__=='__main__':
    from pathlib import Path
    Path('trace.csv').write_text(records(lambda f:Path(f).read_text()))
