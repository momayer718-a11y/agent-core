"""Change unused ports, never the real springs or their coefficients."""
from collections import Counter,defaultdict,namedtuple
from itertools import combinations,permutations
from fractions import Fraction
from pathlib import Path
from apparatus import ALL,END,NODES,Rig,bits,csv,indexes,liquid,positions,union
from passive import table,count
from forks import read

FILES = ('certificates','variants','contrasts','switches','mirror')
PAIRS = tuple(combinations(NODES,2))
Outcome = namedtuple('Outcome','family complete gates service proof groups')
NAMES = ('frame','wiring','start')
RESULT = ('comparisons','old_only_full','both_full','new_only_full','neither_full',
          'shared_doubt','lose_flow','gain_flow','same_flow','lose_and_gain')


def raw(i,j):
    return 1<<(14-PAIRS.index(tuple(sorted((i,j)))))


def word(m):
    return f'{m:015b}'


def label_set(fam):
    return ' '.join(word(m) for m in sorted(fam))


def make_frame(f,order):
    return sum(raw(order[i],order[j]) for i,j,b in f.edges)


def layouts(rigs):
    # A simple cubic frame has a two-regular complement, a six-cycle or two triangles.
    frames = {}
    for f in rigs.values():
        for order in permutations(NODES):
            m = make_frame(f,order)
            if m not in frames:
                lift = [sum(raw(order[i],order[j]) for i,j,b in contacts) for contacts in f.actual]
                frames[m] = f,order,lift,{v:k for k,v in enumerate(lift)}
    assert len(frames)==70
    return frames


def partition(values):
    colors = {}
    return tuple(colors.setdefault(x,len(colors)) for x in values)


def prove(f,state):
    if state.on|state.off==ALL:
        return 'full','-'
    rivals = tuple(indexes(state.rivals))
    if len(rivals)<2 or (ALL^union(ALL^u for u in rivals))!=state.on:
        return 'open','-'
    stopped = all(state.p[i]==state.p[j] for i,j,b in f.actual[state.on])
    data = (state.x,state.v) if stopped else (state.x,state.v,state.p)
    colors = partition(zip(*data))
    def constant(graphs):
        first_seen = {}
        for g in graphs:
            for i in NODES:
                counts = Counter(colors[j] for j,b in f.ports[i] if g&b and colors[i]!=colors[j])
                if first_seen.setdefault(colors[i],counts)!=counts:
                    return False
        return True
    if constant(rivals) and (stopped or constant((state.on,))):
        return ('still' if stopped else 'moving'),''.join(map(str,colors))
    return 'open','-'


def natural(rigs):
    rows = [(*NAMES,'store','locked','rivals','proof','groups')]
    old = []
    for name,f in rigs.items():
        for z in read('cases_'+name.lower()):
            if z['cohort']!='open':
                continue
            w = int(z['wiring'],2)
            root,water = int(z['start']),int(z['store'])
            path,events = f.run(w,root,water)
            end = path[-1]
            assert bits(end.on)==z['locked'] and bits(end.off)==z['excluded']
            assert not any(f.faults(w,path))
            key = name,bits(w),root
            rows.append((*key,water,bits(end.on),' '.join(map(bits,indexes(end.rivals))),*prove(f,end)))
            if root==water:
                old.append((*key,make_frame(f,NODES),
                            sum(raw(i,j) for i,j,b in f.actual[w])))
    assert len(old)==480 and len(rows)==2881
    return csv(rows),old


def evaluate(layout,truth,start,arm):
    f,order,lift,index = layout
    w,r = index[truth],order.index(start)
    law = {'smooth':lambda t:(ALL,0),'now':None,
           'wait':lambda t:(0,0) if t<6 else (ALL,ALL)}[arm]
    h,e = f.run(w,r,r,law)
    assert not any(f.faults(w,h))
    tail = h[-1]
    fam = frozenset(lift[m] for m in indexes(tail.rivals))
    proof,groups = prove(f,tail)
    if groups!='-':
        groups = ''.join(map(str,partition(groups[order.index(i)] for i in NODES)))
    return Outcome(fam,int(tail.on|tail.off==ALL),lift[tail.on],lift[union(m.flow for m in e)],
                   proof,groups),h,e


def reflection(frame):
    pi = (0,5,2,4,3,1)
    return frame==sum(raw(pi[i],pi[j]) for i,j in PAIRS if frame&raw(i,j))


def trace(rows,frame,layout,arm,h,e):
    f,order,lift,index = layout
    where = [order.index(i) for i in NODES]
    for t,s in enumerate(h):
        gates = lift[s.on]
        flow = lift[e[t].flow] if t<END else 0
        rows.append((word(frame),int(reflection(frame)),arm,t,
                     *(int(bool(raw(i,j)&gates)) for i,j in [(1,4),(3,5),(3,4)]),
                     *(int(bool(raw(i,j)&flow)) if t<END else '-' for i,j in [(1,4),(3,5),(3,4)]),
                     str(Fraction(s.x[where[4]]-s.x[where[3]],positions(t))),
                     str(Fraction(s.p[where[4]]-s.p[where[3]],liquid(t))),
                     *(s.banks[i].bit_count() for i in where)))


def details(result):
    return (label_set(result.family),result.complete,word(result.gates),word(result.service),
            result.proof,result.groups)


def records():
    rigs = {k:Rig(k) for k in 'AB'}
    certificates,old = natural(rigs)
    frames = layouts(rigs)
    variants = [('truth','start','frame','kind',
                 *(k+'_'+field for k in ('smooth','now','wait')
                   for field in ('family','full','locked','flow','proof','groups')))]
    match = [(*NAMES,'truth','original','variant','kind','same_frame','new_passive_unique',
              'other_shared','identical_family','common_doubt','old_full','new_full','delayed_full',
              'lost','gained')]
    timeline = [('frame','mirror','arm','t','gate14','gate35','gate34','flow14','flow35','flow34',
                 'dx43','dp43',*(f'count{i}' for i in NODES))]
    totals = defaultdict(Counter)
    chosen = next(g for k,w,s,m,g in old if (k,w,s)==('B','010111110',2))
    results = {}
    for truth,s in sorted(set((g,r) for k,w,r,m,g in old)):
        for m,layout in sorted(frames.items()):
            if truth&~m:
                continue
            data = []
            for arm in ('smooth','now','wait'):
                result,h,e = evaluate(layout,truth,s,arm)
                data.append(result)
                if (truth,s)==(chosen,2):
                    trace(timeline,m,layout,arm,h,e)
            results[truth,s,m] = data
            variants.append((word(truth),s,word(m),layout[0].kind,*(a for v in data for a in details(v))))
    for k,w,r,base,g in old:
        ref,actual,_ = results[g,r,base]
        assert not ref.complete and len(ref.family)>1
        for m,layout in sorted(frames.items()):
            if g&~m:
                continue
            quiet,loaded,wait = results[g,r,m]
            common = (ref.family&quiet.family)-{g}
            identical = ref.family==quiet.family
            doubt = union(g&~x for x in common)
            lost = doubt&actual.service&~loaded.service
            gained = doubt&loaded.service&~actual.service
            a,b = actual.complete,loaded.complete
            match.append((k,w,r,word(g),word(base),word(m),layout[0].kind,int(m==base),
                          int(len(quiet.family)==1),len(common),int(identical),word(doubt),
                          a,b,wait.complete,word(lost),word(gained)))
            measures = (1,a>b,a and b,a<b,not (a or b),bool(doubt),bool(lost),bool(gained),
                        bool(doubt and not lost and not gained),bool(lost and gained))
            if m==base:
                levels = ['original']
            else:
                levels = ['different','unique' if len(quiet.family)==1 else 'ambiguous']
                if common:
                    levels.append('shared')
                if identical:
                    levels.append('exact')
            for level in levels:
                for name in (k,'AB'):
                    count(totals,(name,level),measures)
    return (certificates,csv(variants),csv(match),table(('origin','tier'),RESULT,totals),csv(timeline))


if __name__=='__main__':
    for name,data in zip(FILES,records(),strict=True):
        assert len(data)<4000000
        print(name,len(data),data.count('\n')-1,flush=True)
        Path(name+'.csv').write_text(data)
