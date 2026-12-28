"""Post hoc lower bounds and per-stimulus comparisons. No new test cases."""
from collections import Counter, defaultdict
import json
from rig import HERE, ATOMS, OPS, TEST


def diagnostic(rows, scores):
    outcomes = {}
    for r in rows:
        runs = r['runs']
        for op in OPS:
            for lane in (0, 1):
                outcomes[r['seed'], r['wire'], op, lane] = int(
                    runs[op][0][lane] != runs[''][0][lane])

    def bounds(ops):
        conflict = Counter()
        by_name = defaultdict(list)
        by_wire = defaultdict(list)
        for a in ops:
            for i in (0, 1):
                for s in TEST:
                    left, right = (outcomes[s, w, a, i] for w in ('11', '00'))
                    conflict[a] += int(left != right)
                    for w in ('11', '00'):
                        y = outcomes[s, w, a, i]
                        by_name[a, i].append(y)
                        by_wire[w, a, i].append(y)

        def floor(group):
            return sum(min(values.count(0), values.count(1)) for values in group.values())
        return dict(groups=len(ops)*2*len(TEST), conflicts=sum(conflict.values()),
                    conflicts_by_op=dict(conflict), name_floor=floor(by_name),
                    wire_floor=floor(by_wire),
                    wire_ties=[list(k) for k, v in by_wire.items() if v.count(0)==v.count(1)])

    paired = {}
    for rival in ('name', 'local'):
        diffs = {s: rec[rival]['errors']-rec['edge']['errors']
                 for s, rec in scores['main_by_seed'].items()}
        paired[rival] = {k: [int(s) for s, d in diffs.items() if (d>0)-(d<0)==sign]
                         for sign, k in [(1, 'edge_wins'), (0, 'ties'), (-1, 'edge_loses')]}
    late, silent = [], []
    for r in rows:
        w, runs = r['wire'], r['runs']
        if w == '01':
            continue
        j = int(w[0])
        for op in ('S'+str(j), 'M'+str(j)):
            if outcomes[r['seed'], w, op, 1-j]:
                continue
            target = late if outcomes[r['seed'], w, op, j] else silent
            target.append([r['seed'], w, op])
            if target is late and runs[op][0][j][:2] != runs[''][0][j][:2]:
                raise ValueError('earlier change did not arrive')
    return dict(main=bounds(ATOMS), pairs=bounds(OPS[8:]), paired=paired,
                upstream_last_tick=late, upstream_silent=silent)


if __name__ == '__main__':
    data = diagnostic([json.loads(t) for t in (HERE/'traces.jsonl').read_text().splitlines()],
                      json.loads((HERE/'scores.json').read_text()))
    print(data['main'], data['pairs'])
    print({m: {k: len(v) for k, v in r.items()} for m, r in data['paired'].items()})
    print('late',len(data['upstream_last_tick']), 'silent',len(data['upstream_silent']))
    with (HERE/'contrast.json').open('x') as f:
        json.dump(data, f, indent=1)
        f.write('\n')
