"""Verify the published second round from the repository root, offline, Python 3.14."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def run(script):
    result = subprocess.run([sys.executable, '-B', script], cwd=ROOT,
                            capture_output=True, text=True)
    if result.returncode:
        print(result.stdout, result.stderr, file=sys.stderr)
        raise RuntimeError(f'Failed: {script}')
    print('PASS', script, flush=True)


def verify():
    if not __debug__:
        raise RuntimeError('Use Python without -O')
    index = json.loads((HERE / 'summary.json').read_text())
    files = json.loads((HERE / 'files.json').read_text())
    full = index['edition'] == 'main'
    assert set(index['studies']) == {'07','08','09','10','11','E1','E2','E3'}
    selected = []
    for key, study in index['studies'].items():
        if key.startswith('E') and not full:
            continue
        d = ROOT / study['folder']
        hashes = files[key]
        for file, expected in hashes.items():
            actual = hashlib.sha256((d / file).read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError(f'Changed: {key}/{file}')
        facts = json.loads((d / 'summary.json').read_text())
        assert facts['status'] == 'complete'
        assert all(facts[k] == study[k] for k in ['planned','returned','sealed'])
        assert study['entry'] in hashes
        selected.append((d / study['entry']).relative_to(ROOT))
    for script in selected:
        run(script)
    for name in ['project', 'probes', 'review'] + (['evidence', 'coverage', 'recheck'] if full else []):
        run(f'wake/second/{name}.py')
    print('Verified', len(selected), 'study packages.', 'All engineering checks included.' if full
          else 'Engineering packages and related checks require main.')


if __name__ == '__main__':
    verify()
