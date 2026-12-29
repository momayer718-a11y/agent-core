"""Replay the shortest certificates, including the failure after delayed interruption."""
from bed import roots,cycle,tsv,live,pack,loss,encode,read

CASES = ('trial schedule word arm phase inputs water end until intact stable no_cure '
         'tail settle orbit')
PATH = 'trial morning prefixes'
TURN = 'trial arm phase lost_once length key stable'


def tables():
    facts,small,targets = [],[],[]
    physical = {(e['trial'],e['state']):e for e in read('states.tsv')}
    words = {(e['trial'],e['test'],e['W'],e['U']):e['witness'] for e in read('ensembles.tsv')}
    for o in roots():
        b,v = o.bed,o.trial
        W,U = cycle(o.W),cycle(o.U)
        for arm,seq in [('W',W),('U',U)]:
            for i,h in enumerate(seq):
                t = b.roll(b.day(h,True))
                targets.append((v,arm,i,loss(t).kind,len(cycle(t)),pack(min(cycle(t))),loss(t).stable))
        front = {'':W[13]}
        for n in range(1,7):
            front = {word+bit:b.day(h,bit=='0') for word,h in front.items()
                     for bit in ('01' if n>1 else '0') if live(b.day(h,bit=='0'))}
            small.append((v,n,','.join(sorted(front)) or '-'))
        assert not front
        schedules = [(name,words[v,prop,a,d],(('W',W),('U',U)))
                     for name,prop,a,d in [('for','R','A','N'),('against','R','N','A'),
                                           ('hold','S','Y','N'),('break','S','N','Y')]]
        last = cycle(b.roll(b.day(W[13],True)))[-1]
        schedules.extend(('late','0'*i,(('F',(last,)),)) for i in range(1,5))
        for name,word,arms in schedules:
            for label,arm in arms:
                for phase,h in enumerate(arm):
                    visited = [pack(h)]
                    actions = ''
                    for bit in word:
                        actions += '-' if bit=='0' else b.choose(h)
                        h = b.day(h,bit=='0')
                        visited.append(pack(h))
                    rows = [physical[v,k] for k in visited[1:]]
                    until = all(int(e['live']) for e in rows)
                    intact = until and int(rows[-1]['safe'])
                    t = b.roll(h)
                    facts.append((v,name,word,label,phase,','.join(visited),actions,pack(h),
                                  int(until),int(intact),rows[-1]['stable'],1-int(rows[-1]['possible']),
                                  encode(t),loss(t).stable,pack(min(cycle(t)))))
    return {'exhibits.tsv':tsv(CASES,facts),'prefix.tsv':tsv(PATH,small),
            'landings.tsv':tsv(TURN,targets)}
