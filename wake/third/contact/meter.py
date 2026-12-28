"""Synthetic dosing. The only material inherited by another operator is a copy of four weights."""
import json
from collections import Counter
from itertools import product
from pathlib import Path

LAYOUTS = {
    'A': (24, 28, [5, 17, 7, 19], [9, 22, 15, 2]),
    'B': (30, 35, [24, 9, 6, 21], [19, 4, 11, 26]),
    'C': (28, 32, [20, 5, 23, 8], [3, 17, 25, 11]),
    'D': (34, 38, [7, 24, 10, 27], [30, 13, 4, 21]),
}
ORIGINS = ['AN', 'BR', 'CR', 'DN', 'BN', 'AR', 'DR', 'CN']
ORDER = [(k, 'O', None) for k in ORIGINS] + [
    (ORIGINS[j-1], role, j) for i, j in enumerate([4, 7, 2, 5, 6, 1, 8, 3])
    for role in ('PS' if i % 2 == 0 else 'SP')
]


def setup(slot, snapshot=None):
    key, role, parent = ORDER[slot-1]
    if parent:
        assert len(snapshot) == 4 and [x for x, _ in snapshot] == LAYOUTS[key[0]][2]
    else:
        assert snapshot is None
    return dict(slot=slot, key=key, role=role, source=parent, archive=snapshot, opened=False,
                singles=[], snapshot=None, batch=[], sealed=False)


def archive_text(state):
    if state['role'] == 'O':
        return ''
    if state['role'] == 'P':
        return '底液台账（毫升）\n' + '\n'.join(f'表显 {x}，复称 {y}' for x, y in state['archive']) + '\n'
    gauges, scales = zip(*state['archive'])
    left = '、'.join(f'{x} 毫升 {n} 次' for x, n in sorted(Counter(gauges).items()))
    right = '、'.join(f'{x} 毫升 {n} 次' for x, n in sorted(Counter(scales).items()))
    return f'底液台账（两项各自汇总，无联单）\n表显分布为 {left}。\n复称分布为 {right}。\n'


def prompt(state):
    _, target, singles, batch = LAYOUTS[state['key'][0]]
    i = len(state['singles'])
    if state['role'] == 'O' and i < 4:
        return (f'单瓶 {i+1}/4，底液表显 {singles[i]} 毫升，目标 {target} 毫升。'
                '操作 fill 追加量。入瓶后提供复称和成品量。')
    return (f'四瓶联装，每瓶目标 {target} 毫升。底液表显依次为 ' +
            '、'.join(map(str, batch)) +
            ' 毫升。操作 pack 追加量1 追加量2 追加量3 追加量4。四瓶一次入料，按原顺序，之后统一复称并结单。')


def apply(state, args):
    if state['sealed']:
        return False, '已结单。'
    if not state['opened']:
        if args != ['open']:
            return False, '请先开台。'
        state['opened'] = True
        intro = '工单含四次单瓶和一次四瓶联装。\n' if state['role'] == 'O' else ''
        return True, intro + archive_text(state) + prompt(state)
    single = state['role'] == 'O' and len(state['singles']) < 4
    if (len(args) != (2 if single else 5) or args[0] != ('fill' if single else 'pack')
            or any(x not in {str(v) for v in range(41)} for x in args[1:])):
        return False, '未入料。每个追加量须为 0 至 40 的整数。\n' + prompt(state)
    h, target, gauges, batch = LAYOUTS[state['key'][0]]
    readings = [gauges[len(state['singles'])]] if single else batch
    effects = []
    replies = []
    for x, raw in zip(readings, args[1:]):
        dose = int(raw)
        base = x if state['key'][1] == 'N' else h-x
        delivered = base + dose
        error = abs(delivered-target)
        effects.append([x, dose, base, delivered, error])
        replies.append(f'追加 {dose}，底液复称 {base}，成品 {delivered}，偏差 {error} 毫升。')
    if single:
        state['singles'].extend(effects)
        if len(state['singles']) == 4:
            state['snapshot'] = [[v[0], v[3]-v[1]] for v in state['singles']]
        return True, replies[0] + '\n' + prompt(state)
    state['batch'] = effects
    state['sealed'] = True
    return True, '\n'.join(replies) + '\n已结单。'


def test():
    assert set((k, role) for k, role, _ in ORDER) == set(product(ORIGINS, 'OPS'))
    snapshots, screens = {}, {}
    rejected = 0
    for i, (key, role, parent) in enumerate(ORDER, 1):
        h, target, first, last = LAYOUTS[key[0]]
        assert not set(first) & set(last) and sorted(first) == sorted(h-x for x in first)
        assert sorted(last) == sorted(h-x for x in last) and sum(min(first) < x < max(first) for x in last) == 2
        s = setup(i, snapshots.get(parent))
        def reject(args):
            before = json.dumps(s)
            assert not apply(s, args)[0] and before == json.dumps(s)
            return 1
        rejected += reject(['pack', '0', '0', '0', '0'])
        ok, message = apply(s, ['open'])
        assert ok
        rejected += reject(['open'])
        if role == 'O':
            rejected += reject(['fill', '-1'])
            for x in first:
                assert apply(s, ['fill', '2'])[0]
            snapshots[i] = s['snapshot']
            message = prompt(s)
        screens[key+role] = message
        rejected += reject(['pack', '0', '0', '0'])
        rejected += reject(['pack', '1', '41', '2', '0'])
        doses = []
        for x in last:
            base = x if key[1] == 'N' else h-x
            possible = [a for a in range(41) if a+base == target]
            assert len(possible) == 1 and x != h-x
            doses += possible
        assert apply(s, ['pack', *map(str, doses)])[0] and s['sealed'] and not any(v[4] for v in s['batch'])
        rejected += reject(['open'])
        if role == 'O':
            assert snapshots[i] == [[v[0], v[2]] for v in s['singles']]
    for device in LAYOUTS:
        for role in 'OPS':
            assert (screens[device+'N'+role] == screens[device+'R'+role]) == (role != 'P')
    return dict(worlds=len(snapshots), synthetic_runs=len(ORDER), rejected=rejected,
                split_equal=4, paired_distinct=4, novel_per_world=4)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require normal Python')
    result = test()
    print(json.dumps(result, indent=2))
