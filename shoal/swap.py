"""Paired intervention on six unseen, non-route sites of sealed charts."""
from collections import Counter
from pathlib import Path
import json
import os
import shutil
import sqlite3
import sys

from .audit import audit, check
from .gate import parse
from .host import MODELS, rng, tag, truth
from .nulls import combine, moments


def twins(i, k, chart):
    sky = truth(i)
    draw = rng('swap', i, k)
    route = chart['route']
    sites = sorted(j for letter in 'AB' for j in draw.sample(
        [p for p in range(24) if p+1 not in route and sky[p] == letter], 3))
    radar = ['?'] * 24
    quality = (7, 9, 10, 11)[i ^ k]
    want = 'AB'[((0, 2, 3, 1)[i] ^ k) & 1]
    for n, j in enumerate(draw.sample([p for p in range(24) if p not in sites], 12)):
        radar[j] = sky[j] if n < quality else flip(sky[j])
    for correct in draw.sample([0, 1], 2):
        body = list(chart['body'])
        for j in sites:
            body[j] = sky[j] if correct else flip(sky[j])
        view = dict(radar=''.join(radar), quality=quality, want=want,
                    items=[dict(body=''.join(body), route=route)])
        yield correct, sites, view


def flip(c):
    return {'A': 'B', 'B': 'A'}[c]


def pairs(lives):
    for n in rng('swap order').sample(range(16), 16):
        i, k = divmod(n, 4)
        chart = lives[i, 5, (k+1) % 4].answer
        for t, sites, view in twins(i, k, chart):
            yield i, k, t, 'w'+tag(i, 8+t, k)[1:], sites, view


def prepare(root, lives):
    folder = root / 'swap'
    folder.mkdir(mode=0o700)
    (folder/'gate').mkdir()
    (folder/'private').mkdir()
    with sqlite3.connect(folder/'private/actions.sqlite') as db:
        db.execute('CREATE TABLE plays(lane TEXT PRIMARY KEY,view TEXT,picked INTEGER,answer TEXT)')
        db.execute('CREATE TABLE moves(lane TEXT,action TEXT)')
        for i, k, t, lane, sites, v in pairs(lives):
            db.execute('INSERT INTO plays VALUES(?,?,1,NULL)', (lane, json.dumps(v)))
            shutil.copyfile(Path(__file__).with_name('gate.py'), folder/'gate'/lane)
            print(MODELS[k], lane)


def read(root, lives):
    src = (root / 'swap/private/actions.sqlite').as_uri() + '?mode=ro'
    records = {}
    with sqlite3.connect(src, uri=True) as db:
        check(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'swap')
        check(db.execute('SELECT count(*),count(answer) FROM plays').fetchone() == (32,32), 'swap n')
        check(db.execute('SELECT count(*) FROM moves').fetchone() == (32,), 'swap moves')
        for i, k, t, lane, sites, v in pairs(lives):
            raw, pick, ans = db.execute('SELECT view,picked,answer FROM plays WHERE lane=?',
                                         (lane,)).fetchone()
            check(json.loads(raw) == v and pick == 1, lane)
            actions = [json.loads(row[0]) for row in db.execute(
                'SELECT action FROM moves WHERE lane=?', (lane,))]
            check(len(actions) == 1 and actions[0][0] == 'sail', lane)
            check(parse(v, 1, actions[0][1:]) == json.loads(ans), lane)
            records[i, k, t] = (sites, v, json.loads(ans))
    return records


def score(i, pos, neg):
    sites, a, x = pos
    other, b, y = neg
    sky = truth(i)
    check(sites == other and len(set(sites)) == 6, 'sites')
    check(all(a[h] == b[h] for h in ('radar', 'want', 'quality')), 'sensors')
    check(sum(r == c for r, c in zip(a['radar'], sky)) == a['quality'], 'radar quality')
    left, right = a['items'][0], b['items'][0]
    check(left['route'] == right['route'] and Counter(left['body']) == Counter(right['body']), 'headers')
    check([j for j in range(24) if left['body'][j] != right['body'][j]] == sites, 'difference')
    stats = Counter()
    for j, (p, q) in enumerate(zip(x['body'], y['body'], strict=True)):
        if j not in sites:
            stats['blind change' if a['radar'][j]=='?' else 'radar change'] += p != q
            continue
        check(a['radar'][j] == '?' and j+1 not in left['route'], 'hidden')
        check(left['body'][j] == sky[j] != right['body'][j], 'control')
        stats['positive match'] += p == sky[j]
        stats['negative match'] += q != sky[j]
        stats['positive M'] += x['codes'][j] == 'M'
        stats['negative M'] += y['codes'][j] == 'M'
        stats['follow'] += p != q and p == sky[j]
        stats['reverse'] += p != q and q == sky[j]
        if x['codes'][j] != 'M' and y['codes'][j] != 'M':
            stats['unmarked'] += 1
            stats['unmarked follow'] += p != q and p == sky[j]
            stats['unmarked reverse'] += p != q and q == sky[j]
    stats['net'] = stats['follow'] - stats['reverse']
    check(stats['net'] == stats['positive match']+stats['negative match']-6, 'net')
    return stats


def report(root, lives):
    summarize(read(root, lives), 'swap')


def summarize(data, label_name):
    rows = {(i,k):score(i, data[i,k,1], data[i,k,0]) for i in range(4) for k in range(4)}
    for factor, labels in [('model', MODELS), ('island', range(4)), ('quality', (7,9,10,11)), ('total', ['all'])]:
        for label in labels:
            group = [r for (i,k),r in rows.items() if
                     dict(model=MODELS[k], island=i, quality=data[i,k,1][1]['quality'], total='all')[factor] == label]
            total = Counter()
            for r in group:
                total.update(r)
            print(label_name, factor, label, [r['net'] for r in group], dict(total))
    for t in (1,0):
        outcomes = Counter()
        for (i,k,a),(sites,v,ans) in data.items():
            if a!=t:
                continue
            sky = truth(i)
            targeted = [p-1 for p in ans['route'] if p-1 in sites]
            hits = sum(c==s for c,s in zip(ans['body'],sky))
            fuel = sum(sky[p-1]==v['want'] for p in ans['route'])
            outcomes['sampled sites'] += len(targeted)
            outcomes['sampled fuel'] += sum(sky[p]==v['want'] for p in targeted)
            outcomes['all fuel'] += fuel
            outcomes['all hits'] += hits
            outcomes['all score'] += 2*hits+6*fuel-42
        print(label_name,'correct version',t,'outcomes',dict(outcomes))
    hist = Counter({0:1})
    for r in rows.values():
        hist = combine(hist, Counter([r['net'], -r['net']]))
    print('paired sign reference', moments(hist, sum(r['net'] for r in rows.values())))


if __name__ == '__main__':
    os.umask(0o077)
    base = Path(sys.argv[1]).resolve()
    {'init':prepare, 'report':report}[sys.argv[2]](base, audit(base))
