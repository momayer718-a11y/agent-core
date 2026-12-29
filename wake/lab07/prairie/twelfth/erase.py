"""All labels for inverse reading and product graphs with a clean counterhistory."""
from collections import defaultdict
from itertools import product
from plate import ORDERS, ABC, compact, table, rows, decide
from brush import pieces, HEADER
from fault import Graph, panels, Bound, routes, clock, split, example_loop

CAP = 200000
BASE = 'g x r c'
RENDERS = []
for u,v in product(ORDERS,repeat=2):
    pi = ''.join(v[u.index(j)] for j in ABC)
    order = tuple(3*u.index(a)+v.index(b) for a in ABC for b in ABC)
    RENDERS.append((u,v,order,pi))


def renamed(h,order):
    return tuple(h[i] for i in order)


def candidates(records):
    return ','.join(sorted(records)) if records else '-'


def observe(g,model):
    # In each bin store the set of target permutations, not guesses or counts.
    detailed = defaultdict(lambda:[set(),set()])
    plain = defaultdict(lambda:[set(),set()])
    probes = [0,0]
    for x,(h,last,n) in enumerate(model.nodes[:model.clean]):
        for r in model.g[x]:
            for c in ABC:
                mark = int(r!=c)
                y = model.next_node(x,r,c)
                z,row,count = model.nodes[y]
                probes[mark] += 1
                for u,v,order,pi in RENDERS:
                    f = compact(renamed(z,order))
                    detailed[f,u[int(r)],count,v[int(c)]][mark].add(pi)
                    plain[f][mark].add(pi)
    answers = []
    for x,r,c,y,z in model.shocks:
        h,last,n = model.nodes[z]
        f = compact(h)
        clean,deflected = detailed[f,r,n,c]
        norm,disturbed = plain[f]
        assert ABC in deflected and ABC in disturbed
        answers.append((g,x,r,c,candidates(clean),candidates(deflected),candidates(norm),candidates(disturbed)))
    def count(mapping):
        values = mapping.values()
        return (len(values),sum(bool(a) for a,b in values),sum(bool(b) for a,b in values),
                sum(bool(a and b) for a,b in values),sum(len(a|b)>1 for a,b in values),
                sum(len(b)>1 for a,b in values))
    return answers,(*probes,*count(detailed),*count(plain))


def relabel(h,p):
    return tuple(h[3*j+p.index(c)] for j in range(3) for c in ABC)


def longest(g,back,start,terminals):
    # Keep only paths to this type of endpoint, then peel off sources.
    relevant = set(terminals)
    todo = list(terminals)
    for y in todo:
        for x in back[y]:
            if x not in relevant:
                relevant.add(x)
                todo.append(x)
    deg = {x:len(back[x]) for x in relevant}
    q = [x for x in deg if not deg[x]]
    path = {start:''}
    for x in q:
        for a,y in g[x].items():
            if y not in relevant:
                continue
            deg[y] -= 1
            if y not in path or len(path[x])+1>len(path[y]):
                path[y] = path[x]+a
            if not deg[y]:
                q.append(y)
    if len(q)<len(relevant):
        return '*'
    return min((path[t] for t in terminals),key=lambda w:(-len(w),w)) or '.'


class Twins:
    def __init__(self,model):
        self.model = model
        self.k = model.k
        self.payload = {}
        self.term, self.g = {},{}
        self.answers = {}

    def intern(self,h,ref,last,n,pair,alive):
        val = h,ref,last,n,pair,alive
        if val not in self.payload:
            if len(self.payload)>=CAP:
                raise Bound
            self.payload[val] = len(self.payload)
            self.values.append(val)
        return self.payload[val]

    def explore(self):
        self.values = []
        self.start = {}
        for x,r,c,y,z in self.model.shocks:
            h,a,n = self.model.nodes[z]
            ref,b,u = self.model.nodes[y]
            assert (a,n)==(b,u)
            pair = tuple(p for p in ORDERS if p[int(r)]==c)
            assert len(pair)==2
            self.start[x,r,c] = self.intern(h,ref,a,n,pair,pair)
        self.g[-1] = {}
        self.term[-1] = 'T'
        for x,(h,ref,last,n,pair,alive) in enumerate(self.values):
            self.g[x] = out = {}
            twins = [relabel(ref,p) for p in pair]
            if h in twins:
                a = pair[twins.index(h)]
                assert rows(h)==a
                self.term[x] = ('S' if a in alive else 'W')+a
                continue
            for r in routes(last,n,self.model.d):
                a,y = self.k.step(h,r)
                if a=='-':
                    out[r] = -1
                    continue
                good,b = self.k.step(ref,r)
                assert good==r
                for p,t in zip(pair,twins):
                    s,v = self.k.step(t,r)
                    assert s==p[int(r)] and v==relabel(b,p)
                ok = tuple(p for p in alive if p[int(r)]==a)
                out[r] = self.intern(y,b,*clock(last,n,r),pair,ok)

    def path(self,start,word,label):
        x,apart = start,0
        for j,a in enumerate(word,1):
            y = self.g[x][a]
            if label!='T' and label[1:] not in self.values[y][-1] and not apart:
                apart = j
            if y!=-1:
                x = y
        h = self.values[x][0]
        if label=='T':
            assert decide(h,word[-1])=='-'
        else:
            assert self.term[x]==label and bool(apart)==(label[0]=='W')
        return compact(h),apart

    def inspect(self,start):
        if start in self.answers:
            return self.answers[start]
        paths = {start:''}
        pending = [start]
        ends = defaultdict(list)
        back = defaultdict(list)
        for x in pending:
            if x in self.term:
                ends[self.term[x]].append(x)
            for a,y in self.g[x].items():
                back[y].append(x)
                if y not in paths:
                    paths[y] = paths[x]+a
                    pending.append(y)
        graph = {x:self.g[x] for x in pending}
        component = next(split(graph),None)
        alt = []
        for label,sites in sorted(ends.items()):
            word = min((paths[y] for y in sites),key=lambda p:(len(p),p))
            longest_word = longest(graph,back,start,sites)
            h,apart = self.path(start,word,label)
            alt.append((label,word or '.',longest_word,h,apart))
        lasso = '-'
        if component:
            v = next(x for x in pending if x in component)
            lasso = paths[v]+'|'+example_loop(graph,v,component,False)
        kinds = ''.join(sorted({s[0] for s in ends} | ({'I'} if component else set())))
        lengths = [len(r[1].replace('.','')) for r in alt if r[0]!='T']
        upper = [r[2] for r in alt if r[0]!='T']
        ceiling = '*' if '*' in upper else max((len(w.replace('.','')) for w in upper),default='-')
        self.answers[start] = ((kinds,min(lengths,default='-'),ceiling,len(paths),lasso),alt)
        return self.answers[start]


def tables():
    observed,summary,trials,traces = [],[],[],[]
    for g,k,d in panels():
        model = Graph(k,d)
        model.explore()
        answers,facts = observe(g,model)
        observed.extend(answers)
        twins = Twins(model)
        try:
            twins.explore()
        except Bound:
            summary.append((g,*k,d,*facts,'cut',len(twins.payload)))
            continue
        summary.append((g,*k,d,*facts,'ok',len(twins.payload)))
        for a,b in twins.start.items():
            info,proof = twins.inspect(b)
            trials.append((g,*a,*info))
            traces.extend((g,*a,*z) for z in proof)
    header = ('g '+HEADER+' D normal errors seen clean bad shared ambiguous known '
              'plain plainClean plainBad plainShared plainAmbiguous plainKnown status nodes')
    out = {'observer.tsv':table(header,summary)}
    out.update(pieces('inverse',BASE+' normal wrong plainNormal plainWrong',observed))
    out.update(pieces('merge',BASE+' ends shortest longest vertices lasso',trials))
    out.update(pieces('example',BASE+' result shortest longest h mismatch',traces))
    return out
