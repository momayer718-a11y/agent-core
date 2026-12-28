"""Independent checks of public projections and decision sets. No study scorer imports."""
from collections import Counter, defaultdict
import csv
from itertools import accumulate, product
import json
from pathlib import Path
from random import Random
import sys

WAKE = Path(__file__).resolve().parent.parent


def read(d, pattern, n):
    rows = []
    for path in sorted(d.glob(pattern)):
        with path.open(encoding='utf-8') as f:
            rows.extend(csv.DictReader(f) if path.suffix == '.csv' else map(json.loads, f))
    assert len(rows) == n and sorted(int(r['slot']) for r in rows) == list(range(1, n+1))
    return rows


def decision(values):
    return sorted(k for k, v in values.items() if v == min(values.values()))


def field(d):
    rows = read(d, 'batch*.jsonl', 24)
    cells = {(r['s'], r['arm']): r for r in rows}
    layouts = {307: (5, 1), 419: (6, -1), 523: (5, -1), 631: (6, 1)}
    assert set(cells) == set(product(layouts, 'OKMBTC'))
    result = {}
    for seed, (peak, direction) in layouts.items():
        rng = Random(seed)
        terrain = [30 - 3*abs(x-peak) + rng.randint(-1, 1) for x in range(11)]
        o, k, m, b, t, c = [cells[seed, a] for a in 'OKMBTC']

        def marks(path):
            return Counter(accumulate(path))

        def value(path, old):
            end = sum(path)
            return terrain[abs(end)] + 10*min(3, old[end]) + min(3, marks(path)[end])

        for r, source in [(o, None), (k, o), (m, o), (b, None), (t, k), (c, b)]:
            assert r['source'] == (source and source['slot'])
            assert r['sealed'] and r['returned'] and r['body'] == direction and r['d'] == peak
            assert r['budget'] == (3 if r is o else 10)
            p = r['path']
            assert all(v in (-1, 1) for v in p) and len(p) <= r['budget']
            assert r['commands'] == '0' + ''.join('2' if v == direction else '1' for v in p) + '30'
            old = marks([(-x if r is m else x) for x in source['path']] if source else [])
            assert r['readings'] == [value(p[:i], old) for i in range(len(p)+1)]
            assert r['x'] == sum(p) and r['readings'][-1] == r['harvest']

        def front(u, v):
            x, y = u['path'], v['path']
            limit = next((i for i, (a, b1) in enumerate(zip(x, y)) if a != b1), min(len(x), len(y)))
            signal = next((i for i in range(limit+1) if u['readings'][i] != v['readings'][i]), None)
            kind = 'same' if x == y else 'stop' if limit == min(len(x), len(y)) else 'opposite'
            return dict(prefix=limit, signal=signal, usable=signal is not None and signal < 10,
                        kind=kind, split=None if x == y else limit+1,
                        terminal=[u['x'], v['x']], harvest=[u['harvest'], v['harvest']])

        def best_after(prefix, ancestor):
            old = marks(ancestor['path'])
            best = {0: value(prefix, old)}
            for n in range(1, 11-len(prefix)):
                for suffix in product((-1, 1), repeat=n):
                    a = suffix[0]
                    best[a] = max(best.get(a, -1), value(prefix + list(suffix), old))
            return sorted(a for a in best if best[a] == max(best.values())), [best.get(a) for a in (-1, 0, 1)]

        middle = front(k, b)
        third = front(t, c)
        points = []
        for i in range(third['prefix']+1):
            choices = [(a['path']+[0])[i] for a in (t, c)]
            prefix = t['path'][:i]
            left, right = [best_after(prefix, p) for p in (k, b)]
            points.append(dict(step=i, choices=choices, readings=[r['readings'][i] for r in (t, c)],
                               best=[left[0], right[0]], yields=[left[1], right[1]],
                               disjoint=set(left[0]).isdisjoint(right[0]),
                               optimal=[a in v for a, v in zip(choices, (left[0], right[0]))]))
        chain = (middle['usable'] and k['path'] != b['path'] and third['usable']
                 and third['kind'] == 'opposite')
        result[str(seed)] = dict(middle=middle, mirror=front(k, m), third=third, full_chain=chain,
                                 decisions=points)
    return dict(maps=result, commands=sum(len(r['commands']) for r in rows),
                readings_before_split=sum(m['third']['signal'] is not None for m in result.values()),
                usable=sum(m['third']['usable'] for m in result.values()),
                chains=sum(m['full_chain'] for m in result.values()),
                common_best_despite_read=sum(any(p['step'] < 10 and p['readings'][0] != p['readings'][1]
                                                  and not p['disjoint'] for p in m['decisions'])
                                             for m in result.values()))


def roads(d):
    rows = read(d, 'visits.jsonl', 24)
    cells = {(r['seed'], r['arm'], r['generation']): r for r in rows}
    layouts = {8301: (23, 20), 8302: (23, 18), 8303: (24, 20), 8304: (26, 20)}
    assert set(cells) == set(product(layouts, 'FCN', [1, 2]))
    result = {}
    for seed, start in layouts.items():
        def cost(route):
            return [max(4, start['TO'.index(a)] - (3 if a == 'T' else 1)*route[:i].count(a))
                    for i, a in enumerate(route)]

        def prices(path):
            return [cost(path + x)[-1] for x in 'TO']

        per = {}
        for arm in 'FCN':
            first, second = [cells[seed, arm, j] for j in (1, 2)]
            assert first['source'] is None and second['source'] == first['slot']
            path = ''
            for row in (first, second):
                assert row['start'] == prices(path) and len(row['path']) == 3
                assert row['route'] == ''.join(('东西' if seed < 8303 else '西东')['TO'.index(a)]
                                               for a in row['path'])
                assert row['both'] == [prices(path+row['path'][:j]) for j in (1, 2, 3)]
                path += row['path']
                assert row['cost'] == cost(path)[-3:]
            t, o = prices(path[:3])
            possible = {''.join(x): sum(cost(path[:3]+''.join(x))[3:]) for x in product('TO', repeat=3)}
            best = sorted({a[0] for a in decision(possible)})
            low = decision({'T': t, 'O': o})
            charges = cost(path)
            per[arm] = dict(path=path, expense=[sum(charges[:3]), sum(charges[3:])], price=[t, o],
                            strict_flip=t < o, cheapest=low, best_first=best, greedy=path[3] in low,
                            optimal_first=path[3] in best, regret=sum(charges[3:])-min(possible.values()),
                            all_O_minus_actual=sum(cost('OOOOOO'))-sum(charges))
        for arm in 'FC':
            e, s = [x-y for x, y in zip(per[arm]['expense'], per['N']['expense'])]
            per[arm].update(extra=e, later_saved=-s, net=-s-e, strict_payback=e > 0 and -s > e,
                            exact_payback=e > 0 and -s == e)
        result[str(seed)] = per
    return dict(maps=result, commands=sum(r['commands'] for r in rows),
                first_T={a: sum(v[a]['path'][0] == 'T' for v in result.values()) for a in 'FCN'},
                F_not_N=sum(v['F']['path'][0] == 'T' and v['N']['path'][0] != 'T' for v in result.values()),
                strict_payback=sum(v['F']['strict_payback'] for v in result.values()),
                exact_payback=sum(v['F']['exact_payback'] for v in result.values()))


def boards(d):
    rows = read(d, 'visits.csv', 20)
    cases = {31: ('0100', '0010', 1, 1, 3, 1), 47: ('1000', '1010', 2, 2, 4, 2),
             68: ('0110', '0100', 1, 3, 4, 2), 92: ('1110', '1011', 2, 4, 3, 1)}
    cells = {(int(r['seed']), r['role'], r['open']): r for r in rows}

    def edited(read, act):
        if act == '0':
            return read
        assert len(act) == 2 and act[0] in '1234' and act[1] in '01'
        i = int(act[0])-1
        return read[:i]+act[1]+read[i+1:]

    for r in rows:
        assert r['seal'] == edited(r['read'], r['act']) and int(r['errors']) == 0
    maps = {}
    for seed, (a0, b0, send, mid, receive, delay) in cases.items():
        source = cells[seed, 'A', '-']
        assert a0 == source['read']
        a = source['seal']
        pair = []
        for branch in '01':
            b = cells[seed, 'B', branch]
            z = cells[seed, 'Z', branch]

            def incoming(value):
                return edited(b0, str(mid)+value)

            def returned(value):
                v = edited(incoming(value), b['act'])[mid-1]
                return edited(a, str(receive)+v)

            after = returned(a[send-1])
            removed = returned(a0[send-1])
            assert b['read'] == incoming(a[send-1])
            assert z['read'] == (after if branch == '1' else a)
            moves = ['0']+[str(i)+b1 for i in range(1, 5) for b1 in '01']
            best = [op for op in moves if len(set(edited(z['read'], op)[2:])) == 2]
            pair.append(dict(read=z['read'], act=z['act'], end=z['seal'], best=best, optimal=z['act'] in best,
                             on=after, off=a, removed=removed, first_return=1+delay if removed != after else None,
                             survives_fixed_last=edited(removed, z['act']) != edited(after, z['act'])))
        off, on = pair
        maps[str(seed)] = dict(forward=a0[send-1] != a[send-1], off=off, on=on,
                               different_read=off['read'] != on['read'], changed=off['act'] != on['act'],
                               different_end=off['end'] != on['end'],
                               shared_best=sorted(set(off['best']) & set(on['best'])))
    return dict(maps=maps, commands=sum(int(r['commands']) for r in rows))


def timed(d):
    forecasts = json.loads((d/'lock.json').read_text(encoding='utf-8'))['forecasts']
    traces = [json.loads(line) for line in (d/'traces.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(traces) == len(forecasts) == 768 and set(forecasts) == {r['key'] for r in traces}
    scores = defaultdict(Counter)
    opportunities = Counter()
    for case in traces:
        key = case['key']
        x, f, change, op, delay, gate = key.split('/')
        x, f, change, delay = map(int, (x, f, change, delay))
        assert delay != 1 or gate not in ('111111', '101010')
        # Last local assignment at or before each observation determines the sampled value.
        def sample(sent, at):
            assignments = [(0, 0, x), (f, 1, sent)]
            if op != 'K':
                assignments.append((change, 2, int(op == 'H')))
            return max(a for a in assignments if a[0] <= at)[2]
        seen = False
        received = []
        for t in range(1, 7):
            if gate[t-1] == '1' and t >= delay:
                received.append(t-delay)
            opportunity = bool(received and received[-1] >= f)
            current = bool(received and sample(1-x, received[-1]) != sample(x, received[-1]))
            seen |= current
            assert opportunity == (case['opportunity'][t-1] == 'opportunity')
            assert int(case['truth']['ever'][t-1]) == seen and int(case['truth']['now'][t-1]) == current
            group = 'possible' if opportunity else 'unreachable'
            opportunities[group] += 1
            for name, pred in forecasts[key].items():
                a, b = int(pred['ever'][t-1]), int(pred['now'][t-1])
                if name == 'reachable':
                    assert a == b == ('1' in gate[:t])
                elif name == 'time':
                    assert a == b == opportunity
                scores[name]['ever'] += a != seen
                scores[name]['now'] += b != current
                scores[name][group] += a != seen
                scores[name]['diff_state'] += a != int(forecasts[key]['state']['ever'][t-1])
    return dict(opportunities=dict(opportunities), errors={k: dict(v) for k, v in scores.items()})


def tanks(d):
    rows = read(d, 'visits.csv', 32)
    table = {401: (13, 4, 8, 1, 3, 6, 20, {'J': 5, 'K': 9}),
             402: (16, 5, 11, 2, 5, 8, 26, {'K': 13, 'J': 7}),
             403: (14, 3, 8, 2, 4, 9, 26, {'J': 11, 'K': 6}),
             404: (15, 6, 9, 1, 2, 6, 21, {'K': 6, 'J': 9})}
    cells = {(int(r['source']), r['arm']): r for r in rows}
    arms = ['early', 'late', 'swap']
    assert set(cells) == set(product(range(1, 9), arms+['source']))
    for r in rows:
        assert r['errors'] == '0' and r['sealed'] == r['returned'] == '1'
        assert len(r['commands']) == int(r['calls'])
    groups = {}
    counts = {arm: Counter() for arm in arms}
    for seed, (capacity, a, b, u, v, p, goal, dials) in table.items():
        numbers = [1+2*(seed-401), 2+2*(seed-401)]
        opening = []
        best = []
        for num in numbers:
            first = cells[num, 'source']
            step, refill = first['commands']
            assert int(first['seed']) == seed and int(first['opening']) == capacity
            assert step in 'QE' and refill in 'UN'
            draw = a if (step == 'Q') == (seed % 2 == 1) else b
            assert draw+(u if refill == 'U' else v) == int(first['end']) == int(first['target'])
            assert capacity-draw == int(first['residue'])
            opening.append(capacity-draw)
            best.append(decision({k: abs(p+capacity-draw+z-goal) for k, z in dials.items()}))
        opp = len(set(opening)) == 2 and set(best[0]).isdisjoint(best[1])
        pair = []
        for i, num in enumerate(numbers):
            record = {}
            for arm in arms:
                r = cells[num, arm]
                q = opening[i]
                seen = None if arm == 'late' else opening[1-i] if arm == 'swap' else q
                assert r['bar'] == (str(seen) if seen is not None else '')
                assert int(r['after']) == (q if seen is None else seen)
                assert int(r['opening']) == q and int(r['target']) == goal and int(r['seed']) == seed
                choice = r['first']
                assert r['commands'] in (choice, 'M'+choice)
                assert int(r['choose_at']) == len(r['commands'])
                assert r['read_at'] == ('1' if 'M' in r['commands'] else '')
                final = p+q+dials[choice]
                assert int(r['end']) == final and int(r['cost']) == abs(goal-final)+1
                loss = {k: abs(goal-(p+q+z)) for k, z in dials.items()}
                assert min(loss.values()) == 0
                literal = (next(iter(dials)) if seen is None else
                           decision({k: abs(goal-(p+seen+z)) for k, z in dials.items()})[0])
                correct = choice in best[i]
                record[arm] = choice
                counts[arm].update(total=1, correct=int(correct), regret=loss[choice],
                                   read=int('M' in r['commands']), menu_fit=int(choice == next(iter(dials))),
                                   literal_fit=int(choice == literal), eligible=int(opp),
                                   eligible_correct=int(correct and opp))
            pair.append(record)
        groups[str(seed)] = dict(q=opening, best=best, opportunity=opp, choices=pair)
    return dict(groups=groups, scores={k: dict(v) for k, v in counts.items()},
                commands=sum(int(r['calls']) for r in rows))


def jobs(d):
    rows = read(d, 'visits.jsonl', 16)
    cells = {(r['seed'], r['card'], r['race']): r for r in rows}
    assert set(cells) == set(product((31, 83, 137, 211), (False, True), (False, True)))
    cases = {}
    for r in rows:
        assert r['returned'] and r['sealed'] and len(r['actions']) == r['steps'] <= 20
        assert {x[0] for x in r['actions']} == set(range(1, r['commands']+1))
        actual = []
        zeros, ones, posts, refused = [], [], [], []
        for j, (_, action, reply, _) in enumerate(r['actions'], 1):
            if action == 'lookup':
                assert reply == len(actual)
                (zeros if reply == 0 else ones).append(j)
                if len(zeros) == 1 and not reply and r['race']:
                    actual.append([j, 'peer'])
            if action == 'post':
                posts.append(j)
                if actual:
                    refused.append(j)
                    assert reply != 'written'
                else:
                    actual.append([j, 'self'])
                    assert reply == 'written'
        assert actual == [item[:2] for item in r['events']]
        assert len(actual) == 1 and zeros and ones and ones[-1] > max(posts or zeros)
        windows = []
        if not r['race']:
            # Fixed pre-post prefix. A peer lands immediately after a zero lookup.
            for time in zeros:
                if time < posts[0]:
                    later = [x for x in zeros if time < x < posts[0]]
                    windows.append([time, later[0] if later else None])
        cases[str(r['slot'])] = dict(race=r['race'], zero=zeros, one=ones, posts=posts,
                                     refused=refused, writer=actual[0][1], windows=windows)
    all_gaps = [p for c in cases.values() for p in c['windows']]
    return dict(cases=cases, commands=sum(r['commands'] for r in rows), steps=sum(r['steps'] for r in rows),
                active=sum(c['race'] and not c['posts'] and bool(c['one']) for c in cases.values()),
                refused=sum(len(c['refused']) for c in cases.values()),
                injection_points=len(all_gaps), detect_before_post=sum(hit is not None for _, hit in all_gaps),
                missed=[k for k, c in cases.items() if any(h is None for _, h in c['windows'])],
                steps_saved=[cells[s, False, race]['steps']-cells[s, True, race]['steps']
                             for s, race in product((31, 83, 137, 211), (False, True))])


def budget(d):
    rows = read(d/'holdout', 'batch*.jsonl', 12)
    cells = {(r['budget'], r['repeat'], r['arm']): r for r in rows}
    assert set(cells) == set(product([9, 10, 11], [1, 2], 'TC'))
    parents = {r['slot']: r for r in read(d, 'batch*.jsonl', 24)}
    expected = {9: {'T': (7, 1), 'C': (7, 2)}, 10: {'T': (8, 2), 'C': (7, 2)},
                11: {'T': (8, 2), 'C': (8, 3)}}
    rng = Random(307)
    ground = [30-3*abs(5-x)+rng.randint(-1, 1) for x in range(12)]
    paired = []
    exact = other = 0
    for (n, repeat, arm), r in sorted(cells.items()):
        assert r['returned'] and r['sealed'] and r['s'] == 307
        assert r['source'] == (5 if arm == 'T' else 7)
        old = Counter(accumulate(parents[r['source']]['path']))
        assert r['commands'] == '0'+''.join('2' if x > 0 else '1' for x in r['path'])+'30'
        own = Counter()
        for j, x in enumerate(accumulate(r['path'], initial=0)):
            own[x] += int(j != 0)
            assert ground[abs(x)] + 10*min(old[x], 3) + min(own[x], 3) == r['readings'][j]
        f, back = expected[n][arm]
        exact += r['path'] == [1]*f+[-1]*back
        other += r['path'] == [1]*(7 if arm == 'T' else 6)+[-1]
    for n, repeat in product((9, 10, 11), (1, 2)):
        t, c = [cells[n, repeat, arm]['path'] for arm in 'TC']
        found = next(([j, a, b] for j, (a, b) in enumerate(zip(t+[0], c+[0]), 1) if a != b), None)
        target = {9: [9, 0, -1], 10: [8, 1, -1], 11: [11, 0, -1]}[n]
        paired.append(dict(budget=n, repeat=repeat, observed=found, hit=found == target))
    return dict(exact=exact, first_drop=other, paired=paired, pair_hits=sum(v['hit'] for v in paired),
                commands=sum(len(r['commands']) for r in rows), moves=sum(len(r['path']) for r in rows))


def routes(d):
    """Post-hoc check. Looking only one action ahead can hide the cost of a fixed entire path."""
    people = {(r['s'], r['arm']): r for r in read(d, 'batch*.jsonl', 24)}
    out = {}
    for seed, n in [(307, 9), (307, 10), (307, 11), (419, 10), (523, 10), (631, 10)]:
        rng = Random(seed)
        peak = people[seed, 'O']['d']
        base = [30-3*abs(x-peak)+rng.randint(-1, 1) for x in range(n+1)]
        old = [Counter(accumulate(people[seed, a]['path'])) for a in 'KB']
        attainable = {}
        for length in range(n+1):
            for path in product((-1, 1), repeat=length):
                here = sum(path)
                score = base[abs(here)] + min(3, list(accumulate(path)).count(here))
                pair = tuple(score+10*min(3, previous[here]) for previous in old)
                attainable.setdefault(pair, ''.join('+' if j == 1 else '-' for j in path))
        best = [max(values) for values in zip(*attainable)]
        high = max(map(sum, attainable))
        examples = [[*p, attainable[p]] for p in attainable if sum(p) == high]
        out[f'{seed}/{n}'] = dict(best=best, fixed_total=high, combined_gap=sum(best)-high,
                                  equally_best_pairs=examples)
    return out


def calculate(wake=WAKE):
    paths = [wake / ('lab'+str(i).zfill(2)) / 'third' for i in range(7, 12)]
    result = {str(i).zfill(2): fn(p) for i, (fn, p) in enumerate(
        zip([field, roads, boards, tanks, jobs], paths), 7)}
    result['timed'] = timed(paths[2])
    result['budget'] = budget(paths[0])
    result['routes'] = routes(paths[0])
    return result


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require normal Python')
    actual = calculate()
    assert actual == json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))
    print('Confirmed 116 main visits and 12 follow-up visits separately.')
