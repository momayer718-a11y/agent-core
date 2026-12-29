"""Freeze just the two previously registered strata. Only this export needs stage nine."""
import sys
from world import read, ROOT, emit

HEADER = 'batch life ring seed target phase heavy light hit period prefix dry rewet permanent firstnew'


def records():
    for batch, starts, events, total in [(1,'scan.csv','fresh.csv',82),
                                          (2,'board.csv','test.csv',151)]:
        src = ROOT.parent/'ninth'
        base = {(r['life'],r['ring']):r for r in read(starts,src)}
        n = 0
        for r in read(events,src):
            if r['mode'] != 'paint' or r['strict'] != '1':
                continue
            assert r['same']=='1' and r['result']=='R'
            q = base[r['life'],r['ring']]
            for k in ['seed','target','period']:
                assert q[k] == r[k]
            n += 1
            values = {**r,**q}
            yield (batch, *(values[k] for k in HEADER.split()[1:]))
        assert n == total


if __name__ == '__main__':
    emit('source.csv', HEADER, records(), sys.argv[1:]==['--write'])
