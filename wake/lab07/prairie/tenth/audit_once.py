"""Audit the final interventions without importing the generating modules."""
from collections import Counter,defaultdict
from audit import EDGE,parse,dec,fmt,mask,connected
from audit_grid import World,fields,records,reconstruct


def match_tails(a,s,r,ending):
    if not ending:
        first,stable,orbit,gap = fields(r,'first stable orbit s')
    else:
        first,stable,orbit,gap = fields(r,'first_'+ending+' stable_'+ending+' orbit_'+ending+' s_'+ending)
    a.restored(s,(int(first),int(stable)),orbit,gap)
    return gap not in ('inf','-')


def inspect_places(a,r,y,z,original,rows):
    parts = tuple(n-m for m,n in zip(z,y))
    assert min(parts)>=0 and sum(parts)>0
    assert r['received']==fmt(parts)
    c = Counter()
    # Generate the arrangements by a multiset recursion rather than ordering all six slots.
    def unique(remaining,prefix):
        if len(prefix)==6:
            yield tuple(prefix)
            return
        for value in remaining:
            if remaining[value]:
                remaining[value] -= 1
                yield from unique(remaining,prefix+[value])
                remaining[value] += 1
    for q in unique(Counter(parts),[]):
        if q==parts:
            continue
        c['tried'] += 1
        s = tuple(i+j for i,j in zip(q,z))
        if not all(v<=a.H*3 for v in s):
            continue
        c['within'] += 1
        if not all(k==a.slow or v%3==0 for k,v in zip(EDGE,s)):
            continue
        c['grid'] += 1
        if mask(s)!=mask(y):
            continue
        c['wet'] += 1
        row = rows.pop(fmt(s))
        assert row['increment']==fmt(q) and row['move']==a.pick(s)
        assert int(row['action'])==(a.pick(y)==a.pick(s))
        assert int(row['price'])==(a.prices(y)==a.prices(s))
        c['action'] += int(row['action'])
        c['price'] += int(row['price'])
        a.restored(s,records(row,'first stable'),row['orbit'],row['gap'])
        allowed = row['gap'] not in ('inf','-')
        tag = {(True,True):'tied_good',(False,False):'tied_bad',(True,False):'losses',
               (False,True):'gains'}[original,allowed]
        assert row['change']==tag
        c[tag] += 1
    assert not rows
    return c


def proof(a,h,old,rows):
    assert h==a.good(h)
    start = {h}
    agenda = [h]
    for s in agenda:
        e = rows.pop(fmt(s))
        u,v = a.good(s),a.dry(s)
        p = a.good(v)
        assert a.pick(s) in old and a.pick(v) in old
        assert fields(e,'send normal miss following after_pair')==(a.pick(s),fmt(u),fmt(v),a.pick(v),fmt(p))
        assert all(connected(x) for x in (s,u,v,p))
        for y in (u,p):
            if y not in start:
                start.add(y)
                agenda.append(y)
    assert not rows
    return len(start)


def compare_once():
    groups = {n:{r['id']:r for r in parse(n+'.tsv')} for n in ['opening','closing','eligible']}
    variants = defaultdict(dict)
    for r in parse('placed.tsv'):
        assert r['placed'] not in variants[r['id']]
        variants[r['id']][r['placed']] = r
    blocks = defaultdict(dict)
    for r in parse('blocks.tsv'):
        assert r['ready'] not in blocks[r['id']]
        blocks[r['id']][r['ready']] = r
    n = events = paired = small = 0
    initial,devices = set(),set()
    for i,e in enumerate(parse('lineage.tsv'),1):
        if e['joint']=='0':
            continue
        n += 1
        key = str(i)
        o,c,q = (groups[x].pop(key) for x in ('opening','closing','eligible'))
        a = World(e)
        h,tr,k,W,U,old,fresh = reconstruct(a,e)
        assert old==set(o['old'])
        t = next(j for j,s in enumerate(tr) if a.pick(s) not in old|{'-'})
        assert t+1==int(o['day'])<int(e['first'])
        x,y,z = tr[t],tr[t+1],a.dry(tr[t])
        assert fields(o,'before used next absent go')==(fmt(x),a.pick(x),fmt(y),fmt(z),a.pick(y))
        assert a.good(x)==y and a.pick(x) in fresh
        moves = [a.pick(v) for v in tr[t+1:]]
        switches = sum(m not in old|{'-'} for m in moves)
        periodic = sum(a.pick(v) not in old|{'-'} for v in W)
        mode = 'cycle' if periodic else 'transient' if switches else 'once'
        assert o['ordinary']==mode
        assert records(o,'another loop idle')==(switches-periodic,periodic,moves.count('-'))
        base = match_tails(a,y,c,'')
        assert base==bool(int(c['natural'])) and o['sW']==c['s']
        restricted = World(e,old)
        assert all(restricted.good(s)==a.good(s) for s in U)
        assert match_tails(restricted,y,c,'lock')==bool(int(c['locked']))
        assert match_tails(a,z,c,'skip')==bool(int(c['skipped']))
        retired = False
        if base:
            g = int(o['sW'])
            retired = a.universal(W,g,'S',old)
            assert retired==(o['alarm']=='no')
            if retired:
                assert int(o['quiet_gap'])==g
            else:
                assert o['quiet_gap']=='inf' and not a.universal(W,float('inf'),'S',old)
                seq = [int(x) for x in o['counter'].split(',')]
                probe = W[seq[0]]
                for v in seq[1:]:
                    assert v>=g
                    probe = a.dry(probe)
                    for _ in range(v):
                        probe = a.good(probe)
                probe = a.dry(probe)
                for _ in range(1,int(o['morning'])):
                    assert a.pick(probe) in old|{'-'}
                    probe = a.good(probe)
                assert a.pick(probe)==o['move'] and o['move'] not in old|{'-'}
        else:
            assert o['alarm']=='.'
        assert int(o['retired'])==(base and mode=='once' and retired)
        if int(o['retired']):
            assert int(o['sW'])==1 and not int(o['strict_wins'])
            assert len(W)==1 and not connected(z)
            small += proof(a,W[0],old,blocks.pop(key))
            events += 1
            spec = tuple(e.values())[:8]
            devices.add(spec)
            initial.add((spec,h))
        cc = inspect_places(a,o,y,z,base,variants.pop(key,{}))
        assert all(int(q[m])==cc[m] for m in q if m!='id')
        paired += cc['wet']
        if i==2865:
            assert fmt(a.dry(y))=='040300' and not connected(a.dry(y))
            assert fmt(a.good(dec('333606')))=='646663'
            assert h in a.walk(dec('333606'))[0]
    assert not any(groups.values()) and not variants and not blocks
    assert (n,events,len(initial),len(devices),paired,small)==(718,8,4,3,4032,30)
    return n,paired,small
