"""Exact joint law of the first breach along a fixed route."""
from functools import lru_cache
from fractions import Fraction as R
from itertools import product
from math import comb, lcm, prod
from water import N

C = [[comb(i, j) for j in range(i+1)] for i in range(N+1)]


def tails(ps, n=N):
    """Probability that every route edge receives at least k, k=1,2,..."""
    m = len(ps)
    assert 0 < m and 0 <= n <= N and min(ps) >= 0 and sum(ps) <= 1
    if not min(ps):
        return [R(0)]*(n//m)
    d = lcm(*(p.denominator for p in ps))
    masses = [int(p*d) for p in ps]
    outside = d-sum(masses)
    powers = [[a**j for j in range(n+1)] for a in masses]
    finish = [C[n][j]*outside**(n-j) for j in range(n+1)]
    total = d**n
    answer = []
    for k in range(1, n//m+1):
        # Count ordered sequences of j grains in i boxes, every box >= k.
        # Allow exactly enough room to fill the unprocessed boxes.
        dp = powers[0]
        for i in range(2, m+1):
            row = powers[i-1]
            lo = i*k
            new = [0]*lo
            for j in range(lo, n-(m-i)*k+1):
                choose = C[j]
                new.append(sum(choose[x]*row[x]*dp[j-x]
                               for x in range(k, j-(i-1)*k+1)))
            dp = new
        count = sum(dp[j]*finish[j] for j in range(m*k, n+1))
        assert 0 <= count <= total
        answer.append(R(count, total))
    assert all(a >= b for a, b in zip(answer, answer[1:]))
    return answer


@lru_cache(maxsize=1536)
def summary(sorted_ps):
    if len(sorted_ps) == 1:
        p = sorted_ps[0]
        return N*p, (1-p)**N, (1-p)**(N-1)*(1+(N-1)*p)
    ts = tails(sorted_ps)
    return sum(ts, R(0)), 1-ts[0], 1-ts[1]


def life(ps):
    return summary(tuple(sorted(ps)))


def sanity():
    # All ordered strings, including grains captured away from the route.
    cases, strings = 0, 0
    for weights in [(2,), (1, 2), (1, 2, 3), (1, 1, 2, 3), (0, 2, 1)]:
        m = len(weights)
        for r in [0, 2]:
            w = weights+(r,)
            for n in range(1, 7):
                freq = [0]*(n//m+1)
                for seq in product(range(m+1), repeat=n):
                    freq[min(seq.count(j) for j in range(m))] += prod(w[j] for j in seq)
                    strings += 1
                assert sum(freq) == sum(w)**n
                ps = [R(y, sum(w)) for y in weights]
                expected = [R(sum(freq[k:]), sum(freq)) for k in range(1, len(freq))]
                assert tails(ps, n) == expected
                cases += 1
    return cases, strings


if __name__ == '__main__':
    print(sanity())
