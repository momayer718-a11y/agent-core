"""Run independent checks against an already closed, read-only study."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import counterfactual, forms, independent, loops, metrics
from .port import valid


def compare(m,raw,form,cf,cycles):
    for key,stage in [('primary','B'),('second','C')]:
        x,y=m[key],raw[stage]
        valid(y['active']==x['selected'],'exposure')
        valid(y['numerator']==x['numerator'] and y['denominator']==x['denominator'],'null')
        valid(x['expected']==y['expected'] and x['right_tail']==y['p'],'reference')
        valid(y['observed']==x['selected_details']['score'],'payoffs')
        valid(x['selected_details']['n']+x['sleeping_details']['n']==64,'population')
    for price in ('0','4'):
        v=m['price']['choices'][price]
        comp=form['groups']['cost'+price]
        valid(raw['cost_comparison'][price]==v['methods'],'prices')
        valid(comp['first_net']==v['score'] and comp['probes']==v['sample'],'measurement')
        valid(comp['native_hits']==m['price']['renumbered'][price]['hits'],'remapping')
    valid(sum(raw['models'].values())==304,'model distribution')
    valid(sum(x['n'] for x in m['all'].values())==304,'cohorts')
    observed=cf['patterns']['M']
    valid(observed['awake']==m['primary']['selected_details']['n'],'physical exposure')
    valid(observed['primary']==m['primary']['selected_details']['score'],'replay')
    valid(observed['next']==m['second']['selected_details']['n'],'successors')
    valid(observed['secondary']==m['second']['selected_details']['score'],'successor actions')
    valid(cf['patterns']['absent']['awake']==cf['patterns']['absent']['next']==0,'spontaneous activity')
    for key in ('T','F','Tf','Ff','Mf','Ts','Fs','Ms'):
        ch=m['channels'][key]['selected_details']
        valid((ch['score'],ch['n'])==(cf['patterns'][key]['primary'],cf['patterns'][key]['awake']),'old replay')
    for label,summary in cycles.items():
        valid(summary['starts']['M awake']==observed['live'], 'first repetition')
        for pulse in ('T','F','M'):
            valid(summary['counts'][pulse+' live']<=summary['starts'][pulse+' awake'],'no activation')
            valid(summary['counts'][pulse+' restored']<=summary['counts'][pulse+' live'],'restoration')
        valid(summary['counts']['distinct']<=summary['starts']['distinct_received'],'new labels')
        valid(summary['starts']['distinct_received']<=summary['starts']['distinct_old'],'new information')
    for i,path in enumerate(cycles['fixed_actions']['paths']):
        pair=path['detail']['M']
        if pair['before']:
            first=pair['before'][0]
        else:
            first=next(v for v in pair['period'] if v[0]==loops.bits(m['primary']['selected'][i]))
        valid(first==(loops.bits(raw['B']['active'][i]),loops.bits(raw['C']['active'][i])),'cycle entry')
    valid(m['thresholds'][6]==m['primary'],'registered threshold')


def execute(root):
    for line in (root/'SEALED').read_text().splitlines():
        digest,entry=line.split(None,1)
        valid(sha256((root/entry).read_bytes()).hexdigest()==digest,'stimulus or launch code changed')
    base=root/'study'
    m=metrics.report(base)
    raw=independent.metrics(base)
    form=forms.observe(base)
    cf=counterfactual.report(base)
    cycles=loops.report(base)
    compare(m,raw,form,cf,cycles)
    return dict(study=m,raw=raw,forms=form,exchange=cf,cycles=cycles)


if __name__=='__main__':
    print(json.dumps(execute(Path(sys.argv[1]).resolve()),ensure_ascii=False,sort_keys=True,indent=2))
