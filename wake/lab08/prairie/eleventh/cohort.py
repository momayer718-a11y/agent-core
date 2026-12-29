"""Lossless, ordered record of all primary histories. All values are decimal."""
from itertools import groupby
from carts import backgrounds, JOBS


def serialize(cases):
    lines = []
    for (k,L,H),part in groupby(cases,key=lambda c:c[:3]):
        stocks = list(backgrounds(k))
        last = -1
        delta = []
        for _,_,_,b,word,_ in part:
            rank = stocks.index(b)
            for job in word:
                rank = rank*10+JOBS.index(job)
            assert rank>last
            delta.append(str(rank-last))
            last = rank
        lines.append(f'cell {k} {L} {H} {len(delta)}')
        lines.extend(' '.join(delta[i:i+24]) for i in range(0,len(delta),24))
    return '\n'.join(lines)+'\n'


def records(text):
    due = 0
    for line in text.splitlines():
        if line.startswith('cell '):
            assert not due
            k,L,H,due = map(int,line.split()[1:])
            stocks = list(backgrounds(k))
            rank = -1
        else:
            for step in map(int,line.split()):
                assert step>0 and due
                due -= 1
                rank += step
                z = rank
                sequence = []
                for i in range(H):
                    z,j = divmod(z,10)
                    sequence.append(JOBS[j])
                yield k,L,H,stocks[z],tuple(reversed(sequence))
    assert not due
