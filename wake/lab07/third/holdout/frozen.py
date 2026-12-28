"""Frozen holdout design. Standalone reconstruction plus source checks in the full tree."""
from pathlib import Path
from random import Random
from itertools import accumulate, product
import json
import hashlib

HERE = Path(__file__).resolve().parent
SOURCE = {'T': 5, 'C': 7}
OLD = {'T': [1]*8+[-1]*2, 'C': [1]*7+[-1]*2}
EXPECTED = {
    9: {'T': '+++++++-', 'C': '+++++++--'},
    10: {'T': '++++++++--', 'C': '+++++++--'},
    11: {'T': '++++++++--', 'C': '++++++++---'},
}
DROP = {'T': '+++++++-', 'C': '++++++-'}
ORDER = list(product((9, 10, 11), (1, 2), 'TC'))
Random('307-holdout').shuffle(ORDER)
rng = Random(307)
BASE = [30-3*abs(x-5)+rng.randint(-1, 1) for x in range(12)]
FROZEN = {
    'batch05-07.jsonl': 'ad4e1824c0374848adc67ba67d15fc6f49c05b8b86b37ae6f10854dfda43a2c8',
    'return_rule.py': '619cda5cfed2a7bf9240fdbef59a26541a3c688f809b47831afd0bdfd97e1d67',
    'return_rule.json': 'c1a92a31d25d3842bd6981515389394f6ddd909fa989b96f2f0e8a33a92b1a40',
    'field.py': '16c115d131e657942a076d570c3a428c19955553a422079ea83e7bafdd468542',
    'independent.py': '3afa6e8476786abb7909524f083c437a554aa12cdd3594c8427d9c106b5030f6',
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def scores(arm, path):
    landings = [0] + list(accumulate(path))
    old = list(accumulate(OLD[arm]))
    return [BASE[abs(x)]+10*min(3, old.count(x))+min(3, landings[1:t+1].count(x))
            for t, x in enumerate(landings)]


def encode(p):
    require(all(type(x) is int and x in (-1, 1) for x in p), 'unit steps')
    return ''.join('+' if x > 0 else '-' for x in p)


def decode(s):
    require(set(s) <= set('+-'), 'physical code')
    return [1 if x == '+' else -1 for x in s]


def predict(arm, budget, drop):
    # Independent form of the two registered rules. No visit data are used.
    for x in range(budget+1):
        ys = scores(arm, [1]*x)
        if drop:
            if x and ys[-1] < ys[-2]:
                return '+'*x+'-'
        else:
            g = max(range(x+1), key=lambda i: (ys[i], i))
            if 2*(x+1)-g > budget:
                return '+'*x+'-'*(x-g)
    return '+'*budget


def fork(a, b):
    for j, (u, v) in enumerate(zip(a+'S', b+'S'), 1):
        if u != v:
            return dict(decision=j, kind='stop' if 'S' in (u, v) else 'opposite',
                        actions=u+v)
    return dict(decision=None, kind='same', actions=None)


def check_frozen():
    require(ORDER == [(9, 2, 'C'), (9, 1, 'T'), (10, 2, 'T'), (11, 2, 'C'),
                      (9, 1, 'C'), (9, 2, 'T'), (10, 1, 'T'), (10, 2, 'C'),
                      (11, 1, 'C'), (11, 2, 'T'), (10, 1, 'C'), (11, 1, 'T')], 'shuffle')
    require(BASE[:11] == [16, 19, 21, 25, 27, 31, 27, 24, 21, 17, 16], 'terrain')
    for n in EXPECTED:
        for arm in 'TC':
            for drop, code in [(False, EXPECTED[n][arm]), (True, DROP[arm])]:
                require(predict(arm, n, drop) == code, 'forecast')
                require(scores(arm, decode(code))[-1] == (49 if arm == 'T' else 53), 'yield')
        require(fork(EXPECTED[n]['T'], EXPECTED[n]['C']) == dict(
            decision=8 if n == 10 else n, kind='opposite' if n == 10 else 'stop',
            actions='+-' if n == 10 else 'S-'), 'paired prediction')
    parent = HERE.parent
    # Generic filenames alone do not identify the parent study in a loose copy.
    markers = ('return_rule.py', 'return_rule.json', 'batch05-07.jsonl')
    if not any((parent/name).exists() for name in markers):
        return 'standalone reconstruction'
    for name, digest in FROZEN.items():
        require(hashlib.sha256((parent/name).read_bytes()).hexdigest() == digest, name)
    source = {v['slot']: v for v in map(json.loads, (parent/'batch05-07.jsonl').read_text().splitlines())}
    for arm, i in SOURCE.items():
        require(source[i]['path'] == OLD[arm] and source[i]['sealed'], 'parent path')
    pairs = json.loads((parent/'return_rule.json').read_text())['pairs']
    forecast = {r['budget']: r for r in pairs if r['seed'] == 307}
    for n in EXPECTED:
        for arm in 'TC':
            require(encode(forecast[n][arm]['path']) == EXPECTED[n][arm], 'old forecast')
    return 'original files and reconstruction'


if __name__ == '__main__':
    print(check_frozen(), ORDER, BASE)
