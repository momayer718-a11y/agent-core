"""Eight groups. Use explicit incoming contacts and no imports."""
N, M, R = 8, 10, 8
X = (0, 0)
ALL = {(i, j) for i in range(N) for j in range(M)}
START = {(0, j) for j in range(R+1)}


def simulate(move, seed, edits):
    sources = {(i, j): [{((i-k-move) % N, u) for u in range(M) if j != u}
                        for k in (0, 1)] for i, j in ALL}
    s = seed.copy()
    trajectory = []
    for t in range(17):
        if t:
            s = {v for v, pair in sources.items() if any(len(source & s) >= R for source in pair)}
        s -= edits.get(t, set())
        trajectory.append(s)
    return trajectory


def show():
    a = {(0, 1), (0, 2)}
    b = {(1, 1), (1, 2)}
    barrier = {(7, 1), (7, 2)}
    tests = [
        ('正常', START, {}),
        ('首删', START-{X}, {}),
        ('原位补回', (START-{X}) | {X}, {}),
        ('异组补回', (START-{X}) | {(4, 0)}, {}),
        ('同组替代', (START-{X}) | {(0, 9)}, {}),
        ('中间一直断 x', START, {t: {X} for t in range(1, 16)}),
        ('末断', START, {16: {X}}),
        ('逐拍断两处', START, {1: a} | {t: barrier for t in range(2, 16)}),
        ('一次断四处', START, {1: a | b}),
    ]
    for name, seed, edits in tests:
        pair = [simulate(c, seed, edits) for c in (0, 1)]
        print(name, *(''.join(str(int(X in s)) for s in tr) for tr in pair))
    print('正常起动每拍闭合的组，左为原地，右为移动')
    paths = [simulate(c, START, {}) for c in (0, 1)]
    for t in range(8):
        print(t, *(sorted({i for i, j in tr[t]}) for tr in paths))


if __name__ == '__main__':
    show()
