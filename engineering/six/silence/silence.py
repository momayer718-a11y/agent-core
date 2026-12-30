"""按解析下界计算。每行末四项为立即、提前、成功节省、失败。"""
from itertools import product

POLICIES = ('无观察', '当下一位', '当下完整', '到四完整', '总是立即', '假定共用一位', '假定共用完整')


def observe(t, d, full):
    if d > t:
        return None
    return d if full else True


def choose(t, obs, policy, shared):
    if policy in ('无观察', '到四完整'):
        return 4
    if policy == '总是立即':
        return t
    if not shared and not policy.startswith('假定'):
        return 4
    lower = t + 1 if obs is None else int(obs)
    return max(t, 5 - lower)


def rows():
    for shared in (True, False):
        for t, d, e in product(range(1, 5), range(1, 7), range(1, 7)):
            if shared and d != e:
                continue
            for p in POLICIES[:5] if shared else POLICIES:
                when = 4 if p == '到四完整' else t
                obs = None if p in ('无观察', '总是立即') else observe(when, d, p.endswith('完整'))
                s = choose(t, obs, p, shared)
                fail = s + e < 5
                yield (shared, t, d, e, p, s, int(s == t), int(s < 4),
                       0 if fail else 4 - s, int(fail))


def table():
    groups = {}
    for shared, t, d, e, p, s, *scores in rows():
        key = ('共用' if shared else '解绑', p)
        totals = groups.setdefault(key, [0] * 10)
        for i in ([0, 5] if d > t and t < 4 else [0]):
            for j, x in enumerate([1] + scores):
                totals[i + j] += x
    for (group, p), a in groups.items():
        print('|', group, '|', p, '|', ' / '.join(map(str, a[:5])), '|',
              ' / '.join(map(str, a[5:])), '|')


if __name__ == '__main__':
    table()
