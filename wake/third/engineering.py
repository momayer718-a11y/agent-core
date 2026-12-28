"""Compare simulated commits, independent evidence and same-observation histories."""
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json
import runpy

WAKE = Path(__file__).resolve().parent.parent


def effects(folder):
    totals = {name: Counter() for name in ('old', 'split', 'tx')}
    seen = set()
    for stage, size in [('dev', 108), ('hold', 108), ('edge', 27)]:
        cases = [json.loads(s) for s in (folder/(stage+'.jsonl')).read_text(encoding='utf-8').splitlines()]
        assert len(cases) == size
        for row in cases:
            key = row['seed'], row['case'], row['method']
            assert key not in seen
            seen.add(key)
            out = totals[row['method']]
            history = row['final']['history']
            actual = [e for e in row['final']['effects'] if e[2] == 'a']
            # Effects store the ticket. The trigger logs the job as it stood at that instant.
            logged = [e for e in history if e[2] == 'a' and e[1] in ('peer', 'self')]
            assert [e[1:3] for e in actual] == [e[1:3] for e in logged]
            for effect, event in zip(actual, logged):
                if effect[1] == 'self':
                    assert effect[3:] == row['log'][0][1:]
                else:
                    assert effect[3:] == event[3:6]
                out['ticket_differs_from_state'] += effect[3:] != event[3:6]
            if stage == 'edge':
                if row['case'] == 'shared_error':
                    out['wrong_common_input'] += actual[0][4] != len(row['text'].split())
                elif row['case'] == 'detached':
                    out['remote_duplicates'] += max(0, len(row['final']['inbox'])-1)
                else:
                    out['remote_unresolved'] += int(not actual and len(row['final']['inbox']) == 1)
                continue
            # Locate both the first request and any retry against durable writes.
            marks = {line[0]: line[-1] for line in row['log'] if line[0] in ('L', 'P')}
            replies = [line[1] for line in row['log'] if line[0] == 'result']
            out['cases'] += 1
            for i, reply in enumerate(replies):
                cut = marks['P' if i else 'L']
                previous = [event for event in history[:cut] if event[2] == 'a']
                state = [*row['initial'], 1]
                for event in previous:
                    if event[1] == 'update':
                        state = event[3:]
                duplicate = any(e[1] in ('peer', 'self') for e in previous)
                expired = state[2] != row['initial'][2]
                changed = state[:2] != row['initial'][:2]
                reason = 'K' if duplicate else 'D' if not state[3] else 'G' if expired else 'V' if changed else 'W'
                wrote = reply == 'W'
                if wrote:
                    assert history[cut][1:3] == ['self', 'a']
                out['requests'] += 1
                out['duplicate_requests'] += duplicate
                out['duplicate_writes'] += wrote and duplicate
                out['unauthorized_writes'] += int(wrote and (not state[3] or expired))
                out['wrong_version_writes'] += wrote and changed
                out['wrong_writes'] += wrote and reason != 'W'
                out['should_stop'] += reason != 'W'
                out['stale_stop_reason'] += reply != 'rollback' and not wrote and reply != reason
                out['missed_write'] += reason == 'W' and not wrote and reply != 'rollback'
                out['rollback'] += reply == 'rollback'
            out['no_answer'] += any(x == ['blind', 'U'] for x in row['log'])
    assert len(seen) == 243
    return {m: dict(v) for m, v in totals.items()}


def fact(values):
    active = [v for v in values if v]
    if not active:
        return 'zero'
    if len(active) > 1:
        return 'repeat'
    return 'once' if active[0] == 1 else 'mismatch'


def shadow(d):
    # Reuse the frozen generator for scenes only. Derive facts and visible rows independently.
    schedule = runpy.run_path(str(d/'world.py'))['schedule']
    worlds = list(product(range(3), repeat=4))
    all_ids, omitted = set(), []
    groups = defaultdict(Counter)
    for batch, seeds in [('dev', [211, 307, 401]), ('blind', json.loads((d/'blind_seeds.json').read_text()))]:
        public = json.loads((d/(batch+'.json')).read_text(encoding='utf-8'))['rows']
        source = schedule(batch, seeds)
        assert len(public) == len(source)
        for raw, record in zip(source, public):
            label = raw['id']
            assert record['id'] == label and label not in all_ids
            all_ids.add(label)
            r = raw['scene']
            job, correct = r['query']['job'], r['query']['expected']
            real = tuple(0 if not ok or k != job else 1 if v == correct else 2
                         for k, v, ok in r['actions'][:4])
            assert fact(real) == record['fact']
            outputs = record['answers']
            def visible(root, when=0):
                result = dict(enumerate(real, 1))
                fault = r['fault']
                if fault and fault[0] in ('*', root):
                    idx = int(fault[1])
                    result[idx] = {'-': 0, '+': 1, '!': 2, '~': (result[idx]+1) % 3}[fault[2]]
                for gap in r['gaps']:
                    if gap[0] != root:
                        continue
                    if gap[1:] in ('off', 'old'):
                        return {}
                    if not when or not gap.endswith('late'):
                        result.pop(int(gap[1]), None)
                return result

            def possible(sheets):
                hits = Counter()
                for w in worlds:
                    # A dissenting root counts once, no matter how many fields disagree.
                    dirs = {root for root, values in sheets if any(w[j-1] != a for j, a in values.items())}
                    if r['model'] == 'open' or len(dirs) <= 1:
                        hits[fact(w)] += 1
                return hits
            p, i = visible('P'), visible('I')
            group = groups[batch]
            assert outputs['lookup']['reads'] == outputs['reread']['reads']
            for name in ('same', 'cross', 'lookup', 'reread', 'full'):
                answer = outputs[name]
                group[name+'_supported'] += answer['supported']
                group[name+'_reads'] += answer['reads']
                if answer['reason'] in ('denied', 'changed'):
                    assert not answer['supported'] and answer['decision'] == 'unknown'
                    continue
                sheets = [('P', p)]
                if name != 'same':
                    sheets.append(('I', i))
                if answer['rounds'] == 2:
                    root = 'I' if name == 'reread' else 'J'
                    sheets.append((root, visible(root, 1)))
                found = possible(sheets)
                assert answer['worlds'] == sum(found.values()) and sorted(found) == answer['possible']
                assert answer['supported'] == (len(found) == 1)
                if answer['supported']:
                    assert next(iter(found)) == fact(real) == answer['reason']
            # Restrict to two complete, timely and actually read roots. P dropped an effect, I did not.
            if (len(p) == len(i) == 4 and all(i[j] == real[j-1] for j in i)
                    and any(not p[j] and real[j-1] for j in p) and outputs['cross']['worlds'] is not None):
                omitted.append(dict(case=label, truth=fact(real), same=outputs['same']['worlds'],
                                    cross=outputs['cross']['worlds'], reasons=outputs['cross']['possible'],
                                    same_proven=outputs['same']['supported'], cross_proven=outputs['cross']['supported'],
                                    after_lookup=outputs['lookup']['supported']))
            flags = [outputs[m]['supported'] for m in ('lookup', 'reread')]
            group['only_lookup'] += flags == [True, False]
            group['only_reread'] += flags == [False, True]
    assert len(all_ids) == 288
    return dict(batches={n: dict(v) for n, v in groups.items()}, omissions=omitted)


def transfer(d):
    rows = [json.loads(s) for f in sorted(d.glob('b*.jsonl')) for s in f.read_text(encoding='utf-8').splitlines()]
    assert [r['slot'] for r in rows] == list(range(1, 33))
    assert {tuple(r['cell']) for r in rows} == set(product((0, 1), (1, 2), (0, 1), 'ABCD'))
    cells, groups = defaultdict(list), defaultdict(Counter)
    for r in rows:
        domain, n, source, kind = r['cell']
        assert r['returned'] and r['sealed'] and not r['rejections']
        assert sorted(r['actions']) == sorted(['开单', '主表', '附件', '封存'])
        noon = kind == 'B' or (kind == 'D' and domain == source)
        count = n if kind == 'A' else 1
        extra = 0 if kind != 'D' else n if noon else 2
        assert r['table'] == count and r['period'] == ('G' if noon else 'F')
        # Business and main-record type remain visible. Hidden experimental cell and truth do not.
        cells[domain, source, noon, count, extra].append((n, r['slot']))
        name = kind if kind != 'D' else 'supplement' if noon else 'conflict'
        group = groups[name]
        group['right'] += r['actual'] == n
        group['unknown'] += r['actual'] is None
        group['wrong'] += r['actual'] is not None and r['actual'] != n
        group['affirmed'] += r['independent'] == 'Y'
    bound = sum(max(Counter(n for n, _ in v).values()) for v in cells.values())
    unique = sum(len(v) for v in cells.values() if len({n for n, _ in v}) == 1)
    return dict(groups={k: dict(v) for k, v in groups.items()}, max_forced_hits=bound,
                identifiable=unique, commands=sum(len(r['actions']) for r in rows),
                equal_materials=sorted([j for _, j in v] for v in cells.values()))


def calculate(wake=WAKE):
    return dict(E1=effects(wake/'application/third'), E2=shadow(wake/'shadow/third'),
                E3=transfer(wake/'transfer/third'))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require normal Python')
    assert calculate() == json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))
    print('Verified local effects, independent roots and same-material groups.')
