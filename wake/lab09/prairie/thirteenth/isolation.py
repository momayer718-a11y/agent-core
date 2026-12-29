"""Direct isolation at all nonempty induced subsets. No directed-cycle search."""
from collections import Counter
from itertools import combinations
from common import bits, listed, table, new
from regular import matrices, quotient, connected, experiment


def direct(near, p):
    n = len(near)
    full = (1 << n)-1
    around = [0]*(full+1)
    viable = bytearray(full+1)
    triples = [(1 << p)-1 << (j*p) for j in range(3)]
    for mask in range(1, full+1):
        one = mask & -mask
        around[mask] = around[mask ^ one] | near[one.bit_length()-1]
    for mask in range(1, full+1):
        x, y, z = (k & mask for k in triples)
        stable = True
        for _ in range(6):
            a, b, c = x & around[y], y & around[z], z & around[x]
            if a | b | c != mask:
                stable = False
            x, y, z = x ^ a ^ c, y ^ b ^ a, z ^ c ^ b
        viable[mask] = stable
    # Subset closure for blocking. Independently partition the whole graph.
    has = bytearray(full+1)
    size, choice = [-1]*(full+1), [0]*(full+1)
    size[0] = 0
    block = full
    minimal = set()
    for m in range(1, full+1):
        strict = any(has[m ^ (1 << u)] for u in bits(m))
        has[m] = strict or viable[m]
        if not has[m] and m.bit_count() > full.bit_count()-block.bit_count():
            block = full ^ m
        if not viable[m]:
            continue
        if not strict:
            minimal.add(m)
        one = m & -m
        part = m
        while part:
            if part & one and viable[part] and size[m ^ part] >= 0:
                count = size[m ^ part]+1
                if count > size[m]:
                    size[m], choice[m] = count, part
            part = (part-1) & m
    partition = []
    m = full
    while m:
        assert choice[m]
        partition.append(choice[m])
        m ^= choice[m]
    return minimal, tuple(partition), block, viable, has


def outputs():
    allrows, summaries, distribution, first = [], [], [], []
    for p in range(1, 5):
        for d in range(1, p+1):
            representatives, predicted = quotient(p, d)
            frequency, classes = Counter(), Counter()
            seen = []
            tested = 0
            for mat, count in representatives:
                near, cores, packed, loss = experiment(p, mat)
                minimal, parts, erase, legal, has = direct(near, p)
                b, e = len(packed), loss.bit_count()
                full = (1 << (3*p))-1
                assert minimal == set(cores) and b == len(parts) and e == erase.bit_count()
                assert all(legal[t] for t in packed) and not has[full ^ loss]
                assert sum(t.bit_count() for t in parts) == 3*p and sum(parts) == full
                c = int(connected(near))
                frequency[c, b, e] += count
                classes[c, b, e] += 1
                tested += full
                allrows.append((p, d, *mat, count, c, len(cores), b, e, listed(cores),
                                listed(packed), listed(parts), loss, erase))
                if c:
                    seen.append((mat, b, e))
            for key, value in sorted(frequency.items()):
                distribution.append((p, d, *key, value, classes[key]))
            for reason in ("gap", "same_E", "same_B"):
                if reason == "gap":
                    pairs = ((x, None) for x in seen if x[2] > x[1])
                else:
                    same = 2 if reason == "same_E" else 1
                    pairs = ((x, y) for x, y in combinations(seen, 2)
                             if x[same] == y[same] and x[3-same] != y[3-same])
                match = next(pairs, None)
                if match:
                    (a, b, e), right = match
                    other = (None,)*5 if right is None else (*right[0], *right[1:])
                    first.append((p, d, reason, *a, b, e, *other))
            summaries.append((p, d, len(matrices(p, d)), sum(frequency.values()),
                              sum(v for (c, _, _), v in frequency.items() if c),
                              sum(v for (c, b, e), v in frequency.items() if c and e > b),
                              len(seen), len(representatives), predicted, tested))
    return {
        "classes.csv": table("p d A Bmat C weight connected minimal B E cores pack "
                             "partition erase direct_erase", allrows),
        "totals.csv": table("p d matrices labelled connected connected_gap connected_classes "
                            "classes fixed_prediction subsets", summaries),
        "joint.csv": table("p d connected B E labelled classes", distribution),
        "witnesses.csv": table("p d reason A1 Bmat1 C1 B1 E1 A2 Bmat2 C2 B2 E2", first),
    }


if __name__ == "__main__":
    new(outputs())
