"""Paired read-only follow-up with the frozen E2 generator and checker."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import sys

SEEDS = (1701, 1709, 1721, 1723)
HERE = Path(__file__).resolve().parent


def sample(folder):
    digests = {'audit.py': 'c2df48370e60167f4daef5c019ad17c104a09bab4342dc0097bd0c8243fa0db2',
               'scenes.py': 'd922c96e72883f2dbbfc6a2b640e37d1923d8cf3a0101aef4f6810668ed46362',
               'trial.py': '214ddc0092d67bc1aefd7d7e4c3dcf2644a2ffae078c6f2e683966e515d8576e'}
    for name, digest in digests.items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest
    sys.path.insert(0, str(folder))
    import scenes
    import trial
    assert Path(scenes.__file__).resolve() == folder / 'scenes.py'
    assert Path(trial.__file__).resolve() == folder / 'trial.py'
    rows = []
    with TemporaryDirectory() as tmp, trial.checker(tmp) as child:
        for seed in SEEDS:
            for number, scene in enumerate(scenes.holdout(seed), 1):
                # Both first-read comparisons run once per case. No escalation or retries.
                b, a = [trial.observe(child, scenes.wire(seed, scene, method, 0))
                        for method in ('bound', 'a_bound')]
                stopped = b in ('unknown:permission', 'unknown:revoked')
                assert not stopped or a == b
                ask = b.startswith('unknown:') and not stopped
                agree = a if a == b else 'unknown:disagree'
                results = dict(B=b, A=a, fallback=a if ask else b, agreement=agree)
                query, facts = scenes.commits(seed, scene.action)
                hits = [r[2] for r in facts if r[1] == query[1]]
                rows.append(dict(seed=seed, item=number, upstream=scene.upstream,
                                 valid=hits == [query[2]], hits=hits, expected=query[2],
                                 extra=ask, allowed=not stopped,
                                 outcomes=results))
        assert not list(Path(tmp).iterdir())
    assert len(rows) == 96 and sum(r['valid'] for r in rows) == 24
    return rows


def summarize(rows):
    tables = {}
    for group, selection in [('total', rows),
                             ('upstream', [r for r in rows if r['upstream']]),
                             ('other', [r for r in rows if not r['upstream']])]:
        table = {}
        for policy in ('B', 'A', 'fallback', 'agreement'):
            c = Counter()
            for r in selection:
                outcome = r['outcomes'][policy].split(':')[0]
                c['valid' if r['valid'] else 'invalid'] += 1
                c['false_use'] += not r['valid'] and outcome == 'use'
                c['false_stop'] += r['valid'] and outcome != 'use'
                c['false_deny'] += r['valid'] and outcome == 'deny'
                # Post-hoc: correct refusal can still cite the wrong cause.
                actual = ('zero' if not r['hits'] else 'repeat' if len(r['hits']) > 1
                          else 'once' if r['valid'] else 'mismatch')
                c['wrong_reason_on_invalid'] += (outcome == 'deny' and not r['valid']
                                                 and r['outcomes'][policy] != 'deny:' + actual)
                c['unknown'] += outcome == 'unknown'
                c['extra_checks'] += int((policy == 'fallback' and r['extra']) or
                                         (policy == 'agreement' and r['allowed']))
            table[policy] = dict(c)
        tables[group] = table
    return tables


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python without -O')
    folder = (Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / 'shadow/second').resolve()
    rows = sample(folder)
    assert rows == sample(folder)
    results = dict(tables=summarize(rows), rows=rows)
    ref = HERE / 'recheck.json'
    if ref.exists():
        assert results == json.loads(ref.read_text())
    print(json.dumps(results, sort_keys=True, indent=1))
