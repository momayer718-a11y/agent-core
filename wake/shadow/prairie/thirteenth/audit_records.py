"""Check sampled streams by replay and offline connected components."""
from collections import Counter
from csv import DictReader
from itertools import permutations
from random import Random
from string import ascii_lowercase, ascii_uppercase

from audit_panels import check, decode, family, ints, pack, strong, word_effect

ALPHABET = ascii_uppercase+ascii_lowercase
REMOVED = {(0,1),(1,2),(2,0),(0,3),(3,4),(4,5),(5,0)}


def population(data):
    cases = {(int(r['n']),r['code']) for r in DictReader(data['panels']) if r['strong']=='1'}
    cases |= {(int(r['n']),r['code']) for r in DictReader(data['gaps'])}
    added = ''.join('R' if (a,b) in REMOVED else 'F' if (b,a) in REMOVED else 'B'
                    for a in range(6) for b in range(a+1,6))
    cases.add((6,added))
    check(Counter(n for n,_ in cases)=={3:3,4:7,5:25,6:111},'observational population')
    return sorted(cases)


def chart(m,log):
    # log consists of event numbers. Represent an adjacency list by bits.
    adj = [0]*(2*m)
    for x,y in zip(log,log[1:]):
        a,b = 2*x+1,2*y
        adj[a] |= 1<<b
        adj[b] |= 1<<a
    classes = [-1]*(2*m)
    k = 0
    todo = (1<<(2*m))-1
    while todo:
        active = todo & -todo
        while active:
            bit = active & -active
            active -= bit
            v = bit.bit_length()-1
            classes[v] = k
            todo ^= bit
            active |= adj[v] & todo
        k += 1
    return k,list(zip(classes[::2],classes[1::2]))


def check_chart(arcs,log,n,done):
    m = len(arcs)
    count,diagram = chart(m,log)
    check(all(x!=y for x,y in diagram) and len(set(diagram))==m,'inconsistent chart')
    pairs = {tuple(sorted(e)) for e in diagram}
    check((len(pairs)*2==count*(count-1))==done==(count==n),'certificate')
    endpoints = set()
    for arc,match in zip(arcs,diagram):
        endpoints.update(zip(match,arc))
    check(len(endpoints)==count and len({v for k,v in endpoints})==n,'wrong endpoint')
    if done:
        check(chart(m,log[:-1])[0]==n+1,'earlier certificate')
    return count


def choose(rng,limit):
    k = limit.bit_length()
    while True:
        a = rng.getrandbits(k)
        if a<limit:
            return a


def sample(index,n,arcs,adj,trial):
    j,pos,rep,seen,stop,groups = ints(trial,'j start rep all_seen certified groups')
    seed = j*1000000+pos*1000+rep
    m = len(arcs)
    check((j,pos,rep)==index,'trial index')
    gen = Random(seed+500000)
    names = list(range(m))
    for last in range(m-1,0,-1):
        other = choose(gen,last+1)
        names[other],names[last] = names[last],names[other]
    physical = [None]*m
    for key,e in zip(names,arcs):
        physical[key] = e
    gen = Random(seed)
    log,appeared = [],set()
    cover = -1
    check(stop==-1 or 0<stop<=12*m,'stopping window')
    for _ in range(12*m if stop<0 else stop):
        options = adj[pos]
        button = options[choose(gen,len(options))]
        pos = arcs[button][1]
        log.append(names[button])
        if cover<0:
            appeared.add(button)
            if len(appeared)==m:
                cover = len(log)
    check(seen==cover and (stop<0 or 0<seen<stop),'coverage')
    count = check_chart(physical,log,n,stop>=0)
    check(count==groups,'group count')
    return log,physical


def execute(table,word):
    # Start with a distinct physical marker at each position. Moves transport
    # entire groups of markers, leaving empty positions behind.
    bags = [{i} for i in range(6)]
    for letter in word:
        a,b = table[ALPHABET.index(letter)]
        bags[b] |= bags[a]
        bags[a] = set()
    return pack([next(j for j,bag in enumerate(bags) if i in bag) for i in range(6)])


def translations(data,clips):
    records = list(DictReader(data['records']))
    programs = list(DictReader(data['programs']))
    readings = list(DictReader(data['readings']))
    check((len(records),len(programs),len(readings))==(4,3,7),'example coverage')
    for r in records:
        x,t,log,physical = clips[int(r['j'])][int(r['side']=='R')]
        check(ints(r,'start rep')==(x,t) and r['alphabet']==ALPHABET[:len(physical)]
              and r['log']==''.join(ALPHABET[k] for k in log),'record choice')
    for r in programs:
        j,task = int(r['j']),r['task']
        (_,_,log_a,world_a),(_,_,log_b,world_b) = clips[j]
        a = chart(len(world_a),log_a)[1]
        b = chart(len(world_b),log_b)[1]
        check(r['source']==''.join(ALPHABET[world_a.index(tuple(map(int,e)))]
                                   for e in r['physical'].split('.')),'source program')
        target = pack(word_effect(6,world_a,r['physical'])[0])
        check(target==r['physical_effect']==execute(world_a,r['source']),'physical effect')
        correct = set()
        for p in permutations(range(6)):
            # Move the receiver into the source's recovered coordinates.
            pulled = [(p[i],p[k]) for i,k in b]
            if set(pulled)!=set(a):
                continue
            script = ''.join(ALPHABET[pulled.index(a[ALPHABET.index(ch)])] for ch in r['source'])
            mapping = pack(p.index(k) for k in range(6))
            correct.add((mapping,script,execute(b,script)))
        listed = {(v['map'],v['word'],v['receiver_effect']) for v in readings
                  if v['j']==str(j) and v['task']==task}
        values = {f for _,_,f in correct}
        check(listed==correct and ints(r,'maps effects')==(len(correct),len(values)),
              'incomplete interpretations')
        if len(values)>1:
            check(r['answer']=='refuse','unsafe translation')
        else:
            check(r['answer'] in {w for _,w,_ in correct} and
                  execute(world_b,r['answer'])==target,'translated behavior')


def periodic(data):
    r, = DictReader(data['periodic'])
    a = [tuple(map(int,s)) for s in r['edges_a'].split('.')]
    b = [tuple(map(int,s)) for s in r['edges_b'].split('.')]
    condition = set(permutations(range(6),2))-REMOVED
    period = r['period']
    check(len(family(6,condition)[1])==1 and strong(6,condition),'counterexample rigidity')
    check(period==ALPHABET[:23] and len(a)==len(b)==23 and set(a)==set(b)==condition,
          'periodic inventory')
    shift = int(r['shift'])
    check(a[shift:]+a[:shift]==b,'other reading')
    for table,key in [(a,'first_a'),(b,'first_b')]:
        check(table[0][0]==0 and all(x[1]==y[0] for x,y in zip(table,table[1:]+table[:1])),
              'unrealizable record')
        choices = [name for name,edge in zip(period,table) if set(edge)=={0,1}]
        check(choices==[r[key]],'first merge')
    check(r['first_a']!=r['first_b'] and chart(23,list(range(23))*2)[0]==int(r['groups']),
          'periodic ambiguity')


def verify(data):
    stream = iter(DictReader(data['trials']))
    total = Counter()
    clips = {}
    for j,((n,code),summary) in enumerate(zip(population(data),DictReader(data['walks']),strict=True)):
        arcs = decode(n,code)
        adj = [[k for k,(a,b) in enumerate(arcs) if a==p] for p in range(n)]
        syms = len(family(n,arcs)[1])
        check(summary['code']==code and ints(summary,'j n m automorphisms')==(j,n,len(arcs),syms),
              'wrong panel')
        pairs = []
        for x in range(n):
            for r in range(64):
                trial = next(stream)
                log,raw = sample((j,x,r),n,arcs,adj,trial)
                seen,stop = ints(trial,'all_seen certified')
                if stop>=0 and j in (72,143) and len(clips.setdefault(j,[]))<2:
                    clips[j].append((x,r,log,raw))
                pairs.append((seen,stop))
        size = len(pairs)
        have = sum(seen>=0 for seen,_ in pairs)
        done = sum(stop>=0 for _,stop in pairs)
        times = sorted(stop if stop>=0 else 10**6 for _,stop in pairs)
        def at(q):
            t = times[(q*size-1)//100]
            return -1 if t==10**6 else t
        stats = (size,12*len(arcs),have,done,0,have-done,min(times) if done else -1,at(50),at(90))
        check(ints(summary,'trials limit all_seen certified at_coverage seen_only best p50 p90')==stats,
              'wrong sample summary')
        total.update({'size':size,'all':have,'done':done,'rigid':done if syms==1 else 0})
        if (j+1)%50==0:
            print('Offline record checks:',j+1,flush=True)
    check(next(stream,None) is None and total==Counter(size=52992,all=50062,done=49922,rigid=18580),
          'sample denominator')
    translations(data,clips)
    periodic(data)
    print('Checked 52,992 traces, seven interpretations and the two periodic readings.',flush=True)
