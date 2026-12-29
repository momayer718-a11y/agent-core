"""Check the enlarged family from event ages, without running its origin builder."""
from math import gcd, lcm
from audit import check, read, physical, identities, life


def counts(h, c):
    slow = sum(a == 1 for a, _ in h)
    recurring = sum(a == 1 for a, _ in c)
    cast = sum(1 << j for j in identities(c))
    return (-1 if c else len(h), len(c), slow, recurring, cast)


def verify_family():
    main, cuts, places, ret = map(read, ('branches', 'cuts', 'places', 'return'))
    quantity = cases = switches = cadence = positions = later = 0
    for e in range(3, 13):
        for m in range(2*e+1, 5*e//2+1):
            if not m % 3:
                continue
            n, d, p = 2*m, 2*e, 2*m-e
            period = lcm(m, p)
            for h in range(1, p-d):
                for t in range(p-d, d+1):
                    quantity += 1
                    for s in range(period):
                        if s % p not in (0, t):
                            continue
                        r = t if not s % p else p-t
                        key = m, e, h, t, s, r
                        cases += 1
                        a = d+1-r
                        # A last hit H+s+r ticks ago. E's last hit was h earlier.
                        old = tuple(((-2*(d+1+s+r+z)-d+1) % n, 0) for z in (0, h))
                        last = ((-3*r) % n, d-r)
                        pair = (last, (0, 0)) if r == t and s % p == 0 else ((0, 0), last)
                        lanes = old+pair
                        path, loop = physical(n, d, a, lanes)
                        metrics = counts(path, loop)
                        first = sum(1 << j for j, (x, _) in enumerate(path[a][1])
                                    if not x) if len(path) > a else 0
                        direct = int(metrics[2:] == (1, 0, 3))
                        predict = (s+5*e+1) % m == 0 and p-d <= m-h <= d
                        check(direct == predict, key)
                        timing = shape = labelled = 0
                        if loop:
                            origin = tuple((x, b if x else d) for x, b in lanes)
                            _, pre = physical(n, d, d+1, origin)
                            check(len(pre) == period, key)
                            labelled = int(loop[0] in pre)
                            b, l = loop[0]
                            shape = int(any(b == v and sorted(l) == sorted(z) for v, z in pre))
                            contact = [i for i, (_, z) in enumerate(loop)
                                       if any(x == 0 for x, _ in z)]
                            gaps = sorted((contact[i]-contact[i-1]) % len(loop)
                                          for i in range(len(contact)))
                            timing = int(gaps == sorted([r, p-r]*(period//p)))
                        wanted = (*key, *metrics, first, direct, timing, shape, labelled)
                        check(next(main) == wanted, wanted)
                        if not direct:
                            continue
                        switches += 1
                        cadence += 1-timing
                        erased = (life(n, d, a, lanes[1:]),
                                  life(n, d, a, (lanes[0],)+pair),
                                  life(n, d, a, pair))
                        free = life(n, d, a, lanes, (0, 1))
                        fast, _ = physical(n, d, a, lanes, fast_last=True)
                        check(len(fast) == a, key)
                        check(next(cuts) == (*key, *erased, free, a, period), key)
                        for z in range(1, n, 2):
                            if z == old[0][0]:
                                continue
                            positions += 1
                            delta = (old[0][0]-z) % n//2
                            alt = counts(*physical(n, d, a, (lanes[0], (z, 0))+pair))
                            row = (*key, z, delta, int(delta == h), int(delta < p-d),
                                   alt[0], alt[4], int(alt[2:] == (1, 0, 3)))
                            check(next(places) == row, row)
                        q = m-h
                        witness = 0
                        for step in range(len(path)-len(loop), len(path)):
                            left, v = path[step]
                            if v[0][0]:
                                continue
                            later += 1
                            u, c = physical(n, d, left, v[2:])
                            # Relative offset at the second skipped contact.
                            second = (((-3*q) % n, d-q), (0, 0),
                                      *((((x-2*q) % n), 0) for x, _ in v[2:]))
                            w, z = physical(n, d, d+1-q, second)
                            out1 = int(identities(c) == {0, 1})
                            out2 = int(identities(z) == {2, 3})
                            witness += out1*out2
                            row = (*key, step, q, -1 if c else len(u), out1,
                                   -1 if z else len(w), out2, int(bool(z) and z[0] in pre))
                            check(next(ret) == row, row)
                        check(witness == 1, key)
    for rows in (main, cuts, places, ret):
        check(next(rows, None) is None, 'extra family row')
    result = quantity, cases, switches, cadence, positions, later
    check(result == (1375, 50546, 1133, 801, 23163, 23471), result)
    return result


if __name__ == '__main__':
    print(verify_family())
