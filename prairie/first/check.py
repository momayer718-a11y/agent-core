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
        files = git('ls-tree', '--full-tree', '--name-only', end+':'+folder).decode().splitlines()
        require(set(files) == set(item['files']), key+' inventory')
        require({'PLAN.md', 'REPORT.md'} <= set(files), key+' reports')
        for name in files:
            raw = git('show', end+':'+folder+'/'+name)
            require(hashlib.sha256(raw).hexdigest() == item['files'][name], key+' '+name)
            if name == 'PLAN.md':
                require(raw == git('show', plan+':'+folder+'/'+name), key+' plan')
        print(key, len(files), 'files OK')


if __name__ == '__main__':
    check()
