"""Read-only offline audit. Use python3.14 -B verify.py in this directory."""
import sys
sys.dont_write_bytecode = True

import hashlib
import os
from collections import Counter
from csv import DictReader
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot():
    return {
        p.name: (digest(p), p.stat().st_mtime_ns, p.stat().st_mode)
        for p in Path.cwd().iterdir() if p.is_file() and not p.name.startswith('.')
    }


def inventory():
    manifest = Path('SHA256SUMS.txt')
    pairs = [line.split('  ', 1) for line in manifest.read_text().splitlines()]
    hashes = {name: value for value, name in pairs}
    assert len(hashes) == len(pairs)
    state = snapshot()
    assert hashes.keys() | {manifest.name} == state.keys(), 'unexpected or missing files'
    for name, value in hashes.items():
        assert state[name][0] == value, name
    return state


def rows(name):
    with Path(name+'.csv').open() as f:
        yield from DictReader(f)


def totals():
    # Cross-read the descriptive claims against the tables.
    a = list(rows('once'))
    assert len(a) == 12320
    gains = [r for r in a if r['outcome'] == 'both' and r['plain_outcome'] != 'both']
    assert len(gains) == 254 and all(r['touch'] == '0' for r in gains)
    assert sum(r['outcome'] == 'both' for r in a) == 1134
    assert sum(r['plain_outcome'] == 'both' for r in a) == 880
    assert sum(r['plain_outcome'] == 'site' and r['outcome'] == 'neither' for r in a) == 1632
    assert max(int(r['exact_per_group']) for r in rows('limit')) == 2

    for file, size in [('twin',6160),('short0',24224),('short1',24224)]:
        selected = [r['outcome'] for r in rows(file)
                    if r['q'] == '2' and int(r['d']) < 2*len(r['x'])]
        assert Counter(selected) == {'both':size}
    for group, size, missed, longest in [('twin',12320,2010,108),('equal',24096,5702,48)]:
        data = list(rows('grow_'+group))
        assert len(data) == size
        assert sum(x['slip_outcome'] != 'both' for x in data) == missed
        assert all(x['free_outcome'] == x['joint_outcome'] == 'both' for x in data)
        assert max(int(x['replace_wait']) for x in data) == longest
    assert all(x['first_loss'] == x['cannot_return'] == '1' for x in rows('cuts'))

    b = list(rows('wheel_sync'))
    assert sum(r['outcome'] == 'both' for r in b) == 9393
    assert sum(r['outcome'] != 'both' and r['plain_outcome'] == 'both' for r in b) == 450
    assert sum(r['outcome'] == 'both' and r['plain_outcome'] != 'both' for r in b) == 6853
    assert sum(r['visible'] == '-1' for r in b) == 48
    assert sum(r['replace_wait'] == '-1' for r in b) == 8

    counts = Counter()
    for r in rows('shift'):
        n = int(r['count'])
        if r['outcome'] in ('site','both'):
            assert r['relation'] == '1'
            counts[r['group'],'site'] += n
        if r['outcome'] == 'both':
            counts[r['group'],'both'] += n
        if r['group'] == 'angle':
            assert (r['outcome'] == 'both') == (r['offset'] == '0')
            if r['plain'] in ('site','both'):
                counts['before','site'] += n
            if r['plain'] == 'both':
                counts['before','both'] += n
    assert counts == {('angle','site'):786432, ('angle','both'):98304,
                      ('before','site'):262144, ('before','both'):32768,
                      ('speed','site'):69154, ('speed','both'):9120}
    groups = list(rows('classes'))
    assert len(groups) == 6144
    assert sum(int(x['optimal']) for x in groups) == 458986
    assert sum(int(x['singleton']) for x in groups) == 241110
    assert max(int(x['largest']) for x in groups) == 7
    assert all(x['optimal'] == x['classes'] and x['cut'] == '0' for x in groups)

    for file, lost in [('positive',22154),('negative',6996)]:
        drift = list(rows(file))
        assert len(drift) == 49152
        assert sum(x['port'] == x['fast'] for x in drift) == lost
        assert all(x['port'] in (x['fast'],x['j']) for x in drift)
        if file == 'positive':
            fooled = [x for x in drift if x['fast'] == '0' and x['c'] == '6']
            assert len(fooled) == 2048
            assert all(x['entry'] == x['port'] == x['length'] == '0' for x in fooled)


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions for verification.')
    os.chdir(Path(__file__).resolve().parent)
    before = inventory()
    print('inventory',len(before),'files',flush=True)
    import once, ring, grow, wheel, offsets, figures, audit
    rebuilt = set()
    for program in (once,ring,grow,wheel,offsets,figures):
        contents = program.build()
        for name, value in contents.items():
            assert name not in rebuilt and Path(name).read_bytes() == value, name
            rebuilt.add(name)
        print('recreated',program.__name__,len(contents),flush=True)
    assert rebuilt == {f for f in before if f.endswith(('.csv','.svg'))}
    assert len(rebuilt) == 34
    totals()
    audit.check()
    assert before == snapshot()
    print('PASS | 32 tables and 2 figures | independent calculation | files unchanged')


if __name__ == '__main__':
    main()
