"""Offline, read-only reconstruction and checks. Run with python3.14 -B verify.py."""
import sys
sys.dont_write_bytecode = True
import csv
import hashlib
from collections import Counter
from pathlib import Path
import audit_belt
import audit_gate
import certify
import depth
import draw
import growth
import hook
import moving
import punch


HERE = Path(__file__).resolve().parent
CHECKED = set()


def check(ok, detail):
    if not ok:
        raise AssertionError(detail)


def inventory():
    record = (HERE/'SHA256SUMS.txt').read_text(encoding='ascii').splitlines()
    names = set()
    for line in record:
        expected, name = line.split('  ')
        check(name == Path(name).name and name not in names, name)
        check(hashlib.sha256((HERE/name).read_bytes()).hexdigest() == expected, name)
        names.add(name)
    check(len(names) == 42, len(names))
    return names


def rebuild(sweep):
    tables = sweep()
    for name, header, rows in tables:
        filename = name+'.csv'
        check(filename not in CHECKED, filename)
        actual = hook.render(header, rows).encode('ascii')
        check(actual == (HERE/filename).read_bytes(), ('reconstruction', filename))
        CHECKED.add(filename)
    print('Matched', ', '.join(t[0] for t in tables), flush=True)


def data(name):
    with (HERE/(name+'.csv')).open(encoding='ascii') as f:
        yield from csv.DictReader(f)


def gates():
    rows = list(data('single'))
    columns = ['total', 'initial_perfect', 'learned', 'formed', 'blind_perfect',
               'improved_partial', 'unchanged_wrong', 'worse']
    check([sum(int(r[k]) for r in rows) for k in columns] ==
          [66174, 1002, 16868, 14594, 22, 29926, 18378, 0], 'shallow totals')
    strict = 0
    for n in range(3, 10):
        for r in data('hook'+str(n)):
            strict += r['tape'] not in 2*r['order']
            if r['formed'] == '1':
                check(r['replay_losses'] == '0' and int(r['reset_losses']) > 0, r)
            if r['blind_losses'] == '0':
                check(r['initial_errors'] == '0', r)
    check(strict == 58200, strict)
    sums = Counter()
    for r in data('capacity'):
        if r['rule'] != 'empty':
            check(r['perfect'] == '0', r)
            continue
        check(r['worse'] == '0', r)
        if int(r['cap']) == int(r['n'])-1:
            sums.update({k: int(r[k]) for k in ('perfect', 'learned', 'formed')})
        if r['n'] == '8' and r['cap'] == '4':
            check((r['gain'], r['lost']) == ('330', '416'), r)
    check(sums == Counter(perfect=64874, learned=63872, formed=57010), sums)
    check(audit_gate.audit() == (66174, 637798), 'slot audit')
    print('Absolute slots agree for 637798 capacity and control cases.', flush=True)


def windows():
    groups = list(data('windows'))
    for scope, forecast in [('all', (4070, 320, 956358, 23742)),
                            ('pair', (28666, 4330, 1200128, 78292))]:
        selected = [r for r in groups if r['scope'] == scope]
        columns = 'tapes', 'vulnerable', 'starts', 'wrong_forever'
        check(tuple(sum(int(r[k]) for r in selected) for k in columns) == forecast,
              scope)
    counts = Counter()
    for r in data('balanced'):
        word = r['tape']
        m = len(word)//2
        walk = [0]
        for bit in word:
            walk.append(walk[-1]+(1 if bit == '1' else -1))
        width = max(walk)-min(walk)
        bad = (m-width)*(m-1)
        check(walk[-1] == 0 and int(r['width']) == width and int(r['pairs']) == m*m
              and int(r['survive']) == bad, r)
        first = r['first_survivor']
        check(bool(first) == bool(bad), r)
        counts['balanced'] += 1
        if first:
            check(first.count('1') == m and hook.distance(word, first) == 2, r)
            trial = audit_gate.examine(2*m, int(word, 2), int(first, 2), 2*m-1, 'empty')
            check(trial[2] > 0 and trial[3] == -1, r)
            counts['witnesses'] += 1
    check(counts == Counter(balanced=4704, witnesses=4650), counts)
    print('2156486 paired traces. Verified the count formula and 4650 witnesses.',
          flush=True)


def belts():
    raw = Counter((r['rule'], r['status']) for r in data('growth'))
    check(raw == Counter({('copy', 'fit'): 74, ('copy', 'size'): 4018,
                          ('reverse', 'fit'): 20, ('reverse', 'size'): 4072,
                          ('flip', 'fit'): 40, ('flip', 'cycle'): 4052}), raw)
    for mode, expected in zip(punch.MODES, [(16356,24,0), (5978,1866,8536),
                                             (24,0,16356), (16356,24,0),
                                             (16356,24,0), (16380,0,0)], strict=True):
        counts = [0, 0, 0]
        for r in data('punch_'+mode):
            if r['status'] == 'fit':
                counts[0 if r['shortest'] == '1' else 1] += 1
                check(r['frozen'] == '0' and
                      (r['p'] == '1' or int(r['slip']) >= 2), r)
            else:
                check(r['status'] == 'size', r)
                counts[2] += 1
        check(tuple(counts) == expected, (mode, counts))
    base = list(data('punch_rear'))
    check(sum(r['p'] != '1' for r in base) == 16332, 'nonconstant')
    check(max(int(r['ticks']) for r in base) == 118 and
          max(int(r['misses']) for r in base) == 53, 'extremes')
    for side in ('left', 'right'):
        check(sum(a['misses'] != b['misses'] for a, b in
                  zip(base, data('punch_'+side), strict=True)) == 14120, side)
    cycles = Counter()
    for r in data('cycles'):
        if r['again_length']:
            p = int(r['p'])
            for col in ('tick', 'length'):
                a, b = int(r['first_'+col]), int(r['again_'+col])
                check(b > a and (b-a) % p == 0, r)
            if r['mode'] == 'front':
                check(int(r['again_length']) <= 64, r)
        cycles[r['mode'], bool(r['again_length'])] += 1
    check(cycles == Counter({('front',True):8536, ('reverse',True):14988,
                             ('reverse',False):1368}), cycles)
    changes = Counter()
    losses = Counter()
    disabled = Counter()
    for r in data('shifts'):
        i, p = int(r['step']), int(r['p'])
        changes[i] += 1
        losses[i] += int(r['misses'])
        disabled[i] += int(r['off_misses'])
        check(int(r['length']) == (i+1)*p and int(r['before']) == i*p and
              r['off_length'] == r['before'] and r['status'] == 'fit' and
              r['both_losses'] == r['still_losses'] == '0' and
              int(r['off_misses']) < int(r['misses']) and
              int(r['off_ticks']) < int(r['clean_from']), r)
    check(changes == Counter({i:1948 for i in range(1,5)}), changes)
    check([losses[i] for i in range(1,5)] == [110416,175430,241594,307384], losses)
    check([disabled[i] for i in range(1,5)] == [7904,15808,23712,31616], disabled)
    statuses = Counter()
    for r in data('long'):
        p = 2*int(r['interval'])
        check(int(r['p']) == p == int(r['length']), r)
        if r['status'] == 'size':
            check(p == 128 and int(r['times'].split()[-1])+p == 9725, r)
        statuses[r['status']] += 1
    check(statuses == Counter(fit=28, size=4), statuses)
    print('Independent launch calendars agree:', audit_belt.audit(), flush=True)


def main():
    if not __debug__:
        raise RuntimeError('Use normal Python with assertions enabled')
    files = inventory()
    print('Checksums verified. Reconstructing the data in memory.', flush=True)
    rebuild(hook.sweep)
    rebuild(depth.sweep)
    gates()
    rebuild(moving.sweep)
    windows()
    rebuild(growth.sweep)
    rebuild(punch.sweep)
    rebuild(certify.sweep)
    belts()
    check(CHECKED == {f for f in files if f.endswith('.csv')} and len(CHECKED) == 24,
          CHECKED)
    check((HERE/'belt.svg').read_bytes() == draw.diagram().encode('utf-8'), 'figure')
    check(inventory() == files, 'inventory')
    print('PASS: five stages, 24 CSV tables, one figure, independent checks.', flush=True)


if __name__ == '__main__':
    main()
