"""Verify pinned branches in a full Git clone, without executing branch code."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def git(*args):
    return subprocess.check_output(['git', '-C', str(HERE), *args])


def check():
    manifest = json.loads((HERE / 'branches.json').read_text())
    assert set(manifest) == set('07 08 09 10 11 E1 E2 E3'.split())
    files_seen = 0
    plans = (HERE / 'INDEX.md').read_text()
    results = (HERE / 'RESULTS.md').read_text()
    for k, v in manifest.items():
        folder = v['dir']
        assert folder.endswith('/prairie/fourth')
        h = v['head']
        history = git('rev-list', '--reverse', v['base']+'..'+h).decode().splitlines()
        assert history == v['commits'] and len(history) == 3
        parent = v['base']
        for change, name, doc in zip(history, ['PLAN.md', 'PIVOT.md', 'REPORT.md'],
                                     [plans, plans, results], strict=True):
            assert git('show', '-s', '--format=%P', change).decode().strip() == parent
            paths = git('diff', '--name-only', parent, change).decode().splitlines()
            assert all(p.startswith(folder+'/') for p in paths)
            assert folder+'/'+name in paths
            assert change+'/'+folder+'/'+name in doc
            assert git('show', change+':'+folder+'/'+name) == git('show', h+':'+folder+'/'+name)
            parent = change
        files = git('ls-tree', '--full-tree', '-r', '--name-only', h+':'+folder).decode().splitlines()
        assert set(files) == set(v['files']) and 'verify.py' in files
        for name in files:
            raw = git('show', h+':'+folder+'/'+name)
            assert hashlib.sha256(raw).hexdigest() == v['files'][name], (k, name)
        files_seen += len(files)
        print(k, h[:10], len(files), 'files checked')
    print(len(manifest), 'branches;', files_seen, 'files')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    check()
