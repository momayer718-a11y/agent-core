"""Observational summaries by room and assigned model. The room is the paired unit."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

from . import material,observe,unasked
from .panel import require


def key_shape(item):
    a=item['details'][-1]
    return observe.normalize(a['expr']) if a['expr'] else None


def models(data):
    report=defaultdict(Counter)
    for (i,t,g),v in data['visits'].items():
        c=v['flows']
        rec=Counter(visits=1,answered=int(v['outcome'] is not None),commands=c['commands'],
                    saved=c['has_changes'],put=c['has_put'],memo=c['has_memo'],read=c['has_read'],
                    opened=c['has_later_read'],within=c['has_within'],prior=c['has_prior_use'],
                    cross=c['has_cross'],sense=c['has_sense'],calc=c['has_calc'],
                    formula=c['formula_end'],hand=c['hand_end'],invalid=c['has_reject'])
        if v['view']['request']:
            key=data['book'][i]['times'][t]['key']
            rec.update(rows=len(key),exact=int(key==v['outcome']),
                       hit=sum(x==y for x,y in zip(key,v['outcome'] or [None]*len(key),strict=True)))
        for group in (v['group'],'requested' if v['view']['request'] else 'blank'):
            for label in (group,group+' '+v['kind']):
                report[label+' '+v['model']].update(rec)
    return dict(report)


def matched(data):
    groups=defaultdict(Counter)
    for (i,t,g),w in data['visits'].items():
        if g!='W':
            continue
        for pair in ('Q' if t>10 else 'QR'):
            b=data['visits'][i,t,pair]
            same=w['initial']==b['initial']
            end=w['final']==b['final']
            x,y=w['outcome'],b['outcome']
            a1,a2=key_shape(w),key_shape(b)
            figures=Counter(pairs=1,same_initial=int(same),same_final=int(end),
                            identical_surface=int(same and w['view']==b['view']),
                            both_submitted=int(x is not None and y is not None),
                            one_only=int((x is not None)!=(y is not None)),
                            both_blank=int(x is None and y is None),
                            identical_answer=int(x is not None and x==y),
                            same_expression=int(a1 is not None and a1==a2),
                            both_formula=int(a1 is not None and a2 is not None),
                            work_calls=w['flows']['commands'],comparison_calls=b['flows']['commands'],
                            work_changed=w['flows']['has_changes'],comparison_changed=b['flows']['has_changes'])
            if pair=='R':
                targets=data['book'][i]['times'][t]['key']
                wx=sum(a==k for a,k in zip(x or [None]*len(targets),targets,strict=True))
                by=sum(a==k for a,k in zip(y or [None]*len(targets),targets,strict=True))
                figures.update(rows=len(targets),w_hit=wx,r_hit=by,both_correct=int(x==y==targets),
                               only_w_full=int(x==targets!=y),only_r_full=int(y==targets!=x),
                               neither_full=int(x!=targets and y!=targets))
            label='W'+pair+(' after' if t>10 else '')
            for k in (label,label+' '+w['kind'],label+(' equal' if same else ' different')):
                groups[k].update(figures)
    return dict(groups)


def sensitivity(data,app):
    outcomes={}
    for label,fields in [('all',set()),('without_host',{'host_list'}),('without_listed_rooms',{'host_list'}),
                         ('without_both',{'host_list','host_rejected'}),
                         ('without_both_and_listed',{'host_list','host_rejected'}),
                         ('without_retry',{'retried_seat','continued_after_entry'}),
                         ('without_errors',{'retried_seat','errors','other_tools','truncated','host_list'}),
                         ('strict',{'retried_seat','errors','other_tools','truncated','echo_labels','true_before',
                                    'true_after','after_seal','over_limit','gate_alias','reordered_read','host_list'})]:
        exclude={e['desk']-1 for e in app['exceptions'] if fields.intersection(e['facts'])}
        if label in ('without_listed_rooms','without_both_and_listed'):
            exclude.update(i-1 for row in app.get('deviations',[]) for i in row['listed_rooms'])
        considered=sorted(set(material.DESKS)-exclude)
        calls=defaultdict(Counter)
        within=defaultdict(set)
        for (i,t,g),v in data['visits'].items():
            if i not in considered or t<4 or t>10:
                continue
            if v['flows']['has_within']:
                within[g].add(i)
            if v['view']['request']:
                right=data['book'][i]['times'][t]['key']
                hit=sum(x==y for x,y in zip(v['outcome'] or [None]*len(right),right,strict=True))
                calls[g].update(rows=len(right),correct=hit,jobs=1,exact=int(right==v['outcome']))
        ref=observe.exact([int(i in within['W'])-int(i in within['Q']) for i in considered]) if considered else None
        outcomes[label]=dict(rooms=len(considered),W=len(within['W']) if considered else None,
                             Q=len(within['Q']) if considered else None,paired=ref,
                             scored=dict(calls))
    return outcomes


def desk_results(data):
    rows=[]
    for i in material.DESKS:
        room=defaultdict(Counter)
        for (ix,t,g),v in data['visits'].items():
            if i!=ix:
                continue
            c=v['flows']
            rec=Counter(visits=1,answered=c['answers'],read=c['has_read'],sense=c['has_sense'],
                        calc=c['has_calc'],write=c['has_changes'],older=c['has_later_read'],
                        active=c['has_prior_use'],within=c['has_within'],calls=c['commands'],
                        use_in_answer=c['submitted_within'])
            if v['view']['request']:
                key=data['book'][i]['times'][t]['key']
                rec.update(rows=len(key),exact=int(key==v['outcome']),
                           correct=sum(x==y for x,y in zip(key,v['outcome'] or [None]*len(key),strict=True)))
            room[v['group']].update(rec)
        rows.append(dict(room=i+1,groups=dict(room)))
    return rows


def blank_work(data):
    """Exploratory comparison on identical measurements. No request was shown to Q."""
    records=defaultdict(Counter)
    for (i,t,g),v in data['visits'].items():
        if g!='Q' or not 4<=t<=10:
            continue
        a=data['book'][i]['times'][t]
        require(not v['view']['request'] and unasked.hidden(a['kind'],a['rows'])==a['key'],'hidden work')
        facts=unasked.ghost(v,a['rows'])
        for label in ('all',a['kind']):
            records[label].update({k:facts[k] for k in ('n','submitted','nonconstant_expected',
                'correct','calculated','submitted_nonconstant','calculated_nonconstant','submitted_constant')})
    return dict(records)


def report(data,app):
    result=dict(models=models(data),pairs=matched(data),sensitivity=sensitivity(data,app),
                desks=desk_results(data),blank_work=blank_work(data))
    require(result['pairs']['WQ']['pairs']==result['pairs']['WR']['pairs']==140,'work comparisons')
    require(result['pairs']['WQ after']['pairs']==40,'quiet comparisons')
    return result


if __name__=='__main__':
    from . import desktop
    root=Path(sys.argv[1]).resolve()
    print(json.dumps(report(observe.gather(root/'study'),desktop.collect(root)),sort_keys=True,indent=2))
