"""Public projection. Each event is one request followed by its local response."""
import json
from field import (HERE, ORDER, MAPS, require, terrain, scan, flip, stamp, first,
                   compare, earliest, visible)


def same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def setup(slot, prior):
    require(type(slot) is int and 1 <= slot <= 24, 'slot')
    s, arm = ORDER[slot-1]
    d, body, _, _ = MAPS[s]
    source, h = None, []
    if arm not in 'OB':
        parent = {'K': 'O', 'M': 'O', 'T': 'K', 'C': 'B'}[arm]
        source = ORDER.index((s, parent))+1
        require(source in prior and prior[source]['sealed'], 'source')
        h = prior[source]['path']
        if arm == 'M':
            h = flip(h)
    return dict(slot=slot, s=s, d=d, arm=arm, body=body, source=source,
                budget=3 if arm == 'O' else 10), h


def rebuild(slot, prior, commands):
    meta, h = setup(slot, prior)
    base, body = terrain(meta['s'], meta['d']), meta['body']
    require(type(commands) is str and commands.startswith('0')
            and commands.endswith('30') and set(commands) <= set('0123!'), 'sequence')
    path, events = [], []
    sealed = False
    for a in commands:
        ok = a == '0' or (not sealed and
                          (a == '3' or (a in '12' and len(path) < meta['budget'])))
        if ok and a in '12':
            path.append(body if a == '2' else -body)
        if ok and a == '3':
            sealed = True
        y = scan(base, h, path)[-1]
        events.append([ok, body*sum(path), y, meta['budget']-len(path), int(sealed)])
    ys = scan(base, h, path)
    require(sealed, 'missing seal')
    return dict(**meta, commands=commands, events=events, path=path, readings=ys,
                x=sum(path), harvest=ys[-1], gain=ys[-1]-scan(base, [], path)[-1],
                first_turn=next((i+1 for i in range(1, len(path))
                                 if path[i] != path[i-1]), None),
                rejected=sum(not r[0] for r in events), sealed=sealed, returned=True)


def validate(row, prior):
    expected = rebuild(len(prior)+1, prior, row['commands'])
    require(same(row, expected), f"invalid record at slot {len(prior)+1}")


def load(n=24):
    prior = {}
    for file in sorted(HERE.glob('batch*.jsonl')):
        start = len(prior)+1
        for line in file.read_text().splitlines():
            row = json.loads(line)
            validate(row, prior)
            prior[len(prior)+1] = row
        require(file.name == f'batch{start:02d}-{len(prior):02d}.jsonl', 'batch order')
    require(len(prior) == n, 'missing or additional records')
    return prior


def contrast(a, b, prior):
    base = terrain(a['s'], a['d'])
    p, q = a['path'], b['path']
    x, y = setup(a['slot'], prior)[1], setup(b['slot'], prior)[1]
    r = compare(p, q, a['readings'], b['readings'])
    r.update(table_diff=stamp(x) != stamp(y), visible_diff=visible(x) != visible(y),
             earliest=earliest(base, x, y))
    for v, h, other in [(a, x, y), (b, y, x)]:
        route = v['path']
        mirror = scan(base, flip(h), flip(route))
        require(mirror == v['readings'], 'joint mirror')
        r[v['arm']] = dict(original=v['readings'], swap=scan(base, other, route),
                           erased=scan(base, [], route), body_only=scan(base, h, flip(route)),
                           joint_mirror=mirror)
    return r


def comparisons(prior):
    group = {(v['s'], v['arm']): v for v in prior.values()}
    out = {}
    for s in MAPS:
        row = {}
        for name in ('KB', 'KM', 'TC'):
            if all((s, b) in group for b in name):
                a, b = (group[s, arm] for arm in name)
                row[name] = contrast(a, b, prior)
        if 'TC' in row:
            k, t = row['KB'], row['TC']
            row['chain'] = (k['decision'] is not None and not k['early']
                            and t['table_diff'] and t['visible_diff']
                            and t['both_continue'] and t['kind'] == 'opposite')
            row['strict'] = row['chain'] and k['kind'] == 'opposite'
        out[str(s)] = row
    return out


if __name__ == '__main__':
    import sys
    data = load(int(sys.argv[1]) if len(sys.argv) > 1 else 24)
    print('verified', len(data))
    for s, row in comparisons(data).items():
        for label, v in row.items():
            if isinstance(v, dict):
                print(s, label, {k: val for k, val in v.items() if len(k) > 1})
