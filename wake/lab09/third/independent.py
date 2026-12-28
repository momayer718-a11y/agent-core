"""Independent audit. Use the last applicable write, without queues or paired simulation."""
from collections import Counter
from itertools import product


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def latest(x, f, local, op, sent, t):
    writes = [(0, 0, x), (f, 1, sent)]
    if op != 'K':
        writes.append((local, 2, '0' if op == 'L' else '1'))
    return max(w for w in writes if w[0] <= t)[2]


def readback(key):
    x, fs, ls, op, ds, mask = key.split('/')
    f, l, d = int(fs), int(ls), int(ds)
    arms = []
    for sent in ('10'[int(x)], x):
        def value(t):
            return latest(x, f, l, op, sent, t)
        middle, received, sink = '', '', ''
        for t in range(1, 7):
            middle += value(t)
            received += '.' if t < d else '-' if mask[t-1]=='0' else value(t-d)
            # The sink holds the last admitted packet, including an unchanged value.
            last = max([u for u in range(d, t+1) if mask[u-1] == '1'], default=None)
            sink += x if last is None else value(last-d)
        arms.append(dict(B=middle, received=received, C=sink))
    normal, sham = arms
    a, b = normal['C'], sham['C']
    truth = dict(now=''.join(str(int(u!=v)) for u,v in zip(a,b)),
                 ever=''.join(str(int(a[:t]!=b[:t])) for t in range(1,7)))
    return normal, sham, truth


def audit_program(runs, lock, scores):
    masks = ('111111','101010','010101','001100','100001','000000')
    keys = {'/'.join(p) for p in product('01','12','1234','KLH','123',masks)}
    train = {k for k in keys if k.split('/')[4]=='1' and k.split('/')[5] in masks[:2]}
    ensure(set(lock['train']) == train and len(train)==96, 'training set')
    ensure(keys-train == set(lock['forecasts']) == set(runs) and len(runs)==768, 'test set')
    for k in train:
        ensure(readback(k)[2] == lock['train'][k], 'training outcome')
    totals = Counter()
    for k, row in runs.items():
        normal, sham, truth = readback(k)
        ensure(row['actual']==normal and row['suppressed']==sham, 'independent trace')
        ensure(truth==row['truth'] and row['cut']==k[0]*6, 'independent comparison')
        reference = next((i for i, v in enumerate(truth['now'],1) if v=='1'), None)
        ensure(reference == row['first'], 'first arrival')
        for name, pair in lock['forecasts'][k].items():
            for metric in ('ever','now'):
                ensure(len(pair[metric])==6 and set(pair[metric])<=set('01'), 'unknown bit')
                totals[metric,name] += sum(p!=q for p,q in zip(pair[metric],truth[metric]))
            totals['first',name] += (pair['ever'].find('1')+1 or None) != reference
    for (m,name), n in totals.items():
        group = scores[m]['all']
        value = group['errors'][name] if m=='first' else group[name]['errors']
        ensure(n==value, 'independent score')


def change(board, command):
    chars = list(board)
    if command != '0':
        chars[int(command[0])-1] = command[1]
    return ''.join(chars)


def audit_visits(rows, result):
    # Independent zero-based wiring. Groups ordered by open middle, cut middle, open last, cut last.
    specs = [(31,'0100','0010',0,0,2,2, (2,3,4,5)),
             (47,'1000','1010',1,1,3,3, (8,7,10,9)),
             (68,'0110','0100',0,2,3,3, (12,13,14,15)),
             (92,'1110','1011',1,3,2,2, (18,17,20,19))]
    for i, (seed, initial, relay, a, b, c, arrival, slots) in enumerate(specs):
        site = result['sites'][str(seed)]
        src = rows[5*i+1]
        ensure(src['read']==initial, 'initial')
        base = change(initial,src['act'])
        B = change(relay, str(b+1)+base[a])
        for j, name in enumerate(('open','cut')):
            middle, last = rows[slots[j]], rows[slots[j+2]]
            ensure(B==middle['read'], 'forward value')
            v = change(B, middle['act'])[b]
            without = change(relay, middle['act'])[b]
            actual_board = change(base, str(c+1)+v)
            alternate = change(base, str(c+1)+without)
            trial = site['fixed'][name]
            ensure(last['read'] == (base if j else actual_board), 'visitor read')
            for arm, expected in [('on',actual_board), ('off',base), ('forward_suppressed',alternate)]:
                ensure(trial[arm]['before']==expected, 'fixed return')
                ensure(trial[arm]['final']==change(expected,last['act']), 'fixed terminal')
            ensure(trial['first_origin']==(arrival if v!=without else None), 'origin time')
            ensure(site['actual'][name]['first']==(arrival if not j and base!=actual_board else None),
                   'edge time')
