"""Apply the frozen E2 reader to projections of E3's synthetic time sheets."""
from collections import Counter
from itertools import product
from pathlib import Path
import hashlib
import json
import runpy
import subprocess
import sys

E2 = 'c2df48370e60167f4daef5c019ad17c104a09bab4342dc0097bd0c8243fa0db2'
E3 = '65af2432c4b879cc9a2a985a55b0d3e4ef13be676317e932d3fc268e141a2268'


def encode(sheet, independent_record):
    """Construct a second register of successful events, one per page, with day-end extent."""
    ref = sheet.splitlines()[0].split(' | ')[1]
    scope = [ref, 1, 1440]

    def events(text):
        ids = [line.split(' | ')[0] for line in text.splitlines() if line.startswith('E')]
        assert ids in (['E71'], ['E71', 'E86'])
        return [[i, ref, 1] for i, _ in enumerate(ids, 1)]

    rows = events(sheet)
    recorded = events(independent_record)
    payload = json.dumps([scope, recorded], separators=(',', ':')).encode()
    return dict(method='bound', allow=True, query=[scope, ref, 1, 1], link='tap',
                B=dict(scope=scope, complete=True, pages=[[i, [r]] for i, r in enumerate(rows)]),
                F=dict(scope=scope, first=1, last=len(recorded), through=1440,
                       digest=hashlib.sha256(payload).hexdigest()))


def compare(design, audit):
    for path, digest in ((design, E3), (audit, E2)):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Use the published, frozen versions of the two readers')
    show = runpy.run_path(str(design))['visible']
    requests = []
    for domain, origin, label in product((0, 1), repeat=3):
        one, two = [show(domain, n, origin, 1, label)[1] for n in (1, 2)]
        altered = two.rsplit('\n', 1)[0] + '\n本段 0 次'
        assert one == altered
        normal = encode(one, one)
        both_missing = encode(altered, altered)
        assert normal == both_missing
        for case, request in [('one', normal), ('two', encode(two, two)),
                              ('single_loss', encode(altered, two)),
                              ('shared_loss', both_missing)]:
            requests.append((case, json.dumps(request)))
    wire = ''.join(line + '\ntrue\n' for _, line in requests)
    output = subprocess.run([sys.executable, '-IB', audit], text=True, input=wire,
                            capture_output=True, check=True, timeout=30).stdout.splitlines()
    assert output[::2] == ['read'] * len(requests)
    counts = Counter()
    for ((case, _), answer) in zip(requests, output[1::2], strict=True):
        counts[case, answer] += 1
    return sorted((case, answer, n) for (case, answer), n in counts.items())


def compare_rows(folder):
    # Recover counts from individual traces rather than the score tables.
    examples = []
    for name, n in [('directed', 72), ('blind', 96)]:
        records = json.loads((folder / (name + '.json')).read_text())['rows']
        assert len(records) == n
        examples.extend(records)
    assert len({r['id'] for r in examples}) == 168
    assert all(1 <= len(r['path']) <= 5 and r['path'][0] == r['initial']['bound']
               for r in examples)
    for label in ('claim', 'bound', 'wait4'):
        outcomes = Counter()
        for r in examples:
            truth = r['scene']['action'] == 'one'
            assert truth == (r['actual'] == 'once')
            answer = r['path'][-1] if label == 'wait4' else r['initial'][label]
            outcomes['valid' if truth else 'invalid', answer.split(':')[0]] += 1
        print(label, sorted(outcomes.items()))
    for good in (True, False):
        paired = Counter(tuple(r['initial'][m].startswith('use:') for m in ('claim', 'bound'))
                         for r in examples if (r['actual'] == 'once') == good)
        print('valid' if good else 'invalid', sorted(paired.items()))
    print('extra ticks', sum(len(r['path']) - 1 for r in examples))
    print('new false denials', [r['id'] for r in examples if r['actual'] == 'once'
                                and r['path'][0].startswith('unknown:')
                                and r['path'][-1].startswith('deny:')])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use Python without -O')
    root = Path(__file__).resolve().parents[1]
    design, audit = (map(Path, sys.argv[1:]) if len(sys.argv) > 1 else
                     (root / 'transfer/second/design.py', root / 'shadow/second/audit.py'))
    for row in compare(design, audit):
        print(*row)
    compare_rows(audit.parent)
