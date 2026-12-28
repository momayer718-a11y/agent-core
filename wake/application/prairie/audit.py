"""Read the recorded tracks against an independent truth table."""
from collections import Counter
from random import Random
import json
import sys
import bench


def check(group):
    data = (bench.ROOT / (group+'.jsonl')).read_text()
    assert data == bench.render(group)
    start = {'discovery': 7310, 'holdout': 8310}[group]
    modes = 'base noT noD noS noL neither unplug zero invert noCPU'.split()
    pending = {(s,k,m) for s in range(start,start+16)
               for k in 'LTDSR' for m in modes}
    totals = Counter()
    first = {}
    for line in data.splitlines():
        seed, k, m, rows, end = json.loads(line)
        pending.remove((seed,k,m))
        assert len(rows) == 64
        rng = Random(seed)
        prior = '-'
        for i, row in enumerate(rows):
            bits = ''.join(str(rng.randrange(2)) for _ in range(4))
            hot = bits[:2] == '11'
            goal = '0110'[int(bits[2:],2)]
            source = dict(L='10',T='01',D='10',S='10',R='11')[k] if hot else '00'
            if m in ('noT','neither'):
                source = source[0]+'0'
            if m in ('noL','neither'):
                source = '0'+source[1]
            call = source != '00'
            connected = m != 'unplug'
            pins = '--'
            if call and connected and (k,m) != ('D','noD'):
                pins = goal+'0' if k == 'D' else bits[2:]
            value = '-' if pins == '--' or m == 'noCPU' else ('0' if m == 'zero' else goal)
            reply = '10'[int(goal)] if m == 'invert' and call else value
            dest = (goal if call and m != 'noS' else '-') if k == 'S' else reply
            expected = bits+source+str(int(call))+str(int(connected))+pins+value+reply+dest+prior
            assert row == expected, (seed,k,m,i,row,expected)
            prior = dest
            if hot:
                first.setdefault((k,m),(seed,i,row))
                totals[k,m,goal] += 1
                totals[k,m,'request'] += int(row[6])
                totals[k,m,'computed'] += row[10] != '-'
                totals[k,m,'sent'] += row[12] != '-'
                totals[k,m,'wrong'] += row[12] not in ('-',goal)
        assert end == (prior if prior == "-" else int(prior))
    assert not pending
    print(group, 'first', first['R','base'])
    for k in 'LTDSR':
        for m in modes:
            counts = [totals[k,m,v] for v in ('0','1','request','computed','sent','wrong')]
            assert min(counts[:2]) > 0
            print(k,m,*counts)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Requires assertions')
    for group in sys.argv[1:] or ['discovery','holdout']:
        check(group)
