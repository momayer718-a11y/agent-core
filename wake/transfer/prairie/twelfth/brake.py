"""One passive change. Retain the multiplicity of every unused grain bit."""
from csv import DictReader
from pathlib import Path
from collections import defaultdict,Counter
from plates import ALL,FRAMES,Frame,code,V,ZERO,csv
from opening import SCORE

ROOT = Path(__file__).resolve().parent
TIMES = (7,8,9,12,13)
FILES = ('drag','braking','after','coverage','witness')
STAT = ('runs','decided','wired','wrong_on','wrong_off','lost_truth','empty','unique',
        'blind_lost','blind_empty','blind_wrong','blind_decided','dissipated')


def read(label):
    with (ROOT/(label+'.csv')).open(encoding='utf-8') as f:
        yield from DictReader(f)


def context():
    by_group = defaultdict(list)
    for r in read('assemblies'):
        if r['connected']=='1':
            key = (r['frame'],int(r['start']),int(r['equiv'],2))
            by_group[key].append(int(r['wiring'],2))
    return by_group


def submasks(mask):
    sub = mask
    options = [sub]
    while sub:
        sub = (sub-1)&mask
        options.append(sub)
    return options[::-1]


def eligible(frame,banks):
    on,_ = frame.marks(banks)
    return sum(b for i,j,b in frame.joints if on&b and
               (len(banks[i])>1 or len(banks[j])>1))


def options(mask,sub):
    yield 'uniform_bits',2**(9-mask.bit_count()),sub
    if sub==0:
        yield 'smooth',1,0
    if sub==mask:
        yield 'rough',1,ALL
    if sub.bit_count()==1:
        yield 'one',1,sub
    if sub==0 and mask!=ALL:
        yield 'one',9-mask.bit_count(),(ALL^mask)&-(ALL^mask)


def friction(frame,sub,older,x):
    v = tuple(p-8*q for p,q in zip(x,older))
    b = frame.action(sub,v)
    old = sum((8*y)**2 for y in v)
    new = sum((8*y+f)**2 for y,f in zip(v,b))
    return b,old-new


def after(frame,w,path,banks,force):
    motion = frame.continue_motion(w,path[-2],path[-1],7,force,8**6)
    live = tuple(frame.follow(motion,banks,path[-2],force))
    blind = tuple(frame.follow(motion,banks,path[-2])) if force!=ZERO else live
    return motion,live,blind


def first_time(rows,condition):
    return next((t+6 for t,r in enumerate(rows) if condition(r)),-1)


def collect():
    data = [('frame','wiring','start','eligible','drag','weight','energy_drop',
             'locked','excluded','first_decided','first_wired','equals','first_blind_loss',
             'first_blind_empty','blind_locked','blind_excluded','first_loss','first_empty')]
    stats = [('frame','cohort','policy','t',*STAT)]
    traffic = [('frame','cohort','policy','runs','perfect_two','perfect_reach',*SCORE)]
    coverage = [('frame','wiring','start','eligible','effective_masks','grain_success',
                 'unique_success','single_success','first_win','first_loss','first_active_loss')]
    witness = [('case','frame','wiring','start','grain','eligible','drag','locked','excluded','twin')]
    devices = {k:Frame(k) for k in FRAMES}
    results = defaultdict(Counter)
    use = defaultdict(Counter)
    sample = {}
    for (name,start,leader),ws in sorted(context().items()):
        f = devices[name]
        cohort = 'open' if len(ws)>1 else 'settled'
        init = f.chain(leader,start,n=6,base=1)
        src = tuple(f.follow(init))[-1]
        can = eligible(f,src)
        assert (len(ws)>1)==any(len(c)>1 for c in src)
        hits = {w:Counter() for w in ws}
        first = defaultdict(dict)
        for sub in submasks(can):
            force,loss = friction(f,sub,init[-2],init[-1])
            group = {w:after(f,w,init,src,force) for w in ws}
            weight = 2**(9-can.bit_count())
            for w,(motion,live,blind) in group.items():
                def determined(s):
                    return f.marks(s)==(w,w^ALL)
                def wired(s):
                    return f.marks(s)[0]==w
                def bad(s):
                    return not f.truth_survives(w,s)
                def empty(s):
                    return not all(s)
                bad0,empty0,bad1,empty1 = (first_time(z,test) for z in (blind,live)
                                             for test in (bad,empty))
                for t in TIMES:
                    k = t-6
                    same = [v for v in ws if group[v][0][:k+1]==motion[:k+1]]
                    on,off = f.marks(live[k])
                    bon,boff = f.marks(blind[k])
                    wrong_on = bool(on&~w)
                    wrong_off = bool(off&w)
                    wrong = bool(bon&~w or boff&w)
                    decided = determined(live[k])
                    vals = (1,decided,on==w,wrong_on,wrong_off,bad(live[k]),empty(live[k]),
                            len(same)==1,bad(blind[k]),empty(blind[k]),wrong,
                            determined(blind[k]),loss>0)
                    for policy,count,grain in options(can,sub):
                        cache = results[name,cohort,policy,t]
                        for key,value in zip(STAT,vals,strict=True):
                            cache[key] += count*value
                data.append((name,code(w),start,code(can),code(sub),weight,loss,code(on),
                             code(off),first_time(live,determined),first_time(live,wired),
                             len(same),bad0,empty0,code(bon),code(boff),bad1,empty1))
                hits[w]['wins'] += weight*decided
                hits[w]['unique'] += weight*(len(same)==1)
                if sub.bit_count()==1 and decided:
                    hits[w]['single'] += 1
                if not sub and decided:
                    hits[w]['single'] += 9-can.bit_count()
                first[w].setdefault('win' if decided else 'loss',code(sub))
                if loss>0 and not decided:
                    first[w].setdefault('active_loss',code(sub))
                tests = f.score(w,on)
                for policy,count,grain in options(can,sub):
                    out = use[name,cohort,policy]
                    out['runs'] += count
                    out['perfect_two'] += count*(tests[4]==60)
                    out['perfect_reach'] += count*(tests[8]==30)
                    for key,v in zip(SCORE,tests,strict=True):
                        out[key] += count*v
                if cohort=='open':
                    def remember(label):
                        row = (name,code(w),start,code(sub),code(can),code(sub),code(on),
                               code(off),code(min(set(same)-{w})) if len(same)>1 else '-')
                        if label not in sample or row<sample[label]:
                            sample[label] = row
                    remember('win' if decided else 'loss')
                    if loss>0 and not decided:
                        remember('active_loss')
                    if bad0!=-1:
                        remember('blind_loss')
                    if not decided and len(same)==1:
                        remember('local_gap')
        for w in ws:
            cnt = hits[w]
            coverage.append((name,code(w),start,code(can),2**can.bit_count(),cnt['wins'],
                             cnt['unique'],cnt['single'],*(first[w].get(k,'-') for k in
                             ('win','loss','active_loss'))))
    for group,cnt in sorted(results.items()):
        stats.append((*group,*(cnt[k] for k in STAT)))
    for group,cnt in sorted(use.items()):
        traffic.append((*group,cnt['runs'],cnt['perfect_two'],cnt['perfect_reach'],
                        *(cnt[k] for k in SCORE)))
    for k,r in sorted(sample.items()):
        witness.append((k,*r))
    return tuple(map(csv,(data,stats,traffic,coverage,witness)))


if __name__=='__main__':
    for name,data in zip(FILES,collect(),strict=True):
        print(name,data.count('\n')-1,len(data))
        assert len(data)<4000000
        (ROOT/(name+'.csv')).write_text(data)
