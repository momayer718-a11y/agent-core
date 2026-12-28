"""The ring of PIVOT. Switch indices 0,...,k-1, A=k, B=k+1."""
from audit import send, table


def machine(d, value=None):
    k = 3 * d - 1
    a, b = k, k + 1
    h = 1 << (k - 1)
    t, r = divmod(h - 2, d)
    graph = [(i + 1, a if i < k - 1 else b) for i in range(k)]
    graph += [(b, -1), (0, -2)]
    bits = ((1 << (k + 2)) - 1) ^ (r if value is None else value)
    return graph, bits, list(reversed(range(k + 2))), t, r


def simulate(d):
    graph, bits, order, target, r = machine(d)
    n = len(order)
    x, l = send(graph, bits, 0)
    y, u = send(graph, bits, 1)
    zero = 'LR'[l] + 'LR'[u]
    mask = (1 << (n - 2)) - 1
    t = bad = first = 0
    pair = ''
    least = None
    for rnd in range(1, target + 1):
        cx, cy = [0] * n, [0] * n
        rx = ry = 0
        for v in order:
            t += 1
            x, l = send(graph, x, v, cx)
            y, u = send(graph, y, v, cy)
            rx += l
            ry += u
            if l != u:
                first, pair = t, 'LR'[l] + 'LR'[u]
                break
        if first:
            break
        least = min(min(cx), min(cy), least if least is not None else cx[0])
        if rnd < target:
            expected = r + 1 + rnd * d
            bad += int(rx != d+1 or ry != d+1 or min(cx + cy) < 1 or
                       mask ^ (x & mask) != expected or mask ^ (y & mask) != expected+1 or
                       x >> (n-2) != 2 or y >> (n-2) != 2)
    return dict(d=d, n=n, r=r, T=target, predict=n*target, zero=zero,
                first=first, pair=pair, min_visits=least, bad_rounds=bad)


def forecast():
    for d in range(2, 85):
        graph, _, _, t, r = machine(d)
        yield dict(d=d, n=len(graph), r=r, T=t, predict=t*len(graph))


if __name__ == '__main__':
    print(table(map(simulate, range(2, 8))), end='')
