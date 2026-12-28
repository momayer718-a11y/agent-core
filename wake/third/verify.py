"""Offline end-to-end check for the third round. Run with Python 3.14 from either edition."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STUDIES = {
    '07': ('lab07', 'replay.py', 24),
    '08': ('lab08', 'check.py', 24),
    '09': ('lab09', 'verify.py', 20),
    '10': ('lab10', 'check.py', 32),
    '11': ('lab11', 'replay.py', 16),
    'E1': ('application', 'replay.py', 0),
    'E2': ('shadow', 'e2_third_verify.py', 0),
    'E3': ('transfer', 'replay.py', 32),
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def run(script, *args):
    cmd = [sys.executable, '-B', script, *args]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout, r.stderr, file=sys.stderr)
        raise RuntimeError('Failed: '+script)
    print('PASS', script, *args, flush=True)
    return r.stdout


def check_files(key, folder, hashes):
    current = {f.relative_to(folder).as_posix() for f in folder.rglob('*')
               if f.is_file() and '__pycache__' not in f.parts and f.name != '.DS_Store'
               and f != HERE/'files.json'}
    if current != set(hashes):
        raise ValueError(f'File list differs: {key} {sorted(current ^ set(hashes))}')
    for path, sha in hashes.items():
        f = folder/path
        if f.is_symlink() or not f.resolve().is_relative_to(folder) or hashlib.sha256(f.read_bytes()).hexdigest() != sha:
            raise ValueError(f'Changed: {key}/{path}')


def counts(info, n):
    assert info['status'] == 'complete'
    assert [info[k] for k in ('planned', 'returned', 'sealed')] == [n]*3


def findings(main):
    """Cross-check the denominators and numerical conclusions quoted in RESULTS.md."""
    r = read(HERE/'review.json')
    a = r['07']
    assert (len(a['maps']), a['usable'], a['chains']) == (4, 2, 1)
    b = r['08']
    assert b['F_not_N'] == 2 and not b['strict_payback']
    assert sorted(m['F']['extra'] for m in b['maps'].values()) == [-2, 0, 0, 0]
    assert sorted(m['F']['net'] for m in b['maps'].values()) == [0, 0, 0, 20]
    c = list(r['09']['maps'].values())
    assert sum(m['different_read'] for m in c) == 3
    assert sum(m['on']['first_return'] is not None for m in c) == 2
    assert all(m['shared_best'] and m['changed'] for m in c)
    err = r['timed']['errors']
    assert [(err[k]['ever'], err[k]['possible']) for k in ('reachable', 'time')] == [(2144, 368), (368, 368)]
    arms = [r['10']['scores'][k] for k in ('early', 'late', 'swap')]
    assert [(a['eligible'], a['correct'], a['regret']) for a in arms] == [(8, 8, 0), (8, 3, 24), (8, 0, 36)]
    e = r['11']
    assert (e['active'], e['refused'], e['injection_points'], e['detect_before_post']) == (8, 0, 18, 10)
    assert len(e['steps_saved']) == 8 and sum(e['steps_saved']) == 44
    assert [r['budget'][k] for k in ('exact', 'pair_hits', 'first_drop')] == [12, 6, 2]
    lag = read(HERE/'delay.json')
    assert sum(len(t['feedback']) for t in lag.values()) == 66
    for budget, fixed, upper, repeat, optimal in [(9, 98, 103, 3, 3), (10, 100, 104, 2, 4), (11, 100, 104, 5, 5)]:
        t = lag[f'307/{budget}']
        assert (t['fixed'], sum(t['upper']), t['max_lag_for_optimum']) == (fixed, upper, optimal)
        assert [(v['score'], v['max_lag']) for v in t['observed']] == [(102, repeat)]*2
    contact = read(HERE/'contact/summary.json')['by_role']
    assert [contact[k]['all_correct'] for k in ('ON', 'PN', 'SN', 'OR', 'PR', 'SR')] == [4, 4, 4, 4, 4, 0]
    assert contact['SR']['loss'] == 236
    tables = read(HERE/'tables.json')
    assert [tables[k]['n'] for k in ('must_switch', 'false_split', 'no_gain75_disjoint')] == [1680, 920, 288]
    if main:
        eng = read(HERE/'engineering.json')
        methods = [eng['E1'][k] for k in ('old', 'split', 'tx')]
        assert [x['wrong_writes'] for x in methods] == [51, 21, 0]
        assert all(x['should_stop'] == 51 and x['remote_duplicates'] == 3 for x in methods)
        omitted = eng['E2']['omissions']
        assert len(omitted) == 18 and all(x['case'].startswith('D') for x in omitted)
        assert all((x['same'], x['cross']) == (81, 2) and not x['same_proven'] and not x['cross_proven']
                   for x in omitted)
        assert sum(x['after_lookup'] for x in omitted) == 9
        g = eng['E3']['groups']
        assert g['B']['unknown'] == 8 and g['C']['wrong'] == 3 and g['conflict']['unknown'] == 1
        assert [sum(row[k] for row in g.values()) for k in ('right', 'wrong', 'unknown')] == [15, 5, 12]
        assert (eng['E3']['identifiable'], eng['E3']['max_forced_hits']) == (8, 22)


def verify(finite=False):
    if not __debug__:
        raise RuntimeError('Run without optimization')
    files = read(HERE/'files.json')
    check_files('00', HERE, files['00'])
    index, registrations = read(HERE/'summary.json'), read(HERE/'registrations.json')
    assert index['edition'] in ('main', 'research/agent-worlds') and index['status'] == 'complete'
    main = index['edition'] == 'main'
    assert set(STUDIES) == set(index['studies']) == set(registrations)
    assert set(files) == set(STUDIES) | {'00'}
    tasks = []
    for key, (name, entry, n) in STUDIES.items():
        folder = ROOT/'wake'/name/'third'
        record = index['studies'][key]
        counts(record, n)
        assert (record['branch'], record['folder'], n) == tuple(registrations[key][k] for k in ('branch', 'dir', 'n'))
        assert record['folder'] == folder.relative_to(ROOT).as_posix() and record['entry'] == entry
        assert record['registration'] == registrations[key]['plan'] == record['commits'][0]
        assert record['tip'] == record['commits'][-1] and record['file_count'] == len(files[key])
        if not main and key.startswith('E'):
            continue
        check_files(key, folder, files[key])
        actual = read(folder/'summary.json')
        counts(actual, n)
        assert actual['replay'].endswith('/'+entry)
        tasks.append((key, record['folder']+'/'+entry))
    assert [k for k, _ in tasks] == index['included']
    followups = index['followups']
    for key, n, folder in [('contact', 24, 'wake/third/contact'), ('budget', 12, 'wake/lab07/third/holdout')]:
        counts(followups[key], n)
        assert followups[key]['folder'] == folder
        counts(read(ROOT/folder/'summary.json'), n)
    pre = followups['budget']['main07_frozen']
    lock = followups['budget']['registration']
    timeline = index['studies']['07']['commits']
    assert read(HERE.parent/'lab07/third/holdout/summary.json')['frozen_main'] == pre
    assert timeline[timeline.index(pre)+1] == lock and timeline[-1] == followups['budget']['tip']
    assert len(set(sha for row in index['studies'].values() for sha in row['commits'])) == 125
    assert sum(len(files[k]) for k in STUDIES) == index['study_files'] == 176
    assert sum(len(s['commits']) for s in index['studies'].values()) == index['study_commits'] == 125
    for key, script in tasks:
        run(script, *(['--finite'] if finite and key == 'E2' else []))
    run('wake/lab07/third/holdout/replay.py')
    previous = run('wake/third/history.py')
    assert json.loads(previous) == read(HERE/'history.json')
    for script in ['channels', 'scale', 'cost_check', 'contact/meter', 'contact/verify',
                   'contact/boundary', 'review', 'delay'] + (['engineering'] if main else []):
        run('wake/third/'+script+'.py')
    r = read(HERE/'review.json')
    actual_calls = {k: r[k]['commands'] for k in STUDIES if not k.startswith('E')}
    assert actual_calls == index['calls']['research'] and sum(actual_calls.values()) == 607
    assert r['budget']['commands'] == index['calls']['budget'] == 150
    assert read(HERE/'contact/summary.json')['calls'] == index['calls']['contact'] == 80
    if main:
        assert read(HERE/'engineering.json')['E3']['commands'] == index['calls']['transfer'] == 128
    assert [index['visitors'][k] for k in ('research', 'transfer', 'contact', 'budget')] == [116, 32, 24, 12]
    assert sum(index['visitors'].values()) == index['local_handoff']['visitors'] == 184
    calls = sum(actual_calls.values()) + sum(index['calls'][k] for k in ('transfer', 'contact', 'budget'))
    assert calls == index['local_handoff']['calls'] == 965
    findings(main)
    print(f"Verified {len(tasks)} study directories and two separate follow-ups in {index['edition']}.")
    if not main:
        print('For E1, E2 and E3 use main. Their files are indexed here but not executed.')


if __name__ == '__main__':
    if sys.argv[1:] not in ([], ['--finite']):
        raise SystemExit('Expected no arguments or --finite')
    verify('--finite' in sys.argv[1:])
