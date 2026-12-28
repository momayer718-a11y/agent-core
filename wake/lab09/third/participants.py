"""Public replay of every observed command and the paired fixed-action contrasts."""
import csv
import io
import json
from boards import HERE, SITES, act, best, branch, position, require

HEADER = 'slot seed role open read act seal commands errors'.split()


def parse(text):
    data = list(csv.reader(io.StringIO(text)))
    require(data and data[0] == HEADER, 'schema')
    require(len(data) == 21, 'missing or extra slot')
    rows = {}
    for line in data[1:]:
        require(len(line) == len(HEADER), 'columns')
        row = dict(zip(HEADER, line))
        slot = int(row['slot'])
        require(slot not in rows, 'duplicate slot')
        seed, role, opened = position(slot)
        arm = '-' if opened is None else str(int(opened))
        require(line[:4] == [str(slot), str(seed), role, arm], 'branch mapping')
        require(line[-2:] == ['2', '0'], 'command budget or refusal')
        require(len(row['read']) == 4 and set(row['read']) <= set('01'), 'board')
        require(act(row['read'], row['act']) == row['seal'], 'seal mismatch')
        rows[slot] = row
    require(list(rows) == list(range(1, 21)), 'seat order')
    return rows


def replay(text):
    rows = parse(text)
    observations = {}
    optima = {}
    for i, r in rows.items():
        score, options = best(r['read'], r['role'])
        optima[str(i)] = dict(maximum=score, optimal=options, chosen_optimal=r['act'] in options)
    for k, (seed, (A, B, a, b, c, d, first_open)) in enumerate(SITES.items()):
        root = k*5+1
        source = rows[root]
        require(source['read'] == A, 'source mismatch')
        actual, frozen = {}, {}
        for idx, opened in enumerate((first_open, not first_open)):
            key = 'open' if opened else 'cut'
            mid, last = rows[root+1+idx], rows[root+3+idx]
            actions = (source['act'], mid['act'], last['act'])
            on = branch(seed, True, *actions)
            off = branch(seed, False, *actions)
            sham = branch(seed, True, *actions, suppress=True)
            path = on if opened else off
            for t, row, board in ((1, mid, 'B'), (3, last, 'A')):
                require(path['ticks'][t]['read'] == row['read'], 'impossible read')
                require(path['ticks'][t][board] == row['seal'], 'record mismatch')
            actual[key] = path
            origin = on['before'] != sham['before']
            frozen[key] = dict(
                script=list(actions), on=on, off=off, forward_suppressed=sham,
                first_origin=1+d if origin else None,
                edge_pre=on['before'] != off['before'],
                origin_pre=origin, edge_final=on['final'] != off['final'],
                origin_final=on['final'] != sham['final'])
        op, cut = actual['open'], actual['cut']
        require(op['ticks'][1]['read'] == cut['ticks'][1]['read'], 'unequal forward reads')
        flags = dict(
            forward=op['sent'] != A[a-1],
            mid_choices_differ=op['ticks'][1]['action'] != cut['ticks'][1]['action'],
            read_diff=op['before'] != cut['before'],
            source_diff=frozen['open']['origin_pre'],
            last_choices_differ=op['ticks'][3]['action'] != cut['ticks'][3]['action'],
            final_diff=op['final'] != cut['final'])
        flags['read_without_source'] = flags['read_diff'] and not flags['source_diff']
        flags['final_without_read'] = flags['final_diff'] and not flags['read_diff']
        flags['source_hidden_at_final'] = flags['source_diff'] and not flags['final_diff']
        for arm in ('open', 'cut'):
            flags['final_disagrees_with_fixed_'+arm] = flags['final_diff'] != frozen[arm]['edge_final']
        observations[str(seed)] = dict(actual=actual, fixed=frozen, flags=flags)
    totals = {key: sum(site['flags'][key] for site in observations.values()) for key in flags}
    by_script = {arm: {name: sum(o['fixed'][arm][name] for o in observations.values())
                       for name in ('edge_pre','origin_pre','edge_final','origin_final')}
                 for arm in ('open','cut')}
    return dict(seats=len(rows), commands=sum(int(v['commands']) for v in rows.values()),
                decisions=len(rows), errors=sum(int(v['errors']) for v in rows.values()),
                optimal=sum(r['chosen_optimal'] for r in optima.values()),
                totals=totals, fixed_counts=by_script, sites=observations, optima=optima)


if __name__ == '__main__':
    result = replay((HERE/'visits.csv').read_text())
    print({k: v for k, v in result.items() if k not in ('sites','optima')})
    for seed, site in result['sites'].items():
        print(seed, site['flags'])
        for arm, record in site['fixed'].items():
            print(arm, record['script'], record['first_origin'],
                  [(record[k]['before'],record[k]['final']) for k in ('on','off','forward_suppressed')])
    with (HERE/'replay.json').open('x') as f:
        json.dump(result, f, indent=1)
        f.write('\n')
