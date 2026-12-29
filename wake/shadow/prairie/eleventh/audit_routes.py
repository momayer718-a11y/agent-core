"""Exercise the schedules in the proofs, replaying every proposed transaction."""
from csv import DictReader

from audit_graphs import need
from construct import Route, replay


def check_route(r,state,ok,bank='',selected=(),w='',phase=0):
    if w:
        answer = r.clock()
    elif bank:
        answer = r.coin(bank,selected)
    else:
        answer = r.ordinary()
    need(answer==ok,('proof classification',state,bank,selected,w,phase))
    if answer:
        ended,p = replay(state,r.events,bank,selected,w,phase)
        need(r.solved() and p==r.phase and ended==''.join(map(str,r.s+r.r)),
             'constructed schedule replay')


def verify(data):
    raw = reached = 0
    for n in (3,4):
        for row in DictReader(data['initial'+str(n)]):
            state = row['state']
            ok = row['B'][0]!='N'
            check_route(Route(state),state,ok)
            raw += 1
            reached += ok
    print('Ordinary proof checks:',raw,'positive:',reached,flush=True)
    cases = positive = 0
    for row in DictReader(data['paths']):
        if row['n']=='2' or row['mode']!='coin' or '1' not in row['mask']:
            continue
        state = row['first']
        selected = {i for i,b in enumerate(row['mask']) if b=='1'}
        ok = row['class']!='N'
        check_route(Route(state),state,ok,row['bank'],selected)
        cases += 1
        positive += ok
    print('Pause examples checked:',cases,'positive:',positive,flush=True)
    clocks = 0
    for n in range(3,7):
        built, = [r['word'] for r in DictReader(data['programs']) if int(r['n'])==n]
        states = {'0'*(2*n)}
        if n<=4:
            states.update(r['first'] for r in DictReader(data['joint']) if int(r['n'])==n)
        if n==6:
            states.add('000000123040')
        for state in sorted(states):
            check_route(Route(state,built),state,True,w=built)
            clocks += 1
        shortest = next((r['first_best'] for r in DictReader(data['periods'])
                         if int(r['n'])==n and int(r['full'])),None)
        if shortest:
            if n==3:
                states.update(r['state'] for r in DictReader(data['initial3']))
            for p in range(len(shortest)):
                for state in sorted(states):
                    check_route(Route(state,shortest,p),state,True,w=shortest,phase=p)
                    clocks += 1
    # Explicitly test the failed length-17 example and the length-8 gap.
    for state,w in [('000000123040','00000100010000101'),('00001330','00010011')]:
        check_route(Route(state,w),state,False,w=w)
    print('Clock schedule replays:',clocks,'and two negative cases.',flush=True)
