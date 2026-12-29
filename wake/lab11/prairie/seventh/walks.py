"""Step through the two sharp examples using the physical, uncompensated bits."""
from first import write


class Game:
    def __init__(self, right, config, cut=None):
        self.n = len(right)
        self.t = (right.translate(str.maketrans('+-', '-+')), right)
        self.x = [list(config.translate(str.maketrans('01', '10'))), list(config)]
        self.cut = cut
        self.flow = [[0]*self.n for _ in range(2)]
        self.moves = self.plus = self.minus = 0
        self.check()

    def check(self):
        assert sum(s.count('1') for s in self.x) == self.n

    def step(self, owner, i):
        for side in (0, 1):
            assert side == 0 or i != self.cut
            x = self.x[side]
            j = (i+1) % self.n
            if owner == 'A':
                assert x[i]+x[j] == ('10' if self.t[side][i] == '+' else '01')
            else:
                assert owner == 'B'
                assert ''.join(x[k % self.n] for k in range(i-1, i+3)) in ('1100', '0011')
            self.flow[side][i] += 1 if x[i] == '1' else -1
            x[i], x[j] = x[j], x[i]
            self.moves += 1
            self.check()

    def cross(self, request):
        (a, b), (c, d) = self.x[0][:2], self.x[1][:2]
        assert b+a+c+d == ('1100' if request == '+' else '0011')
        self.x[0][0], self.x[1][0] = c, a
        self.plus += request == '+'
        self.minus += request == '-'
        self.check()


def march(n, isolate):
    start = '001'+'0'*(n-3)
    run = Game('++-'+'+'*(n-3), start)
    run.cross('+')
    run.step('A', 0)
    run.step('B', 2)
    for i in range(3, n):
        run.step('A', i)
    if not isolate:
        run.cross('-')
    run.step('A', 1)
    expected = ('1' if isolate else '0') + start[1:]
    assert ''.join(run.x[1]) == expected
    assert run.flow == [[-1]*n, [1]*n]
    return run.moves + 1 + run.minus


def stopped(n):
    j = n // 2
    right = '+'*j + '-' + '+'*(n-j-1)
    run = Game(right, '0'*(j+1) + '1'*(n-j-1), j)
    for target in range(j, 0, -1):
        run.cross('+')
        for i in range(target):
            run.step('A', i)
    for origin in range(n-1, j, -1):
        for i in range(origin, n):
            run.step('A', i)
        run.cross('-')
    assert run.plus + run.minus == n-1
    assert ''.join(run.x[1]) == '0' + '1'*j + '0'*(n-j-1)
    return j, run.plus, run.minus, run.moves


if __name__ == '__main__':
    with open('walks.txt', 'x') as f:
        write(f, 'n isolatedSteps connectedSteps cut plus minus otherSteps')
        for n in range(4, 65):
            write(f, n, march(n, True), march(n, False), *stopped(n))
