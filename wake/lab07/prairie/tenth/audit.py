"""Independent replay using undirected connectivity, explicit deposits and period detection."""
from collections import Counter, defaultdict
from csv import DictReader
from fractions import Fraction
from itertools import product, permutations
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EDGE = 'abcdxe'
NET = ('SL','SR','LT','RT','LR','ST')
WATER = dict(L='ac',R='bd',P='axd',Q='bxc',I='e')
CROSS = dict(X='x',U='ab',D='cd',V='aed',W='ceb')


def parse(name):
    with (ROOT/name).open() as f:
        yield from DictReader(f,delimiter='\t')


def paths(start,end):
    todo = [(start,'')]
    for seq,route in todo:
        if seq[-1]==end:
            yield route
            continue
        for i,ends in enumerate(NET):
            if seq[-1] in ends:
                other = ends.replace(seq[-1],'')
                if other not in seq:
                    todo.append((seq+other,route+EDGE[i]))


def fmt(h):
    return ''.join(format(z,'X') for z in h)


def dec(txt):
    return tuple(int(k,16) for k in txt)


def mask(h):
    return frozenset(k for k,v in zip(EDGE,h) if v)


@cache
def connected(h):
    vertices = {'L'}
    for _ in range(3):
        for e,v in zip(NET,h):
            if v and vertices.intersection(e):
                vertices.update(e)
    return 'R' in vertices


def score(signals,loop):
    missing = [i for i,v in enumerate(signals,1) if not v]
    first = min(missing,default=0)
    bad = sum(1 for d in missing if d>loop)
    rate = Fraction(bad,len(signals)-loop)
    if not missing:
        return ('H',0,0,1,0,0,rate)
    back = 0
    test = signals+signals[loop:]
    for k in range(first,len(test)):
        if test[k]:
            back = k+1
            break
    if rate:
        kind = 'D' if first>1 else 'F' if back else 'N'
        return (kind,first,back,0,'inf','inf',rate)
    return ('D' if first>1 else 'S',first,back,missing[-1]+1,len(missing),missing[-1],rate)


def compare(x,y):
    v = tuple(float(k) for k in x[4:6])
    w = tuple(float(k) for k in y[4:6])
    if v==w:
        return '='
    if v[0]<=w[0] and v[1]<=w[1]:
        return '+'
    if v[0]>=w[0] and v[1]>=w[1]:
        return '-'
    return '?'


class Test:
    def __init__(self,e):
        self.order = e['order']
        self.H = int(e['H'])
        self.q = int(e['q'])
        self.cut,self.phase = int(e['cut']),int(e['phase'])
        self.slow = e['slow']
        self.decay = tuple(int(e['wear']) if a==e['slow'] else 3 for a in EDGE)
        r = int(e['j'])*10+1
        s = int(e['l'])*10+3
        self.tariff = tuple(self.H*10+max(0,x) for x in (-r,r,s,-s))+(0,20*self.H+10*int(e['t'])+5)

    def prices(self,h,paths=WATER):
        toll = {m:k*3+10*z for m,k,z in zip(EDGE,self.tariff,h) if z}
        return {i:sum(toll[m] for m in p) for i,p in paths.items() if set(p)<=toll.keys()}

    def pick(self,h):
        fees = self.prices(h)
        assert len(fees)==len(set(fees.values()))
        return min(fees,key=fees.get) if fees else '-'

    def flow(self,h,m,alpha=False):
        raw = dict(zip(EDGE,h))
        for i in WATER.get(m,'')+('x' if alpha else ''):
            assert raw[i]
            raw[i] += 3*self.q
        base = {k:max(0,raw[k]-d) for k,d in zip(EDGE,self.decay)}
        out = dict(base)
        for k in self.order:
            units = (base[k]//3-self.H)//2
            if units>0:
                j = self.order.index(k)
                for n in (j-1,j+1):
                    if 0<=n<6:
                        out[self.order[n]] += 3*units
        return tuple(min(3*self.H,out[k]) for k in EDGE)

    def good(self,h):
        return self.flow(h,self.pick(h))

    def dry(self,h):
        return tuple(max(0,z-d) for z,d in zip(h,self.decay))

    def replay(self,h,pre=False):
        seen = {}
        moves = ''
        while h not in seen:
            seen[h] = len(seen)
            m = self.pick(h)
            if pre:
                fees = self.prices(h,CROSS)
                assert min(fees,key=fees.get)=='X' and m in 'LRI'
            moves += m
            h = self.flow(h,m,pre)
        u = seen[h]
        return list(seen),moves[:u]+'|'+moves[u:],u

    def result(self,h):
        v,_,k = self.replay(h)
        return score([connected(s) for s in v],k)

    def history(self):
        pre,p,i = self.replay((self.H*3,)*6,True)
        mid,m,j = self.replay(pre[i+self.cut])
        first = mid[self.phase+j]
        post,w,k = self.replay(self.dry(first))
        intact,u,n = self.replay(self.good(first))
        assert n==0
        return first,p,m,w,post,k,intact


def base():
    assert set(paths('S','T'))==set(WATER.values())
    assert set(paths('L','R'))==set(CROSS.values())
    all_profiles = {}
    history = {}
    install = {}
    orders = [''.join(z) for z in permutations(EDGE) if EDGE.index(z[0])<EDGE.index(z[-1])]
    for e in parse('seed.tsv'):
        v = e['trial']
        a = Test(e)
        install[v] = a
        assert orders[int(e['chain'])]==e['order']
        first,p,m,w,s,k,u = a.history()
        assert (p,m,w,fmt(first),fmt(s[0]))==tuple(e[key] for key in ['pre','normal','actual','before','wet'])
        assert len(u)==4 and k==3 and len(s[k:])==22
        assert [connected(z) for z in s]==[False,False]+[True]*23
        assert all(connected(z) for z in u)
        assert not any(z[4] for z in s)
        history[v] = s[k:],u,s[k-1]
        for arm,loop in [('W',s[k:]),('U',u)]:
            for i,h in enumerate(loop):
                all_profiles[v,arm,str(i)] = h
        all_profiles[v,'W','-1'] = s[k-1]
    assert set(install)==set('ABCDE') and history['B']==history['C'] and history['D']==history['E']
    marks = {}
    for e in parse('profiles.tsv'):
        v,arm,j = (e[z] for z in 'trial arm phase'.split())
        key = v,arm,j
        h = all_profiles[key]
        assert fmt(h)==e['before'] and int(e['total'])==sum(h)
        a = install[v]
        d,next_state = a.dry(h),a.good(h)
        n,x = 1,d
        while connected(x):
            x = a.dry(x)
            n += 1
        assert n==int(e['margin'])
        z = tuple(y-x for x,y in zip(d,next_state))
        run,word,k = a.replay(d)
        scores = score([connected(x) for x in run],k)
        assert (word,fmt(d),fmt(z),sum(z))==(e['moves'],e['after'],e['delta'],int(e['denied']))
        assert tuple(map(str,scores))==tuple(e[k] for k in 'kind first_loss first_back stable bad last rate'.split())
        assert key not in marks
        marks[key] = scores,a.pick(h),z
    assert set(marks)==set(all_profiles)
    for name,total in [('days',225),('cross',440)]:
        checked = set()
        for e in parse(name+'.tsv'):
            v,w,u = e['trial'],int(e['w']),int(e['u'])
            t = [i for i in range(3,48) if (i-4)%22==w and (i-1)%4==u and i>=4]
            if name=='days':
                if w==-1:
                    assert u==2
                    t = [3]
                assert [int(e['day'])]==t
            else:
                assert 0<=w<22 and 0<=u<4 and int(e['first_day'])==(t or [0])[0]
            x,wx,dx = marks[v,'W',str(w)]
            y,uy,dy = marks[v,'U',str(u)]
            assert (e['W'],e['U'],e['diff'])==(x[0],y[0],compare(x,y))
            assert e['speed']=='.' and not (x[1]==y[1]==1 and x[3] and y[3])
            assert int(e['equal_move'])==(wx==uy)
            assert int(e['equal_load'])==(len(WATER[wx])==len(WATER[uy]))
            assert int(e['equal_delta'])==(dx==dy)
            assert (v,w,u) not in checked
            checked.add((v,w,u))
        assert len(checked)==total
    return install,history,all_profiles


def controlled(tests,loops,profiles):
    actual = defaultdict(dict)
    for e in parse('denied.tsv'):
        key = e['trial'],int(e['day']),int(e['units'])
        pair = e['w_cut'],e['u_cut']
        assert pair not in actual[key]
        actual[key][pair] = tuple(e[k] for k in 'identical W U w_bad u_bad w_last u_last diff'.split())
    totals = {(r['trial'],int(r['day']),int(r['units'])):tuple(map(int,list(r.values())[3:]))
              for r in parse('amount.tsv')}
    choices = defaultdict(dict)
    for r in parse('clones.tsv'):
        key = r['trial'],r['arm'],r['phase']
        alt = r['test'],dec(r['alt'])
        assert alt not in choices[key]
        choices[key][alt] = r
    counts = {(r['trial'],r['arm'],r['phase']):tuple(map(int,list(r.values())[3:]))
              for r in parse('filters.tsv')}
    actions = defaultdict(dict)
    for r in parse('switch.tsv'):
        key = r['trial'],r['arm'],r['phase']
        pick = int(r['when']),r['other']
        assert pick not in actions[key]
        actions[key][pick] = r
    for v in 'ABD':
        a = tests[v]
        w,u,early = loops[v]
        slow = EDGE.index(a.slow)
        queue = {key:x for key,x in profiles.items() if key[0]==v}
        targets = defaultdict(list)
        for key,h in queue.items():
            targets[a.good(h)].append((key,h))
        same = Counter()
        budget = defaultdict(list)
        seen = 0
        for raw in product(range(5),repeat=5):
            for n in range(13):
                h = [3*r for r in raw]
                h.insert(slow,n)
                h = tuple(h)
                seen += 1
                z = a.good(h)
                for key,s in targets.get(z,()):
                    if h!=s and mask(h)==mask(s) and a.pick(h)==a.pick(s):
                        same[key] += 1
                        if sum(h)==sum(s):
                            budget[key].append(h)
        assert seen==40625
        changes = {}
        for key,h in queue.items():
            yes,no = a.good(h),a.dry(h)
            original = a.result(no)
            changes[h] = defaultdict(dict)
            ranges = [range(i,j+1,1 if k==slow else 3) for k,(i,j) in enumerate(zip(no,yes))]
            for z in product(*ranges):
                drop = tuple(p-q for p,q in zip(yes,z))
                if sum(drop):
                    changes[h][sum(drop)][fmt(drop)] = a.result(z)
                else:
                    assert a.result(z)[0]=='H'
            strict = 0
            for kind,alt in [('budget',r) for r in budget[key]]+[
                    ('slow',h[:slow]+(n,)+h[slow+1:]) for n in range(1,13) if n!=h[slow]]:
                r = choices[key].pop((kind,alt))
                hit = a.dry(alt)
                same_next = a.good(alt)==yes and a.pick(alt)==a.pick(h)
                fees = a.prices(alt)==a.prices(h)
                both = fees and mask(hit)==mask(no) and sum(hit)==sum(no) and kind=='budget'
                strict += both
                assert (fmt(h),fmt(yes),fmt(no),fmt(hit),a.pick(h),a.pick(alt))==tuple(
                    r[x] for x in 'before normal base_hit alt_hit move other'.split())
                assert (same_next,fees,mask(hit)==mask(no),sum(hit)==sum(no),both)==tuple(
                    int(r[x]) for x in 'same_next same_cost same_wet same_units strict'.split())
                if same_next:
                    x = a.result(hit)
                    assert (x[0],str(x[4]),str(x[5]),compare(x,original))==tuple(
                        r[k] for k in 'alt_result new_bad new_last diff'.split())
                else:
                    assert r['diff']==r['alt_result']=='.'
            assert not choices.pop(key,{})
            assert counts.pop(key)==(seen,same[key],len(budget[key]),strict)
            states,_,index = a.replay(no)
            front = []
            for d,s in enumerate(states,1):
                front.append(connected(s))
                other = set(a.prices(s))-{a.pick(s)}
                for m in other or ['-']:
                    r = actions[key].pop((d,m))
                    assert (fmt(s),a.pick(s),str(int(all(front))),str(int(d>index)))==tuple(
                        r[x] for x in 'dawn base intact recurrent'.split())
                    if m=='-':
                        assert r['after']=='.'
                        continue
                    tail,word,i = a.replay(a.flow(s,m))
                    got = score(front+[connected(k) for k in tail],d+i)
                    assert tuple(map(str,(got[0],*got[3:],word)))==tuple(
                        r[k] for k in 'result stable bad last rate after'.split())
            assert not actions.pop(key)
        for d in range(3,48):
            first = changes[early if d==3 else w[(d-4)%22]]
            second = changes[u[(d-1)%4]]
            for n in (first.keys() & second.keys()) or [0]:
                key = v,d,n
                tallies = [Counter(),Counter()]
                for p,x in first[n].items():
                    for q,y in second[n].items():
                        diff = compare(x,y)
                        tallies[1][diff] += 1
                        if p==q:
                            tallies[0][diff] += 1
                        result = (int(p==q),x[0],y[0],x[4],y[4],x[5],y[5],diff)
                        assert actual[key].pop((p,q))==tuple(map(str,result))
                assert not actual.pop(key,{})
                assert totals.pop(key)==tuple(i for t in tallies for i in (sum(t.values()),*(t[k] for k in '+=-?')))
    assert not (choices or counts or actions or totals or actual)


def check_sequences(tests,histories):
    for v in 'ABD':
        a = tests[v]
        W,U,early = histories[v]
        def lines(file):
            return [r for r in parse(file+'.tsv') if r['trial']==v]
        rows = lines('states')
        slot = {dec(r['state']):i+1 for i,r in enumerate(rows)}
        n = len(slot)
        dry,wet = [0],[0]
        live,safe,recover = set(),set(),set()
        for h,i in slot.items():
            r = rows[i-1]
            assert fmt(a.dry(h))==r['dry'] and fmt(a.good(h))==r['wet']
            dry.append(slot[a.dry(h)])
            wet.append(slot[a.good(h)])
            if connected(h):
                live.add(i)
            outcome = a.result(h)
            if outcome[0]=='H':
                safe.add(i)
            if outcome[3]:
                recover.add(i)
        space = set(range(1,n+1))
        inputs = set(slot[h] for h in W+U)
        while True:
            old = len(inputs)
            inputs.update({dry[i] for i in inputs})
            inputs.update({wet[i] for i in inputs})
            if len(inputs)==old:
                break
        assert inputs==space
        dead = space-recover
        while True:
            sub = {i for i in dead if dry[i] in dead and wet[i] in dead}
            if sub==dead:
                break
            dead = sub
        assert {slot[dec(r['state'])] for r in lines('closed')}==dead
        for i,r in enumerate(rows,1):
            assert tuple(int(r[k]) for k in 'core live safe stable possible'.split())==(
                True,i in live,i in safe,i in recover,i not in dead)
        PASS = {'P':live,'S':safe,'R':recover}
        bare = (dry,wet)
        strict = tuple([i if i in live else 0 for i in m] for m in bare)
        origins = [tuple(slot[h] for h in seq) for seq in (W,U)]
        target = {(r['test'],r['W'],r['U']):r for r in lines('ensembles')}
        def decision(seq,group):
            n = sum(i in group for i in seq)
            return 'A' if n==len(seq) else 'Y' if n else 'N'
        def weight(bag,m):
            return tuple(sorted(set(m[i] for i in bag)))
        for checks,steps,limit in [('PS',strict,None),('R',bare,13)]:
            seen = set()
            layer = {tuple(origins):''}
            hits = {}
            length = 0
            while layer and (limit is None or length<limit):
                following = {}
                length += 1
                for (w,u),p in layer.items():
                    for bit,m in enumerate(steps):
                        t = weight(w,m),weight(u,m)
                        if bit==0:
                            for test in checks:
                                tag = (test,decision(t[0],PASS[test]),decision(t[1],PASS[test]))
                                hits.setdefault(tag,p+'0')
                        if t not in seen:
                            following[t] = p+str(bit)
                            seen.add(t)
                        if length==1:
                            break
                layer = following
            for k,r in target.items():
                if k[0] not in checks:
                    continue
                assert r['witness']==hits.get(k,'-')
                if checks=='PS':
                    assert r['status']=='closed' and int(r['vertices'])==len(seen)
                else:
                    assert k in hits and int(r['through'])>=length
        for r in lines('languages'):
            q = r['test']
            x,y = int(r['w']),int(r['u'])
            d = next((j for j in range(4,48) if (j-4)%22==x and (j-1)%4==y),0)
            assert d==int(r['day'])
            edges = bare if q=='R' else strict
            opened = set()
            look = [(origins[0][x],origins[1][y],'')]
            w_only = u_only = '-'
            for s,t,p in look:
                x0,y0 = edges[0][s],edges[0][t]
                if x0 in PASS[q] and y0 not in PASS[q] and w_only=='-':
                    w_only = p+'0'
                if x0 not in PASS[q] and y0 in PASS[q] and u_only=='-':
                    u_only = p+'0'
                if w_only!='-' and u_only!='-':
                    break
                for b in range(2 if p else 1):
                    k = edges[b][s],edges[b][t]
                    if k not in opened:
                        opened.add(k)
                        look.append((*k,p+str(b)))
            assert (r['w_only'],r['u_only'])==(w_only,u_only)
        z,_,i = a.replay(a.dry(W[13]))
        late = z[i:]
        z,_,i = a.replay(a.dry(early))
        anchors = {'late':late,'early':z[i:]}
        for e in lines('rescue'):
            h = anchors[e['source']][int(e['index'])]
            assert fmt(h)==e['state']
            goal = dead if e['goal']=='lose' else recover
            word = e['witness']
            if word=='-':
                assert slot[h] in dead and goal==recover
            else:
                assert '0' in word
                result = None
                for length in range(1,len(word)+1):
                    for symbols in product('01',repeat=length):
                        if '0' not in symbols:
                            continue
                        pos = slot[h]
                        for ch in symbols:
                            pos = bare[int(ch)][pos]
                        if pos in goal:
                            result = ''.join(symbols)
                            break
                    if result:
                        break
                assert result==word
        for e in lines('exhibits'):
            arm = {'W':W,'U':U,'F':late[-1:]}[e['arm']]
            h = arm[int(e['phase'])]
            record = [fmt(h)]
            actions = ''
            for ch in e['word']:
                actions += a.pick(h) if ch=='1' else '-'
                h = a.good(h) if ch=='1' else a.dry(h)
                record.append(fmt(h))
            s = slot[h]
            full = all(slot[dec(t)] in live for t in record[1:])
            assert (','.join(record),actions,fmt(h))==(e['inputs'],e['water'],e['end'])
            assert (full,full and s in safe,s in recover,s in dead)==tuple(
                int(e[k]) for k in 'until intact stable no_cure'.split())
