"""Natural movement records. Only the recorder and external checks know the graph."""
from csv import DictReader
from itertools import permutations
from random import Random

from blind import Observer, effect, translate
from panel import digits, edges, encode, orbit, row

NAMES = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcd'
DENSE = 'BBBBBBBBFBBRFBB'
ROTATING = 'FFFRRFFRRFFFFFF'
OMIT = {(0,1),(1,2),(2,0),(0,3),(3,4),(4,5),(5,0)}
EXTRA = encode(6,set(permutations(range(6),2))-OMIT)


def population(data):
    cases = {(int(p['n']),p['code']) for p in DictReader(data['panels']) if int(p['complete'])}
    cases.update((int(p['n']),p['code']) for p in DictReader(data['gaps']))
    cases.add((6,EXTRA))
    if len(cases)!=146 or sum(n for n,_ in cases)!=828:
        raise ValueError('class denominator')
    return sorted(cases)


def trial(j,x,r,buttons,out):
    seed = 1000000*j+1000*x+r
    rng = Random(seed)
    alphabet = NAMES[:len(buttons)]
    labels = list(alphabet)
    Random(seed+500000).shuffle(labels)
    recorder = Observer(alphabet)
    record,seen = [],set()
    coverage = stop = -1
    for tick in range(1,12*len(buttons)+1):
        options = out[x]
        k = options[rng.randrange(len(options))]
        x = buttons[k][1]
        name = labels[k]
        record.append(name)
        if coverage<0:
            seen.add(name)
            if len(seen)==len(buttons):
                coverage = tick
        if recorder.accept(name):
            stop = tick
            break
    if recorder.groups<len(out) or (stop>=0)!=(recorder.groups==len(out)):
        raise ValueError('incorrect certification')
    if stop>=0:
        # This external check never influences which edge is taken.
        recovered = recorder.table()
        mapping = {}
        for ch,arc in zip(labels,buttons):
            for i,v in zip(recovered[ch],arc):
                if mapping.setdefault(i,v)!=v:
                    raise ValueError('false identification')
        if len(set(mapping.values()))!=len(out):
            raise ValueError('collapsed positions')
    return coverage,stop,recorder.groups,(alphabet,''.join(record)),dict(zip(labels,buttons))


def summarize(pairs,limit):
    size = len(pairs)
    seen = sum(a>=0 for a,b in pairs)
    solved = sorted(b for a,b in pairs if b>=0)
    equal = sum(a==b and a>=0 for a,b in pairs)
    late = sum(a>=0 and b<0 for a,b in pairs)
    all_times = solved+[limit+1]*(size-len(solved))
    def quantile(q):
        t = all_times[(size*q+99)//100-1]
        return t if t<=limit else -1
    return (size,limit,seen,len(solved),equal,late,min(solved,default=-1),
            quantile(50),quantile(90))


def tests(code,chosen,records,programs,readings):
    if len(chosen)<2:
        raise ValueError('fewer than two completed records on '+code)
    for role,(j,x,r,view,_) in zip('LR',chosen):
        records.append(row(j,role,x,r,*view))
    (j,_,_,left,a),(_,_,_,right,b) = chosen
    tasks = [('replacement','34.03.40.34.03.40')] if code==DENSE else [
        ('composite','01.23.45'),('primitive','01')]
    keys = {digits(e):ch for ch,e in a.items()}
    for task,physical in tasks:
        word = ''.join(keys[e] for e in physical.split('.'))
        output,all_maps = translate(left,right,word)
        possible = {f for p,script,f in all_maps}
        if output is not None and effect(6,a,word)!=effect(6,b,output):
            raise ValueError('wrong translation')
        for p,script,f in all_maps:
            readings.append(row(j,task,digits(p),script,digits(f)))
        programs.append(row(j,task,physical,word,len(all_maps),len(possible),
                            output if output is not None else 'refuse',digits(effect(6,a,word))))


def experiment(data,verbose=False):
    trials = ['j,start,rep,all_seen,certified,groups']
    summary = ['j,n,code,m,automorphisms,trials,limit,all_seen,certified,at_coverage,seen_only,best,p50,p90']
    records = ['j,side,start,rep,alphabet,log']
    programs = ['j,task,physical,source,maps,effects,answer,physical_effect']
    readings = ['j,task,map,word,receiver_effect']
    for j,(n,code) in enumerate(population(data)):
        buttons = edges(n,code)
        out = [[k for k,(a,b) in enumerate(buttons) if a==x] for x in range(n)]
        pairs,chosen = [],[]
        for x in range(n):
            for r in range(64):
                seen,stop,groups,view,physical = trial(j,x,r,buttons,out)
                pairs.append((seen,stop))
                trials.append(row(j,x,r,seen,stop,groups))
                if stop>=0 and code in (DENSE,ROTATING) and len(chosen)<2:
                    chosen.append((j,x,r,view,physical))
        if code in (DENSE,ROTATING):
            tests(code,chosen,records,programs,readings)
        syms = len(orbit(n,code)[1])
        summary.append(row(j,n,code,len(buttons),syms,*summarize(pairs,12*len(buttons))))
        if verbose and (j+1)%30==0:
            print('Completed panels',j+1,flush=True)
    return dict(trials=trials,walks=summary,records=records,programs=programs,readings=readings)


if __name__=='__main__':
    from pathlib import Path
    data = {s:Path(s+'.csv').read_text().splitlines() for s in ('panels','gaps')}
    print(*experiment(data)['programs'],sep='\n')
