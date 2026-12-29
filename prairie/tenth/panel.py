"""Extract all former cycles irrespective of first outcome, including no break."""
from world import ROOT, read, emit
import sys

PANEL = 'batch life ring seed target count heavy light hit period phases strict_bits'


def extract():
    keys = {(r['batch'], r['life'], r['ring'], r['phase']) for r in read('source.csv')}
    for batch, inventory, attempts in [(1,'scan.csv','fresh.csv'),(2,'board.csv','test.csv')]:
        by_ring = {}
        src = ROOT.parent / 'ninth'
        for r in read(attempts,src):
            if r['mode']=='paint':
                by_ring.setdefault((r['life'],r['ring']),[]).append(int(r['phase']))
        for r in read(inventory,src):
            js = by_ring.pop((r['life'],r['ring']))
            assert js == sorted(set(js)) and js
            flags = sum(1<<j for j in js if (str(batch), r['life'], r['ring'], str(j)) in keys)
            yield (batch, *r.values(), '.'.join(map(str,js)), flags)
        assert not by_ring


if __name__ == '__main__':
    emit('panel.csv', PANEL, extract(), sys.argv[1:]==['--write'])
