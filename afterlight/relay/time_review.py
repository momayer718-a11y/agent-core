"""Cross-stage identity and boundary checks for the independent three-generation relay."""
from loam.station import read
from .. import timing as primary
from ..prism import timing as history_clock
from ..surface import require
from . import station,world as w


def check(roots):
    require(len(roots)==4,'incomplete experiment')
    summary=history_clock.check(roots[:3])
    visitor_ids=set()
    turn_ids=set()
    command_ids=set()
    names=set()
    previous=0
    errors=[]
    current=roots[-1]
    for index,root in enumerate(roots,1):
        table=read(root/'audit'/'onetimes.json')
        require(table==read(root/'audit'/'twotimes.json'),'timestamp reads differ')
        if root==current:
            plan=station.verify(root)
            require(names==set(plan['reserved']) and set(table)==set(plan['names']),'name boundary')
            retries=primary.retry_pairs(root/'stream.log')
            seq={read(root/'sealed'/w.key(g,b,t))['name']:w.key(g,b,t)
                 for g in (1,2,3) for b,t in w.order(g)}
            for g in (1,2,3):
                group=[q for name,q in table.items() if seq[name].startswith(f'{g:02}-')]
                opening=min(t['at'] for r in group for t in r['turns'])
                require(opening>previous,'stages overlap')
                if g==1:
                    prior_batch_end=previous
                previous=max(t['end'] for r in group for t in r['turns'])
            previous=prior_batch_end
        ends=[]
        for key,q in table.items():
            a=read(root/'visits'/'one'/(key+'.json'))
            require(a==read(root/'visits'/'two'/(key+'.json')) and a['name']==key==q['name']
                    and key not in names and q['id']==a['id'] and a['id'] not in visitor_ids,
                    'identity reused')
            names.add(key)
            visitor_ids.add(a['id'])
            prior=0
            for clock,turn in zip(q['turns'],a['turns'],strict=True):
                require(turn['id']==clock['id'] and turn['id'] not in turn_ids and
                        turn['status']=='completed','repeated turn')
                turn_ids.add(turn['id'])
                for cmd in turn['commands']:
                    require(cmd['id'] and cmd['id'] not in command_ids,'command reused')
                    command_ids.add(cmd['id'])
                x,y,d=clock['at'],clock['end'],clock['duration']
                require(x>=prior and x>previous,'time overlap')
                prior=y
                ends.append(y)
                gap=primary.elapsed(x,y,d)
                if gap is not None and root==current:
                    errors.append(dict(visit=seq[key],difference_ms=gap,
                            overlapping_push_retries=[n for n,t in retries if x<=t<=y]))
        previous=max(ends)
    require(len(names)==len(visitor_ids)==792,'identity gap')
    return dict(total_distinct=len(names),additional=len(names)-summary['total_distinct'],
                distinct_turns=len(turn_ids),distinct_commands=len(command_ids),
                strictly_separated_boundaries=summary['strictly_separated_boundaries']+3,
                verified_readbacks=2,relay_duration_exceptions=errors)
