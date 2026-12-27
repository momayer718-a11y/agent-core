"""Independently re-count the old mistakes and the same-seed answer rearrangements.
Uses only the independent reader of printed pages. Does not call the analysis scripts.
"""
from collections import Counter
from fractions import Fraction
from itertools import permutations
import json
import sys

if __package__:
    from . import independent as ir
else:
    import independent as ir


def read(name,folder):
    return json.loads((folder/(name+'.json')).read_text())


def support(mark,z):
    return (ir.MASK[z]&mark).bit_count() if z is not None else 0


def mistakes(data,folder=ir.HERE):
    book=read('orders',folder)
    report=read('yesterday',folder)
    visits={key:r for key,r in data[2].items() if key[3] in 'KC'}
    lost={key:r for key,r in visits.items() if r['z'] and r['value']<24}
    ir.expect(len(visits)==72 and report['losses']==len(lost) and
              {r['key'] for r in report['rows']}==set(lost),'wrong loss set')
    exposures=Counter()
    successes=Counter()
    for q in report['rows']:
        k=q['key']
        r=lost[k]
        layout=book['layout'][str(int(k[:2]))]
        ir.expect(support(r['out'],r['z'])==4 and q['actual']==4 and
                  ir.decode(q['y'])==r['z'] and q['before']==r['value'] and
                  q['higher_trial']==r['better'],'wrong projected partition')
        six={z:support(ir.emit(z,layout['rotors'][2]),r['z']) for z in ir.candidates(r['mark'])}
        ir.expect({ir.decode(s['z']):s['held'] for s in q['alternatives']}==six and
                  q['necessary']==(4 not in six.values()),'counterfactual panel')
        exposures.update(six.values())
    if 3 in data:
        now=read('today',folder)
        ir.expect([{k:v for k,v in r.items() if k!='incoming'} for r in now['rows']]==report['rows'],
                  'mistake list changed')
        for q in now['rows']:
            k=q['key']
            for label in 'PU':
                u=q['incoming'][label]
                z=data[3][k+label]['z']
                prev=lost[k]
                ok=z==prev['z']
                val=20+support(prev['mark'],z) if z is not None else None
                ir.expect(u['same']==ok and u['previous_points']==val and u['repair']==(val==24),
                          'rescoring old panel')
                successes[label]+=ok
    return dict(losses=len(lost),alternatives=sum(exposures.values()),compatible=exposures[4],
                returns=dict(successes))


def shuffled(data,folder=ir.HERE):
    archive=read('reassign',folder)
    dist={(tag,qty):Counter({0:1}) for tag in ('P','U','P-U') for qty in ('contacts','all','parent')}
    actual=Counter()
    for b in range(1,19):
        keys=[f'{b:02}-{key}' for key in ('KA','KB','CA','CB')]
        items=archive['groups'][b-1]
        ir.expect(keys==items['ids'],'assignment block')
        values={k:[] for k in dist}
        for perm in permutations(keys):
            scores=Counter()
            for source,dest in zip(keys,perm,strict=True):
                panel=data[2][dest]
                for p in 'PU':
                    answer=data[3][source+p]['z']
                    n=support(panel['out'],answer)
                    scores[p,'contacts']+=n
                    scores[p,'all']+=n==4
                    scores[p,'parent']+=answer is not None and answer==panel['z']
            for tag,qty in dist:
                value=scores['P',qty]-scores['U',qty] if tag=='P-U' else scores[tag,qty]
                values[tag,qty].append(value)
                if list(perm)==keys:
                    actual[tag,qty]+=value
        for k,list_of_values in values.items():
            tag,qty=k
            detail=items['metrics'][qty][tag]
            ir.expect(detail['weights']=={str(n):v for n,v in Counter(list_of_values).items()}
                      and detail['actual']==list_of_values[0],'block distribution')
            # Add the prior distribution to each of the 24 scores, retaining duplicates.
            next_counts=Counter()
            for v in list_of_values:
                for old,ways in dist[k].items():
                    next_counts[old+v]+=ways
            dist[k]=next_counts
    for k,d in dist.items():
        tag,qty=k
        final=archive['total'][qty][tag]
        ir.expect(sum(d.values())==24**18 and final['weights']=={str(n):v for n,v in d.items()}
                  and actual[k]==final['actual'] and min(d)==final['lo'] and max(d)==final['hi']
                  and Fraction(final['mean'])==Fraction(sum(n*u for n,u in d.items()),24**18),
                  'joint distribution')
    return len(dist)


def main(data,folder=ir.HERE):
    out=mistakes(data,folder)
    if 3 in data:
        out['distributions']=shuffled(data,folder)
    return out


if __name__=='__main__':
    print(json.dumps(main(ir.load(2 if '--before' in sys.argv else 3)),sort_keys=True))
