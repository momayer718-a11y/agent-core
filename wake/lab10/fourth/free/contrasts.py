"""Direct per-parent comparisons. The 48 seats share only four histories."""
from starts import SEEDS,ARMS,require


def cells(st):
    return {(r['seed'],r['g'],r['arm']):r for r in st}


def counterparts(initial,states):
    visits=cells(states)
    openings=cells(initial)
    for s in SEEDS:
        for g in (2,3):
            if not all((s,g,a) in visits for a in ARMS):
                continue
            o=openings[s,g,'R']
            u={a:visits[s,g,a] for a in ARMS}
            k,r,x,z,l,b=[u[a] for a in ARMS]
            hits={a:[u[a]['old_hit'],u[a]['newer_hit']] for a in ARMS}
            full={a:u[a]['end']['direct']['h']==4 for a in ARMS}
            trace={a:dict(slot=u[a]['slot'],rush=u[a]['rush'],old=u[a]['choices']['old'],
                          newer=u[a]['choices']['newer'],cuts=u[a]['cuts'],
                          skipped=u[a]['skipped'],good=u[a]['good']) for a in ARMS}
            yield dict(seed=s,g=g,parent=o['parent'],old=o['old'],newer=o['newer'],
                       false_pair=o['false_pair'],index=o['target_index'],trace=trace,
                       hits=hits,paired=hits['K'][0] and hits['R'][1],
                       X_error=x['followed_error'],Z_same_error=z['followed_error'],
                       X_both_correct_after=x['old_product'] and x['new_product'],
                       X_all_correct=x['good']==6,X_separated=not x['fake_intact'],
                       full=full,RL=int(full['R'])-full['L'],ZB=int(full['Z'])-full['B'])


def verdict(groups):
    require(len(groups)==8,'incomplete groups')
    total=lambda key:sum(t[key] for t in groups)
    match={a:[sum(t['hits'][a][j] for t in groups) for j in (0,1)] for a in ARMS}
    signed={a:sum(t['full'][a] for t in groups) for a in ARMS}
    return dict(first=dict(joint=total('paired'),old_and_newer=match,passed=total('paired')>=6),
                second=dict(X=total('X_error'),Z=total('Z_same_error'),
                            difference=total('X_error')-total('Z_same_error'),
                            passed=total('X_error')>=5 and total('X_error')-total('Z_same_error')>=3),
                third=dict(full=signed,R_minus_L=total('RL'),Z_minus_B=total('ZB'),
                           passed=total('RL')>=4 and total('ZB')>=4))


def totals(states,prices):
    answer={}
    for a in ARMS:
        group=[r for r in states if r['arm']==a]
        if not group:
            continue
        count=lambda f:sum(f(r) for r in group)
        summary=dict(n=len(group),correct_rush=count(lambda r:r['hit']),
                     good=count(lambda r:r['good']),full_orders=count(lambda r:r['good']==6),
                     measured=count(lambda r:sum(len(x) for x in r['cuts'])),
                     three_distinct=count(lambda r:len(r['skipped'])==1),
                     old_back=count(lambda r:r['old_back']),
                     old_end=count(lambda r:r['old_readable']),
                     old_untouched=count(lambda r:r['old_untouched']),
                     reached_min=count(lambda r:prices[r['slot']-1]['gap']==0))
        for k in ['rush_fee','measure','moved','travel','other','waste','total']:
            summary[k]=count(lambda r:r[k] or 0)
        for mode in ['direct','mixed']:
            summary[mode]=dict(usable=count(lambda r:r['end'][mode]['usable']),
                  full=count(lambda r:r['end'][mode]['h']==4),
                  ties=count(lambda r:r['end'][mode]['h']==r['end'][mode]['w']>0),
                  true=count(lambda r:r['end'][mode]['h']),
                  false=count(lambda r:r['end'][mode]['w']),
                  same=count(lambda r:r['end'][mode]['same_true']),
                  four_same=count(lambda r:r['end'][mode]['same_true']==4),
                  added=count(lambda r:len(r['changes'][mode]['added'])),
                  used_new=count(lambda r:len(r['changes'][mode]['used_new'])))
        answer[a]=summary
    return answer
