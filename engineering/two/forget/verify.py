"""Recompute published tables, then audit with closed-form outputs."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import study

ROOT = Path(__file__).resolve().parent
PLAN = 'fe5e205195b7763478f9c82a2e702a40ef632bf88cce3048b2eacc7395dcc71e'
SELECTION = 'e59e375f6381ed749bf948c69e25f258bfd100ea3f802308c71fbf02af603a31'


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def audit(models):
    disagreements = 0
    examples = []
    for s in product(range(3), repeat=9):
        total = sum(s)
        expected = dict(tap=s[8]+s[5], dial=total, joint=total+sum(s[:7]),
                        switch=s[8]+s[7]+s[4])
        balanced = s.count(0) == s.count(1) == s.count(2)
        if balanced:
            disagreements += (expected['tap']-expected['switch']) % 3 != 0
        pairs = {}
        for device, value in expected.items():
            x, y = list(study.run(device, s))[-1]
            check(y == value % 3, (device, s))
            pairs[device] = (x, y)
            if device != 'switch':
                mask, table = models[device]['learned']
                check(table.get(study.key(x, mask)) == y, (device, s, mask))
        if s in ((0,0,0,1,1,2,1,2,2), (0,0,0,1,1,2,2,1,2)):
            examples.append(pairs)
    check(disagreements == 1120, disagreements)
    for device, lost, restored, labels in [('joint',8,10,[2,0]), ('switch',4,12,[2,1])]:
        rows = [p[device] for p in examples]
        check([y for x,y in rows] == labels, device)
        check(len({study.key(x,lost) for x,y in rows}) == 1, device)
        check(len({study.key(x,restored) for x,y in rows}) == 2, device)


def main():
    check(sha256((ROOT/'PLAN.md').read_bytes()).hexdigest() == PLAN, 'plan')
    data, models, seen = study.prepare()
    check(sha256(data.encode()).hexdigest() == SELECTION, 'selection')
    check(data.encode() == (ROOT/'selection.csv').read_bytes(), 'selection.csv')
    results = study.evaluate(models, seen)
    check(results.encode() == (ROOT/'results.csv').read_bytes(), 'results.csv')
    check([(m['learned'][0],len(m['learned'][1])) for m in models.values()]
          == [(4,9),(8,9),(10,27)], 'tables')
    audit(models)
    print('OK: plan, selection, results, 19683 sequences per device, collision pairs')


if __name__ == '__main__':
    main()
