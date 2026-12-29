"""Read-only demonstrations taken from the surveys. No control program consumes a trace."""
from masks import targets
from wall import classify


def show(p, c, j, b=1):
    ranks = tuple(x-1 for x in p)
    status, d = classify(ranks, c, j-1, b)
    groups, options, _ = targets(ranks, c)
    values = [i for i in range(options.bit_length()) if options >> i & 1]
    print('货序', *p)
    print('实杆', ('必排完', '可能卡住也可能排完', '必卡住')[status],
          '排完时份数', d if status != 2 else '无')
    print('无杆加确认联锁，各组贡献', groups, '可保证份数', values)


def replay(p, c, j, moves, rod=True):
    # One-based edge numbers. Zero represents one pump stroke.
    q = list(p)
    e = c[q[j-1]-1]
    d = 0
    for i in moves:
        if not i:
            if e == c[q[j-1]-1]:
                raise ValueError('pump already matched')
            d += 1
            e = 1-e
        else:
            if (rod and i == j-e) or q[i-1] <= q[i]:
                raise ValueError('edge closed or already ordered')
            if not rod and e != c[q[j-1]-1]:
                raise ValueError('immediate response required in control')
            q[i-1], q[i] = q[i], q[i-1]
        print('  ', '泵' if not i else f'边{i}', *q, '端位', e, '累计', d)
    if e != c[q[j-1]-1] or any(q[i-1] > q[i] and (not rod or i != j-e)
                              for i in range(1, len(q))):
        raise ValueError('unfinished')
    return q == sorted(q), d


def run():
    p, c = (5, 2, 4, 3, 1), (0, 1, 1, 0, 1)
    show(p, c, 2)
    print('有杆的一条执行')
    results = [replay(p, c, 2, (3, 4, 3, 2, 0, 1, 0, 2, 3, 4))]
    print('去杆并紧跟变色的一条执行')
    results.append(replay(p, c, 2, (1, 2, 0, 3, 2, 0, 4, 3, 2, 0, 1, 0), False))
    p, c = (2, 4, 3, 1), (0, 1, 0, 1)
    show(p, c, 2)
    print('同一初排的两条有杆执行')
    results.append(replay(p, c, 2, (2, 0, 3)))
    results.append(replay(p, c, 2, (3, 2, 0, 1, 0, 3)))
    if results != [(True, 2), (True, 4), (False, 1), (True, 2)]:
        raise ValueError(results)
    print('同一奇偶读头与端位，三种负荷')
    for p in [(5, 4, 2, 3, 12, 6, 10, 11, 9, 8, 7, 1),
              (5, 4, 2, 12, 10, 6, 11, 9, 8, 7, 3, 1),
              (2, 4, 8, 10, 12, 6, 7, 9, 11, 1, 3, 5)]:
        show(p, (0, 1)*6, 6)


if __name__ == '__main__':
    run()
