"""Offline comparison of the eight pinned Git directories. No code execution from them."""
import hashlib
import json
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent


def git(*args):
    return subprocess.check_output(['git', '-C', str(here), *args])


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check():
    data = json.loads((here / 'branches.json').read_text())
    require(set(data) == set('07 08 09 10 11 E1 E2 E3'.split()), 'scope')
    for key, item in data.items():
        end = item['head']
        plan = item['commits'][0]
        folder = item['dir']
        history = git('rev-list', '--reverse', item['base']+'..'+end).decode().splitlines()
        require(history == item['commits'], key+' commits')
        git('merge-base', '--is-ancestor', item['base'], end)
        files = git('ls-tree', '--full-tree', '-r', '--name-only', end+':'+folder).decode().splitlines()
        require(set(files) == set(item['files']), key+' inventory')
        require({'PLAN.md', 'REPORT.md', 'verify.py'} <= set(files), key+' reports')
        for name in files:
            raw = git('show', end+':'+folder+'/'+name)
            require(hashlib.sha256(raw).hexdigest() == item['files'][name], key+' '+name)
            if name == 'PLAN.md':
                require(raw == git('show', plan+':'+folder+'/'+name), key+' plan')
        print(key, len(files), 'files OK')


def timing():
    """Post-hoc phase comparison, using the frozen final instructions only."""
    import csv
    data = json.loads((here / 'branches.json').read_text())['10']
    raw = git('show', data['head']+':'+data['dir']+'/snapshots.csv')
    counts = {'copy': [], 'reset': []}
    for row in csv.DictReader(raw.decode().splitlines()):
        if row['t'] != '4096':
            continue
        patterns = []
        for code in row['ring'].split():
            state = int(code[4])
            seq = ''
            for _ in range(8):
                state, bit = divmod(int(code[state]), 2)
                seq += str(bit)
            patterns.append(seq)
        require(len(patterns) == 64, 'ring size')
        aligned = patterns.count('10101010')
        counts[row['arm']].append((aligned, aligned + patterns.count('01010101')))
    for arm, expected in [('copy', (20, 20)), ('reset', (3, 21))]:
        require(len(counts[arm]) == 24, 'rings')
        result = tuple(sum(x >= 32 for x in col) for col in zip(*counts[arm]))
        require(result == expected, arm)
        print(arm, result)


if __name__ == '__main__':
    check()
    timing()
