"""Check the restricted-switch bound and sum actual hidden words separately."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from audit import Graph, check

# Canonical prefixes, unconditioned mass, P(truth=0), and conditional
# regret of skipping relative to reading, with optimal continuation.
CASES = (
    ('0',       '1/2',     '1/2',   '169/256'),
    ('000',     '9/64',    '5/6',   '-11/2'),
    ('001',     '7/64',    '9/14',  '-127/56'),
    ('000-0',   '21/256',  '11/14', '-145/28'),
    ('001-0',   '13/256',  '17/26', '-163/52'),
    ('000-1',   '15/256',  '1/2',   '-31/10'),
    ('001-1',   '15/256',  '1/2',   '13/20'),
    ('000-0-1', '69/2048', '21/46', '-86/23'),
    ('001-1-1', '69/2048', '21/46', '10/23'),
)


def branch_check():
    graph = Graph(1, 0)
    best = graph.price(8)
    check(best[:3] == (F(3557, 128), F(79, 64), 1), 'strong case root')
    for y1, x1 in product((0, 1), repeat=2):
        for h, w, p0, gap in CASES:
            if len(h) == 1 and x1:
                continue
            path = ''.join(str(int(ch)^y1) if i % 2 == 0 else
                           (str(x1) if i == 1 else '-') for i, ch in enumerate(h))
            _, mass, reachable, prob, _, delta = graph.prefix(path)
            check((mass, prob, delta) == (F(w), 1-F(p0) if x1 else F(p0), F(gap)),
                  'certificate prefix ' + path)
            check(reachable == int(h != '001-1-1'), 'certificate reachability')
    penalties = [F(w)*abs(F(gap)) for _, w, _, gap in CASES]
    block = penalties[6] + min(penalties[7:])
    check(min(penalties[1:6]) > block and penalties[0] > 2*block, 'early escape')
    check(4*block == F(27, 128) == 28-best[0], 'bound')
    failed = graph.forced(lambda t, h, r: t == 1 or (t == 4 and r == F(84, 23)))
    check(failed == F(3641, 128), 'failed repair')
    print('34 prefix costs agree. Bound per first-prompt/label block:', block)


def worlds():
    """Enumerate both directions, all truth and noise words, without filtering."""
    power = [3**i for i in range(9)]
    joint = []
    for truth in range(256):
        changes = ((truth ^ (truth >> 1)) & 127).bit_count()
        prior = power[7-changes]
        for orientation in (0, 255):
            for noise in range(256):
                weight = prior * power[8-noise.bit_count()]
                joint.append((truth, truth ^ orientation ^ noise, weight))
    den = 4**16
    check(len(joint) == 131072 and sum(w for _, _, w in joint) == den, 'joint mass')

    # Each bucket contains all complete worlds with that visible prefix.
    # Low bits occur first. Masked truth bits contain only purchased labels.
    for name, target, requests in (('once', 28, 1), ('extra', F(3557, 128), F(79, 64)),
                                   ('fourth', F(3641, 128), F(325, 256))):
        labels = [0]*len(joint)
        loss = reads = 0
        for t in range(1, 9):
            mask = (1 << t)-1
            buckets = defaultdict(lambda: [0, 0])
            for i, (x, y, weight) in enumerate(joint):
                buckets[(y & mask, labels[i])][(x >> (t-1)) & 1] += weight
            paid = set()
            for key, (a, b) in buckets.items():
                prompt = key[0]
                take = (t == 1 or
                        (t == 3 and name == 'extra' and prompt in (1, 6)) or
                        (t == 4 and name == 'fourth' and 23*8*min(a,b) == 84*(a+b)))
                if take:
                    paid.add(key)
                    reads += a+b
                    loss += 8*(a+b)
                else:
                    loss += 8*min(a, b)
            if paid:
                for i, (x, y, _) in enumerate(joint):
                    if (y & mask, labels[i]) in paid:
                        labels[i] |= x & (1 << (t-1))
        check(F(loss, den) == target and F(reads, den) == requests, 'direct words ' + name)
    print('131072 worlds agree for first-only, one extra bit and the failed repair.')


if __name__ == '__main__':
    branch_check()
    worlds()
