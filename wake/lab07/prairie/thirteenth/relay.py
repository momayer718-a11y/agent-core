"""No consecutive reuse. An edge is one more choice of uncovered sites."""
from collections import Counter, deque
from functools import cache
from rings import D, Press, roll, readout, group_list, table
from gaps import missing

LAWS=(5,6,7,14)
STANDARDS='EWRQ'
OPEN=tuple(tuple(t for t in range(256) if not t&m) for m in range(256))
HALVES=tuple(set(roll(D,i)[:5]) for i in range(8))


def contact(h,m):
    return missing(h,255-m)


def spans(h):
    colors=set(h)-{'.'}
    return not any(colors<=s for s in HALVES)


def marks(h):
    return set(h)-{'.'}


def join(seq):
    return ','.join(map(str,seq)) or '-'


def check_limit(k,arcs):
    if k>200000 or arcs>2500000:
        raise RuntimeError('Graph incomplete. Keep this law unresolved.')


class Network:
    def __init__(self,g,code):
        self.g=g
        self.q=Press(code)
        self.states=[]
        indices={}
        def record(mask,h):
            sparse=contact(h,mask)
            if not spans(sparse):
                return -1
            state=(mask,sparse)
            if state not in indices:
                indices[state]=len(self.states)
                self.states.append(state)
            return indices[state]
        self.start={m:record(m,D) for m in range(256)}
        self.edges=[]
        self.views=[]
        self.grades=[]
        self.total=0
        for i,(m,sparse) in enumerate(self.states):
            image=self.q.step(sparse)
            self.total+=len(OPEN[m])
            out=tuple(v for t in OPEN[m] if (v:=record(t,image))!=-1)
            check_limit(len(self.states),self.total)
            self.edges.append(out)
            self.views.append(image)
            self.grades.append(self.evaluate(image))
        self.tones=[marks(h) for _,h in self.states]
        self.targets=[tuple(y for y in arcs if self.tones[x].isdisjoint(self.tones[y]))
                      for x,arcs in enumerate(self.edges)]

    @cache
    def evaluate(self,h):
        label=readout(h)
        ok=label in ('1','S')
        path,n,x=self.q.path(h)
        if n is None:
            raise RuntimeError('Release incomplete')
        original=x==D
        signs=''.join(k for k,v in zip(STANDARDS,(h==D,ok,original,ok and original)) if v)
        return (label,n,len(path)-n,x,signs or '-')

    def rows(self):
        for i,(m,h) in enumerate(self.states):
            yield (self.g,i,m,h,self.views[i],*self.grades[i],len(OPEN[m])-len(self.edges[i]),
                   join(self.edges[i]),join(self.targets[i]))

    def repeat(self,m):
        seen={}
        h=contact(D,m)
        good=set(STANDARDS)
        while h not in seen:
            if len(seen)==4096:
                raise RuntimeError('Fixed-mask control incomplete')
            seen[h]=len(seen)
            p=self.q.step(h)
            good.intersection_update(self.evaluate(p)[-1])
            h=contact(p,m)
        active=''.join(k for k in STANDARDS if k in good) or '-'
        return (self.g,m,self.start[m],seen[h],len(seen)-seen[h],h,active)

    def region(self,level,bound=8,new=False):
        arrows=self.targets if new else self.edges
        legal={v for v,(m,h) in enumerate(self.states)
               if m.bit_count()<=bound and level in self.grades[v][-1]}
        origins={z for z in self.start.values() if z in legal}
        graph={}
        pending=deque(sorted(origins))
        while pending:
            i=pending.popleft()
            if i in graph:
                continue
            graph[i]=[k for k in arrows[i] if k in legal]
            pending.extend(graph[i])
        # Iteratively remove sinks. The rest can continue indefinitely.
        parent={v:[] for v in graph}
        n={v:len(t) for v,t in graph.items()}
        for i,children in graph.items():
            for j in children:
                parent[j].append(i)
        sinks=[v for v,k in n.items() if not k]
        for v in sinks:
            for x in parent[v]:
                n[x]-=1
                if n[x]==0:
                    sinks.append(x)
        good={v:[w for w in arcs if n[w]] for v,arcs in graph.items() if n[v]}
        cycles=[]
        for component in components(good):
            if len(component)==1 and component[0] not in good[component[0]]:
                continue
            group=set(component)
            cycles.append({k:[j for j in good[k] if j in group] for k in sorted(component)})
        cycles.sort(key=min)
        seeds=[m for m,v in self.start.items() if v in good]
        assert bool(seeds)==bool(cycles)
        size=sum(len(cl) for cl in cycles)
        recurrent=sum(len(t) for cl in cycles for t in cl.values())
        room=sum(len(t)>1 for cl in cycles for t in cl.values())
        live=sum(map(len,good.values()))
        smallest=min((self.states[v][0].bit_count() for cl in cycles for v in cl),default='-')
        stats=(self.g,level,bound,int(new),len(graph),len(good),live,len(seeds),
               len(cycles),size,recurrent,room,smallest,join(seeds))
        return stats,cycles


def components(graph):
    # Depth-first finish order, then a pass in the reverse graph.
    reverse={v:[] for v in graph}
    for v,adj in graph.items():
        for w in adj:
            reverse[w].append(v)
    done=set()
    order=[]
    for v in graph:
        if v in done:
            continue
        done.add(v)
        stack=[(v,iter(graph[v]))]
        while stack:
            a,it=stack[-1]
            b=next(it,None)
            if b is None:
                order.append(a)
                stack.pop()
            elif b not in done:
                done.add(b)
                stack.append((b,iter(graph[b])))
    done.clear()
    for v in reversed(order):
        if v in done:
            continue
        cluster=[v]
        done.add(v)
        for x in cluster:
            for y in reverse[x]:
                if y not in done:
                    done.add(y)
                    cluster.append(y)
        yield cluster
    assert len(done)==len(graph)


VARS='g node mask pins image kind freeStart period settled test excluded children new'
LOOP='g test new component node mask pins within'
SUMMARY='g test max new reached live links first components recurrent arcs flexible min masks'


def split(out,name,header,rows):
    lines=[]
    size=len(header)
    part=1
    for r in rows:
        size+=sum(len(str(x))+1 for x in r)
        if size>3000000:
            out[f'{name}{part}.tsv']=table(header,lines)
            part+=1
            lines=[]
            size=len(header)+sum(len(str(x))+1 for x in r)
        lines.append(r)
    if lines:
        out[f'{name}{part}.tsv']=table(header,lines)


def tables():
    codes=dict(group_list())
    size,controls,vertices,summaries,loops=[],[],[],[],[]
    for g in LAWS:
        model=Network(g,codes[g])
        size.append((g,len(model.states),model.total,sum(map(len,model.edges)),sum(map(len,model.targets))))
        controls.extend(model.repeat(m) for m in range(256))
        vertices.extend(model.rows())
        for test in STANDARDS:
            for bound in (3,4,5,8):
                for new in (False,True):
                    row,cycles=model.region(test,bound,new)
                    summaries.append(row)
                    if bound!=8:
                        continue
                    for i,cl in enumerate(cycles):
                        for v,ends in cl.items():
                            loops.append((g,test,int(new),i,v,*model.states[v],join(ends)))
        model.evaluate.cache_clear()
    data={'relay.tsv':table('g nodes branches live new',size),
          'fixed.tsv':table('g mask node entry period pins tests',controls),
          'support.tsv':table(SUMMARY,summaries)}
    split(data,'network',VARS,vertices)
    split(data,'loops',LOOP,loops)
    return data
