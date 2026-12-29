"""Conditional denominators. No weighting by guessed weather frequencies."""
from collections import Counter,defaultdict
from bed import read,tsv
from cohort import RESULTS

NUMBERS = RESULTS.split()[1:]
KEYS = ('histories new equal shift any_win any_loss all_tie hold restore prior_restore '
        'better_once worse_once protect persist old_persist lower_gap hold_not_protect '
        'recover_not_persist').split()
WEIGHTS = 'sample basis '+' '.join(KEYS+NUMBERS)
PATTERNS = ('kind H q x e x_post new_route water n hold w_single_r u_single_r '
            'w_always_s w_always_r u_always_r')
GAPS = 'sample hold restore prior_restore sW rW rU n'
POINTS = 'sample property id'


def combined():
    names = ('lineage','circuits','calendar','repeat','bounds')
    for i,(e,d,f,p,q) in enumerate(zip(*(read(a+'.tsv') for a in names),strict=True),1):
        assert all(int(x['id'])==i for x in (d,f,p,q))
        yield e,d,f,p,q


def group(r):
    e,d,_,_,_ = r
    labels = ['all',d['kind'],'x_'+d['x'],'e_'+d['e']]
    if e['joint']=='1':
        labels.append('joint')
    if e['main']=='1':
        labels.append('main')
        if d['x_before']=='d':
            labels.append('five')
    if d['fresh']!='-':
        labels.append('novel')
    if len(d['routes'])==1:
        labels.append('single')
    if d['x_before']=='d':
        labels.append('no_x')
    return labels


def signs(r):
    e,d,f,p,q = r
    yes,now,prior = (int(p[k]) for k in ['hold_W','restore_W','restore_U'])
    s,w,u = (float(p[k]) for k in ['sW','rW','rU'])
    narrow = s<float('inf')
    always = w<float('inf')
    initial = u<float('inf')
    assert not w>u and not int(p['hold_U'])
    assert yes<=now and narrow<=yes and always<=now
    assert int(f['days'])==sum(int(f[k]) for k in NUMBERS[1:5])
    assert int(f['equal_delta'])==sum(int(f[k]) for k in NUMBERS[6:10])
    assert int(f['both_stable'])==sum(int(f[k]) for k in ('faster','same','slower'))
    assert int(f['dx_both'])==sum(int(f[k]) for k in ('dx_faster','dx_same','dx_slower'))
    return dict(histories=1,new=d['kind']=='new',equal=d['kind']=='equal',shift=d['kind']=='shift',
                any_win=int(f['win'])>0,any_loss=int(f['lose'])>0,all_tie=f['tie']==f['days'],
                hold=yes,restore=now,prior_restore=prior,better_once=now>prior,worse_once=now<prior,
                protect=narrow,persist=always,old_persist=initial,lower_gap=w<u,
                hold_not_protect=yes and not narrow,recover_not_persist=now and not always,
                **{k:int(f[k]) for k in NUMBERS})


def tables():
    counters = defaultdict(Counter)
    patterns = defaultdict(Counter)
    gap = Counter()
    first = {}
    seen = set()
    for r in combined():
        e,d,f,p,q = r
        flag = signs(r)
        labels = group(r)
        for sample in labels:
            for basis in ('id','initial','loops'):
                key = (sample,basis,d[basis])
                if key in seen:
                    continue
                seen.add(key)
                counters[sample,basis].update(flag)
            gap[sample,p['hold_W'],p['restore_W'],p['restore_U'],p['sW'],p['rW'],p['rU']] += 1
            for tag in ['hold','protect','lower_gap','hold_not_protect','worse_once','better_once',
                        'recover_not_persist','faster','slower','dx_faster','dx_slower']:
                if flag[tag]:
                    first.setdefault((sample,tag),d['id'])
        k = (d['kind'],e['H'],e['q'],d['x'],d['e'],d['x_before'],int(d['fresh']!='-'),d['routes'])
        patterns[k].update(flag)
    data = [(*k,*(v[z] for z in KEYS+NUMBERS)) for k,v in sorted(counters.items())]
    keys = 'histories hold restore prior_restore protect persist old_persist'.split()
    more = [(*k,*(v[z] for z in keys)) for k,v in sorted(patterns.items())]
    return {'strata.tsv':tsv(WEIGHTS,data),'patterns.tsv':tsv(PATTERNS,more),
            'gaps.tsv':tsv(GAPS,[(*k,v) for k,v in sorted(gap.items())]),
            'examples.tsv':tsv(POINTS,[(*k,v) for k,v in sorted(first.items())])}
