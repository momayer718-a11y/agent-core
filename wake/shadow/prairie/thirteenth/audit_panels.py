"""Audit finite panels by prefixing commands instead of appending them."""
from collections import Counter, defaultdict
from csv import DictReader
from itertools import permutations, product
from math import comb, factorial


def check(condition,reason):
    if not condition:
        raise ValueError(reason)


def ints(r,fields):
    return tuple(int(r[k]) for k in fields.split())


def pack(v):
    return ''.join(str(x) for x in v)


def decode(n,code):
    result = []
    offset = 0
    for u in range(n):
        for v in range(u+1,n):
            tag = code[offset]
            offset += 1
            check(tag in ('F','B','R'),'pair tag')
            if tag!='R':
                result.append((u,v))
            if tag!='F':
                result.append((v,u))
    check(offset==len(code),'code length')
    return sorted(result)


def word_effect(n,arcs,s):
    word = [tuple(map(int,k)) for k in s.split('.')] if s else []
    check(set(word)<=set(arcs),'unavailable button')
    result = []
    for x in range(n):
        for a,b in word:
            if x==a:
                x = b
        result.append(x)
    return tuple(result),len(word)


def strong(n,arcs):
    for source in range(n):
        visited = {source}
        for _ in range(n-1):
            visited |= {v for u,v in arcs if u in visited}
        if len(visited)!=n:
            return False
    return True


def family(n,arcs):
    keys = set()
    autos = []
    own = sum(1<<(n*a+b) for a,b in arcs)
    for p in permutations(range(n)):
        mask = sum(1<<(n*p[a]+p[b]) for a,b in arcs)
        keys.add(mask)
        if mask==own:
            autos.append(p)
    check(len(keys)*len(autos)==factorial(n),'class cardinality')
    return keys,autos


class Space:
    def __init__(self,n):
        self.n = n
        self.values = list(product(range(n),repeat=n))
        self.unit = [n**(n-1-i) for i in range(n)]
        self.initial = sum(i*w for i,w in enumerate(self.unit))
        self.ranks = [len(set(f)) for f in self.values]
        self.limit = n**n-factorial(n)+1

    def distances(self,arcs):
        # A new first command a->b replaces f[a] with f[b] and nothing else.
        commands = [(a,b,self.unit[a]) for a,b in arcs]
        dist = [-1]*len(self.values)
        dist[self.initial] = 0
        queue = [self.initial]
        for i in queue:
            f = self.values[i]
            k = dist[i]+1
            for a,b,w in commands:
                j = i+w*(f[b]-f[a])
                if dist[j]<0:
                    dist[j] = k
                    queue.append(j)
        return dist

    def classes(self,dist,autos):
        n = self.n
        frequency = Counter()
        kinds = {}
        rigid = len(autos)==1
        for i,length in enumerate(dist):
            if length<0:
                continue
            f = self.values[i]
            ok = True
            if not rigid:
                for p in autos[1:]:
                    if any(f[p[x]]!=p[f[x]] for x in range(n)):
                        ok = False
                        break
            frequency[length,self.ranks[i],int(ok)] += 1
            if length:
                key = 'ambiguous' if not ok else 'button' if length==1 else 'compound'
                kinds[key] = min(length,kinds.get(key,length))
        return frequency,kinds

    def examples(self,rows,kinds,arcs,autos,dist):
        check(len(rows)==len(kinds) and {r['kind'] for r in rows}==set(kinds),'example types')
        for r in rows:
            f,d = word_effect(self.n,arcs,r['word'])
            idx = sum(x*w for x,w in zip(f,self.unit))
            check(pack(f)==r['effect'] and d==int(r['length'])==dist[idx]==kinds[r['kind']],
                  'nonminimal or wrong example')
            alternatives = {}
            for p in autos:
                other = [None]*self.n
                for x,y in enumerate(f):
                    other[p[x]] = p[y]
                alternatives[pack(p)] = pack(other)
            if r['kind']=='ambiguous':
                other = alternatives[r['alternative_map']]
                x = int(r['disputed_start'])
                check(other==r['other_effect'] and other[x]!=r['effect'][x],'false disagreement')
            else:
                check(set(alternatives.values())=={r['effect']} and
                      not (r['alternative_map'] or r['other_effect'] or r['disputed_start']),
                      'ambiguous translation')


def groups(rows):
    by_code = defaultdict(list)
    for r in rows:
        by_code[r['code']].append(r)
    return by_code


def compare_price(space,code,arcs,dist,base,case,counts,size):
    joint = Counter((a,b) for a,b in zip(base,dist) if a>=0)
    check(all(a<=b for a,b in joint),'lost capacity')
    check(joint=={ints(r,'base_length new_length'):int(r['count']) for r in counts}
          and len(counts)==len(joint),'price distribution')
    equal = sum(q for (a,b),q in joint.items() if a==b)
    extra = max(b-a for a,b in joint)
    check(ints(case,'labeled effects equal slower max_base max_new max_extra')==
          (size,space.limit,equal,space.limit-equal,max(base),max(dist),extra),'price counts')
    i = next(i for i,(x,y) in enumerate(zip(base,dist)) if y-x==extra)
    f = space.values[i]
    check(case['code']==code and case['effect']==pack(f),'worst price example')
    every = list(permutations(range(space.n),2))
    for key,graph,length in [('base_word',every,base[i]),('new_word',arcs,dist[i])]:
        check(word_effect(space.n,graph,case[key])==(f,length),'price program')


def verify(data):
    def table(name):
        return list(DictReader(data[name]))
    lengths,examples = groups(table('lengths')),groups(table('examples'))
    prices,costs = groups(table('price')),groups(table('costs'))
    budgets = {ints(r,'n removed'):r for r in table('budget')}
    distribution = {ints(r,'n removed portable'):ints(r,'classes labeled') for r in table('diversity')}
    price_cases = set()
    totals = [0,0,0]
    for n in range(3,7):
        space = Space(n)
        pairs = n*(n-1)//2
        seen = set()
        base = space.distances(tuple(permutations(range(n),2)))
        for r in table('panels'):
            if int(r['n'])!=n:
                continue
            code = r['code']
            check('B' not in code or code=='B'*pairs,'first population')
            arcs = decode(n,code)
            keys,autos = family(n,arcs)
            check(not keys & seen,'repeated first class')
            seen |= keys
            d = base if len(arcs)==2*pairs else space.distances(arcs)
            freq,kinds = space.classes(d,autos)
            expected = {ints(h,'length rank portable'):int(h['count']) for h in lengths[code]}
            check(freq==expected and len(lengths[code])==len(freq),'lengths '+code)
            size = sum(freq.values())
            portable = sum(q for (_,_,ok),q in freq.items() if ok)
            stats = (len(keys),len(autos),int(strong(n,arcs)),len(arcs),freq[1,n-1,1],
                     size,portable,int(size==space.limit),int(portable==space.limit),
                     max(d),max(k for k,rk,ok in freq if ok))
            check(tuple(int(v) for v in list(r.values())[2:])==stats,'summary '+code)
            check((size==space.limit)==strong(n,arcs),'capacity criterion')
            space.examples(examples[code],kinds,arcs,autos,d)
        check(len(seen)==2**pairs+1,'first denominator')
        totals[0] += len(seen)
        found = False
        for k in range(n-1):
            seen = set()
            types,weights = Counter(),Counter()
            for r in table('gaps'):
                if ints(r,'n removed')!=(n,k):
                    continue
                code = r['code']
                arcs = decode(n,code)
                keys,autos = family(n,arcs)
                check(len(arcs)==2*pairs-k and not keys & seen,'gap class')
                seen |= keys
                d = base if k==0 else space.distances(arcs)
                freq,_ = space.classes(d,autos)
                count = sum(q for (_,_,ok),q in freq.items() if ok)
                check(sum(freq.values())==space.limit and strong(n,arcs),'incomplete gap case')
                check(ints(r,'labeled automorphisms portable full')==
                      (len(keys),len(autos),count,int(count==space.limit)),'gap accounting')
                check((count==space.limit)==(len(autos)==1),'rigidity test')
                types[count] += 1
                weights[count] += len(keys)
                if count==space.limit and not found:
                    case, = prices[code]
                    compare_price(space,code,arcs,d,base,case,costs[code],len(keys))
                    price_cases.add(code)
            found |= bool(types[space.limit])
            for v in types:
                check(distribution.pop((n,k,v))==(types[v],weights[v]),'portable totals')
            total = comb(2*pairs,k)
            intact = len(seen)
            check(intact==comb(pairs,k)*2**k,'pair count')
            check(ints(budgets.pop((n,k)),'total pair_missing complete full classes_complete classes_full')
                  ==(total,total-intact,intact,weights[space.limit],sum(types.values()),types[space.limit]),
                  'budget counts')
            totals[1] += total
            totals[2] += weights[space.limit]
        print('Prefix exploration checked size',n,flush=True)
    check(not budgets and not distribution and set(prices)==set(costs)==price_cases,'extra records')
    check(totals==[33868,33368,12150],'panel totals')
    check(len(table('panels'))==len(examples)==len(lengths)==78 and len(table('gaps'))==102,
          'panel count')
