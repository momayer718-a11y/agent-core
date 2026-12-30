"""独立穷举相容世界及动作，再与解析实现和静态报告比对。"""
import sys
from pathlib import Path
from hashlib import sha256
from collections import defaultdict, Counter

sys.dont_write_bytecode = True
import silence

base = Path(__file__).resolve().parent
assert sha256((base / 'PLAN.md').read_bytes()).hexdigest() == 'dfd127dbf40a05fb8ea9c32901d66b4044d52ef11815a993bd799c799df9a559'


def history(duration, t, mode):
    events = tuple(i for i in range(1, t + 1) if i == duration)
    return [(), bool(events), events][mode]


def schedule(t, d, mode, linked):
    if mode == 3:
        # First decision with access to the record is at 4.
        t, mode = 4, 2
    if mode == 4:
        return t
    possible = [b for a in range(1, 7) for b in range(1, 7)
                if (not linked or a == b) and
                history(a, t, mode) == history(d, t, mode)]
    assert possible
    return next(start for start in range(t, 5)
                if all(start + b >= 5 for b in possible))


expected = []
stats = defaultdict(lambda: [0] * 5)
names = '无观察 当下一位 当下完整 到四完整 总是立即 假定共用一位 假定共用完整'.split()
for linked, label in [(True, '共用'), (False, '解绑')]:
    for d in range(1, 7):
        for e in ([d] if linked else range(1, 7)):
            for t in range(1, 5):
                for i in range(5 if linked else 7):
                    s = schedule(t, d, [0, 1, 2, 3, 4, 1, 2][i], linked or i >= 5)
                    end = s + e
                    scores = [int(t == s), int(s != 4), 4 + e - end if end >= 5 else 0,
                              int(end <= 4)]
                    expected.append((linked, t, d, e, names[i], s, *scores))
                    for sub in (False, True):
                        if sub and (t == 4 or d <= t):
                            continue
                        counts = stats[label, names[i], sub]
                        for j, n in enumerate([1] + scores):
                            counts[j] += n

assert len(expected) == 1128 and Counter(expected) == Counter(silence.rows())
reported = {}
for line in (base / 'REPORT.md').read_text(encoding='utf8').splitlines():
    if line.startswith(('| 共用 |', '| 解绑 |')):
        label, name, *cells = map(str.strip, line.strip('|').split('|'))
        assert len(cells) == 2
        for sub, cell in zip((False, True), cells):
            key = label, name, sub
            assert key not in reported
            reported[key] = list(map(int, cell.split('/')))
assert reported == stats
print('OK')
