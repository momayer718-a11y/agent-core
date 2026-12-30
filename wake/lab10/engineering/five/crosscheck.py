"""Independent census of all scheduled work, history edits, resets and pairs."""

from collections import Counter, defaultdict
from itertools import product

from calendar_check import (
    Decisions, LABELS, bill, changed, check_run, check_shifts, check_totals,
    decode, emit, entries, hexword, judge, match, moves, phases, require, rows, schedule, starts,
)


def mark_effects(dates, ref, shifted, who, j, gate, phase, clears, count):
    """Take only the future jobs and reattach the full earlier collision bitmaps."""
    at = dates[who][j]
    normal, instant, compressed = ref
    trial, acts, moved = shifted
    buckets = Counter()
    for age, party, key in product(('early', 'late', 'clear'), ('own', 'other'),
                                   ('n', 'f', 's', 'net')):
        buckets[age + '_' + party + '_' + key] = 0
    buckets['focal'] = normal[who][j] - trial[who][j]
    count['paid'] += buckets['focal'] < 0
    events = Counter()
    times = sorted(set(dates[0]) | set(dates[1]))
    for tick in times:
        free = tick > at and all(
            normal[p][i] < tick and trial[p][i] < tick
            for p in (0, 1) for i, x in enumerate(dates[p]) if x < tick)
        people = [p for p in (0, 1) if tick in dates[p]]
        if free:
            suffix = tuple(tuple(v for v in seq if v >= tick) for seq in dates)
            tail0 = tuple(s[-len(d):] if d else () for s, d in zip(normal, suffix))
            tail1 = tuple(s[-len(d):] if d else () for s, d in zip(trial, suffix))
            def carry(old):
                args = [(stream, (old % (1 << tick)) | sum(1 << z for z in stream))
                        for stream in suffix]
                return schedule(gate, phase, *args)[0]

            x, y, z = carry(moved), carry(compressed), carry(0)
            require(x == tail1 and y == tail0, 'swapped history failed')
            for policy in (instant, acts):
                timeline = [entries(d, w) for d, w in zip(dates, policy)]
                reset = schedule(gate, phase, *timeline, cut=tick)[0]
                after = tuple(s[-len(d):] if d else () for s, d in zip(reset, suffix))
                require(after == z, 'residual reset')
            info = {'u': tick}
            for name, mask in (('now', compressed), ('wait', moved)):
                prior = max((i for i in range(tick) if mask >> i & 1), default=-1)
                info['old_'+name] = prior
                info['hot_'+name] = int(gate == 'memory' and prior in range(max(0, tick-5), tick))
            for p, side in enumerate('ab'):
                here = p in people
                info['gain_'+side] = tail0[p][0] - tail1[p][0] if here else ''
                info['swap_'+side] = x[p][0] - y[p][0] if here else ''
                info['clear_'+side] = 0 if here else ''
                if here:
                    sign = (info['hot_now'] - info['hot_wait']) if len(people) == 2 else 0
                    value = info['gain_'+side]
                    require((value > 0)-(value < 0) == sign, 'wrong residual sign')
                    require(not (sign > 0 and buckets['focal'] < 0), 'paid benefit')
            match(clears.pop(tick), info)
            count['clear_ticks'] += 1
            events['ticks'] += 1
            events['positive'] += tail0[people[0]][0] > tail1[people[0]][0]
            events['negative'] += tail0[people[0]][0] < tail1[people[0]][0]

        for p in people:
            i = dates[p].index(tick)
            if (p, i) == (who, j):
                continue
            party = 'own' if p == who else 'other'
            net = normal[p][i] - trial[p][i]
            ages = ['early'] if tick <= at else (['late', 'clear'] if free else ['late'])
            for age in ages:
                stem = age + '_' + party + '_'
                buckets[stem + 'n'] += 1
                buckets[stem + 'f'] += net > 0
                buckets[stem + 's'] += net < 0
                buckets[stem + 'net'] += net
            if free:
                count['clear_jobs'] += 1
                count['clear_fast'] += net > 0
                count['clear_slow'] += net < 0
    require(not clears, 'extra clear events')
    count['positive'] += events['positive'] > 0
    count['negative'] += events['negative'] > 0
    return buckets, events['ticks']


def index(row):
    return row['case'], int(row['who']), int(row['idx'])


def intervention(batch, gate, phase, dates, ref, learned, key, tests, clear, bins,
                 identities, decisions, count, records):
    case, who, j = key
    at = dates[who][j]
    starts0, acts0, _ = ref
    starts1, acts1, _ = learned
    ns = sum(b < at for b in starts0[who])
    gap = dates[who][j] - dates[who][j-1]
    lo = min(i for i in range(1, ns) if dates[who][i] - dates[who][i-1] == gap)
    visible = tuple(b+1 for b in starts0[who][:ns])
    rewrite = visible[:lo] + tuple(v+1 for v in dates[who][lo:ns])
    ordered = all(u < v for u, v in zip(rewrite, rewrite[1:]))
    count['edits'] += 1
    count['unordered'] += not ordered
    for heading in tests:
        match(tests[heading][key], {'at': at})
    patch = tests['edit'].pop(key)
    viewed, actions, _ = check_run(patch, gate, phase, dates, starts0)
    records.append((gate, 'edit', patch))
    match(patch, {'lo': lo, 'hi': ns, 'ordered': int(ordered)})
    decisions.replay('learn', dates, actions, viewed, (who, j, lo, ns))
    require(actions[who][j] == 0, 'decision unaffected by edit')
    for q, stream in enumerate(dates):
        require([x for x in starts1[q] if x < at] == [x for x in viewed[q] if x < at],
                'earlier starts were modified')
        for k, t in enumerate(stream):
            if t <= at and (q, k) != (who, j):
                require(acts1[q][k] == actions[q][k], 'edit spread too fast')
    compare = judge(bill(dates, starts1), bill(dates, viewed), changed(starts1, viewed))
    match(patch, {'versus_' + tag: value for tag, value in zip(LABELS, compare)})
    count['edit_joint'] += compare[0]
    count['edit_hurt'] += compare[2]
    count['unchanged'] += starts1 == viewed

    pulse = tests['pulse'].pop(key)
    records.append((gate, 'pulse', pulse))
    alt = check_run(pulse, gate, phase, dates, starts0)
    decisions.replay('now', dates, alt[1], alt[0], pin=(who, j, 1, 'pulse'))
    detail, n = mark_effects(dates, ref, alt, who, j, gate, phase, clear.pop(key, {}),
                             count)
    match(tests['effects'].pop(key), detail)
    win = judge(bill(dates, starts0), bill(dates, alt[0]), changed(starts0, alt[0]))[0]
    rev = judge(bill(dates, alt[0]), bill(dates, starts0), changed(alt[0], starts0))[0]
    before = tests['prefix'].pop(key)
    match(before, {'gate': gate, 'arrivals': hexword(dates[who][:j+1]),
                   'returns': hexword(visible), 'actions': 'w' + '0'*j, 'wait_wins': win,
                   'now_wins': rev, 'focal': detail['focal'], 'clear_ticks': n})
    group = int(before['group'])
    signature = (batch, gate, dates[who][:j+1], visible, acts0[who][:j])
    require(identities.setdefault(signature, group) == group, 'split one local history')
    counts = bins[batch, gate, group]
    counts['wait_wins'] += win
    counts['now_wins'] += rev
    counts['n'] += 1


def periodic(evidence, batch, period, size, decisions, shifted, fork_counts, crossings):
    options = phases(period, size)
    boards = rows(evidence, batch + '_cases')
    arms = ('now', 'fixed', 'erase', 'mismatch', 'learn', 'revision')
    samples = {a: rows(evidence, batch + '_' + a) for a in arms}
    rotations = {a: rows(evidence, batch + '_' + a + '_shift') for a in ('learn', 'revision')}
    lifted = ('pulse', 'edit', 'prefix', 'effects')
    tests = {}
    for name in lifted:
        seq = rows(evidence, batch + '_' + name)
        tests[name] = {index(r): r for r in seq}
        require(len(tests[name]) == len(seq), 'duplicate intervention')
    cleared = defaultdict(dict)
    for r in rows(evidence, batch + '_clear'):
        key = index(r)
        when = int(r['u'])
        require(when not in cleared[key], 'duplicate empty floor')
        match(r, {'at': tests['pulse'][key]['at']})
        cleared[key][when] = r
    runs = []
    bins = defaultdict(Counter)
    identities = {}
    full = 6*len(options)**2
    for seq in [boards, *samples.values(), *rotations.values()]:
        require(len(seq) == full, 'missing board')
    population = product(('rigid', 'spring', 'memory'), range(2), options, options)
    for k, (gate, phase, a, b) in enumerate(population):
        case = batch[0].upper() + str(k).zfill(4)
        dates = (a, b)
        match(boards[k], {'case': case, 'gate': gate, 'phase': phase,
                          'a': hexword(a), 'b': hexword(b)})
        baseline = starts(samples['now'][k])
        actual = {}
        for name in arms:
            row = samples[name][k]
            require(row['case'] == case, 'case mismatch')
            runs.append((gate, name, row))
            times, actions, hits = check_run(row, gate, phase, dates, baseline)
            decisions.replay(name, dates, actions, times)
            actual[name] = times, actions, hits
            if name in rotations:
                rot = rotations[name][k]
                require(rot['case'] == case, 'wrong schedule')
                flags = check_shifts(rot, gate, phase, dates, baseline, actions)
                shifted[batch, gate, name].update(flags)

        old, new = samples['learn'][k], samples['revision'][k]
        cross = crossings[batch, gate]
        cross['n'] += 1
        cross['changed_choices'] += actual['learn'][1] != actual['revision'][1]
        cross['changed_times'] += actual['learn'][0] != actual['revision'][0]
        for field in ('joint', 'safe', 'hurt'):
            cross[field + '_gained'] += old[field] < new[field]
            cross[field + '_lost'] += old[field] > new[field]
        requests = [(t, p, i) for p in range(2) for i, t in enumerate(dates[p])
                    if actual['learn'][1][p][i]]
        if requests:
            count = fork_counts[batch, gate]
            count['worlds'] += 1
            for tick, p, i in requests:
                if tick == min(requests)[0]:
                    intervention(batch, gate, phase, dates, actual['now'], actual['learn'],
                                 (case, p, i), tests, cleared, bins, identities,
                                 decisions, count, runs)
    require(not cleared and not any(tests.values()), 'unexplained interventions')
    require(len(bins) == len(identities), 'merged histories')
    for r in rows(evidence, 'prefix_groups'):
        if r['batch'] != batch:
            continue
        gate = r['gate']
        values = bins.pop((batch, gate, int(r['group'])))
        mixed = int(min(values['wait_wins'], values['now_wins']) > 0)
        match(r, dict(values, opposite=mixed))
        count = fork_counts[batch, gate]
        count['groups'] += 1
        count['mixed'] += mixed
        count['bound'] += min(values['wait_wins'], values['now_wins'])
        count['wait_wins'] += values['wait_wins']
        count['now_wins'] += values['now_wins']
    require(not bins, 'missing history counts')
    totals = rows(evidence, batch + '_totals')
    if batch == 'dev':
        totals.extend(rows(evidence, 'dev_revision_totals'))
    check_totals(runs, totals)


def compare(prefix, data, dates, p, a, b):
    stats0, stats1 = bill(dates, a), bill(dates, b)
    flags = judge(stats0, stats1, changed(a, b))
    rev = judge(stats1, stats0, changed(b, a))
    paid = a[p][3] < b[p][3]
    later = a[1-p][-1] - b[1-p][-1]
    result = dict(win=flags[0], reverse=rev[0], hurt=flags[2], net=flags[-1],
                  focal=a[p][3]-b[p][3], later_own=a[p][-1]-b[p][-1], later_other=later,
                  paid_gain=int(paid and later > 0 and flags[0]))
    match(data, {prefix+'_'+k: v for k, v in result.items()})
    return result


def fresh(evidence, decisions, shifted, summary):
    rosters = rows(evidence, 'new_cases')
    links = rows(evidence, 'new_pairs')
    rotations = rows(evidence, 'new_shift')
    games = rows(evidence, 'new_memory_runs') + rows(evidence, 'new_latent_runs')
    lookup = {(r['case'], r['arm']): r for r in games}
    require((len(rosters), len(links), len(rotations), len(lookup), len(games)) ==
            (3072, 768, 3072, 33792, 33792), 'nonperiodic cases')
    names = ('now', 'fixed', 'erase', 'mismatch', 'learn', 'pulse', 'skip',
             'cut_now', 'cut_pulse', 'cut_learn', 'cut_skip')
    comparisons = [('only', 'now', 'pulse'), ('live', 'skip', 'learn'),
                   ('ordinary', 'now', 'learn'), ('reset', 'cut_now', 'cut_pulse'),
                   ('adaptive_reset', 'cut_skip', 'cut_learn')]
    seen = {}
    logs = []
    for k, row in enumerate(rosters):
        gate = 'memory' if k < 1536 else 'latent'
        o, phase, p = (k // m % 2 for m in (768, 384, 192))
        g, h, d, offset = 2 + k//48 % 4, 7 + k//16 % 3, 4 + k//4 % 4, k % 4 - 1
        s = o + g
        t = s + h + g
        u = t + d
        dates = [None, None]
        dates[p] = (o, s, t-g, t, u)
        dates[1-p] = (o, s, t+offset, u)
        case = 'N' + str(k).zfill(4)
        match(row, dict(case=case, gate=gate, origin=o, phase=phase, who=p, g=g, h=h, d=d,
                        offset=offset, at=t, u=u, a=hexword(dates[0]), b=hexword(dates[1])))
        ref = starts(lookup[case, 'now'])
        times = {}
        actions = {}
        for name in names:
            current = lookup.pop((case, name))
            logs.append((gate, name, current))
            mode = name.removeprefix('cut_')
            reset = name != mode
            tr, acts, _ = check_run(current, gate, phase, dates, ref, cut=u if reset else None)
            times[name], actions[name] = tr, acts
            if reset:
                require(all(old[-2] < u and old[:-1] == new[:-1]
                            for old, new in zip(times[mode], tr))
                        and actions[mode] == acts, 'early change on reset')
            pin = None
            if mode in ('pulse', 'skip'):
                pin = (p, 3, int(mode == 'pulse'), mode)
                mode = 'learn' if mode == 'skip' else 'now'
            decisions.replay(mode, dates, acts, tr, pin=pin)
        wait = actions['learn']
        first = min((x, side, i) for side in (0, 1)
                    for i, x in enumerate(dates[side]) if wait[side][i])
        require(first == (t, p, 3) and not wait[1-p][2], 'first changed job')
        key = (hexword(dates[p][:4]), hexword(x+1 for x in times['learn'][p] if x < t),
               'w' + ''.join(map(str, wait[p][:3])))
        match(row, dict(local_dates=key[0], local_returns=key[1], local_actions=key[2],
                        first_here=1))
        require(rotations[k]['case'] == case, 'wrong nonperiodic coverage')
        shifted['new', gate, 'learn'].update(check_shifts(rotations[k], gate, phase, dates,
                                                           ref, wait))
        for label, left, right in comparisons:
            result = compare(label, row, dates, p, times[left], times[right])
            totals = summary[gate, label]
            totals['n'] += 1
            totals.update(result)
            totals['later_changed'] += bool(result['later_own'] or result['later_other'])
            if offset == 0:
                seen[label] = case, key, result['win']
            if offset == 1:
                prior_case, earlier, win = seen.pop(label)
                pair = links[k//4]
                require(earlier == key, 'pair has different past')
                conflict = win * result['reverse']
                match(pair, dict(gate=gate, together=prior_case, next=case, same_prefix=1))
                match(pair, {label+'_left': win, label+'_right': result['reverse'],
                             label+'_oppose': conflict})
                totals['pairs'] += 1
                totals['conflicts'] += conflict
    require(not seen and not lookup, 'unmatched board')
    check_totals(logs, rows(evidence, 'new_totals'))


def flatten(labels, data):
    return emit([dict(zip(labels.split(), k)) | dict(v) for k, v in data.items()])


def audit(evidence, verbose=False):
    """Recompute with the independent bit calendar and compare all evidence rows."""
    decisions = Decisions()
    shifts, forks, crossings, new = [defaultdict(Counter) for _ in range(4)]
    for label, period, count in (('dev', 8, 2), ('hold', 9, 3)):
        periodic(evidence, label, period, count, decisions, shifts, forks, crossings)
        if verbose:
            print('calendar and local histories agree', label, flush=True)
    fresh(evidence, decisions, shifts, new)
    require(sum(c['n'] for c in shifts.values()) == 2542464, 'offset count')
    return {'decisions.csv': emit(decisions.summary()),
            'budgets.csv': flatten('batch gate rule', shifts),
            'changes.csv': flatten('batch gate', crossings),
            'forks.csv': flatten('batch gate', forks),
            'contrasts.csv': flatten('gate comparison', new)}
