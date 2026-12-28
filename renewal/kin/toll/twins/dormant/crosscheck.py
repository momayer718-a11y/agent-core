"""Second calculation of headline results. Uses only the self-contained text decoder."""
from collections import Counter
from itertools import combinations
import json

if __package__:
    from . import independent as decoder
else:
    import independent as decoder


def verify(ok,detail):
    if not ok:
        raise ValueError(detail)


def labels(graph):
    fixed=graph['red']+graph['blue']
    ports=sorted(set('0123456789')-set(''.join(graph['blue'])))
    edges=[None]+[''.join(pair) for pair in combinations(ports,2)]
    interpretations={}
    fixed_counts={}
    for cut in decoder.CUTS:
        saved=sum((a in cut)==(b in cut) for a,b in fixed)
        fixed_counts[''.join(sorted(cut))]=saved
    for e in edges:
        interpretations[e]=[z for z,t in fixed_counts.items() if t==7 and
                            (not e or (e[0] in z)==(e[1] in z))]
    start={tag:graph['start'][tag]['edge'] for tag in 'XY'}
    targets={}
    for tag,e in start.items():
        verify(len(interpretations[e])==1,'not directional')
        targets[tag]=interpretations[e][0]
    verify(len(set(targets.values()))==2,'one direction')
    best={}
    for edge in edges:
        best[edge]=max(20+v+sum(int((e[0] in z)==(e[1] in z)) for e in (edge,second) if e)
                       for z,v in fixed_counts.items() for second in edges)
    return start,targets,interpretations,best


def read(where=decoder.HERE):
    def get(name):
        return json.loads((where/name).read_text())
    rows,meta=decoder.read(13,where)
    roots=get('origins.json')
    marks=get('probes.json')
    old=get('cold.json')
    comparison=get('unlabeled.json')
    actual={r['id']:r for r in marks['rows']}
    totals={a:Counter() for a in 'FP'}
    terminal={a:Counter() for a in 'WENZL'}
    paths={a:Counter() for a in 'FP'}
    omitted=0
    for b,graph in roots.items():
        origin,wanted,all_z,best=labels(graph)
        for t in decoder.COLD+decoder.WARM:
            arm=t[0]
            tag=t[1]
            def measures(row):
                z,e=row['zone'],row['out']
                own=wanted[tag]
                hit=z==own
                direct=all_z[e]==[own]
                same=e==origin[tag]
                made=all_z[e]==[z]
                return dict(hit=hit,code=direct,same_wire=same,joint=hit and direct,
                            exact_joint=hit and same,any_wire=bool(e),made=made)
            if t in decoder.COLD:
                history=[rows[f'{g:02}-{int(b):02}-{t}'] for g in range(1,13)]
                flags=[measures(x) for x in history]
                for v in flags:
                    totals[arm].update(v)
                paths[arm].update(n=1,unbroken=all(v['code'] for v in flags),
                                  exact=all(v['same_wire'] for v in flags),
                                  all_empty=all(not x['out'] for x in history),
                                  never_empty=all(bool(x['out']) for x in history))
                if tag=='X':
                    other=[rows[f'{g:02}-{int(b):02}-{arm}Y'] for g in range(1,13)]
                    paths[arm].update(merged=any(x['out']==y['out'] for x,y in zip(history,other,strict=True)))
                continue
            k=f'13-{int(b):02}-{t}'
            q=rows[k]
            v=measures(q)
            mode='L' if arm=='L' else t[2]
            v['top']=q['score']==(best[q['incoming']] if mode in 'EWL' else 20)
            if mode=='E':
                prev=rows[f'12-{int(b):02}-{t[:2]}']['out']
                omitted+=int(bool(prev))
                verify(actual[k]['effective_clear']==bool(prev),'clear classification')
            verify(all(actual[k][f]==n for f,n in v.items() if f!='made'),'endpoint '+k)
            terminal[mode].update(n=1,**v)
    for a,v in totals.items():
        q=old[a]
        verify(all(v[k]==q['totals'][k] for k in v if k!='made'),'cold totals')
        verify(paths[a]['all_empty']==28-q['paths']['ever_issued'] and
               paths[a]['never_empty']==q['paths']['never_empty'] and
               paths[a]['merged']==sum(q['merged'].values()) and
               paths[a]['unbroken']==old['periods'][-1][a]['functional'] and
               paths[a]['exact']==old['periods'][-1][a]['exact'],'cold continuity')
    verify(omitted==marks['contrasts']['WE_different']['joint']['n'],'clear count')
    for mode,v in terminal.items():
        stats=marks['profiles'][mode]['all']
        verify(all(stats[k]==v[k] for k in v if k!='made'),'wake totals')
        verify(v['made']==comparison['totals'][mode]['made'],'any direction')
    return dict(index=meta,paths=paths,cold=totals,wake=terminal,effective_erasures=omitted)


if __name__=='__main__':
    print(json.dumps(read(),sort_keys=True,ensure_ascii=False))
