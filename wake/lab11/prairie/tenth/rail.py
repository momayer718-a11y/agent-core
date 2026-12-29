"""One bead, identical three-port switches, jammed edges reflect."""
from collections import Counter

S, L, R = range(3)
SOURCE, TARGET, LOOP = 'back', 'ok', 'loop'


def wires(n):
    links = []
    for i in range(2 * n):
        vertical = (2 * n + i // 2 - 1, i ^ 1, S) if i >= 2 else (-1 - i, -1, S)
        left, right = (i - 2) % (2 * n), (i + 2) % (2 * n)
        links.extend([vertical, (left, left, R), (i, right, L)])
    return links


def rule_bits(number):
    return tuple(map(int, format(number, '06b')))


def walk(n, rule, links, x, cut=-3):
    # -1 and -2 denote the exterior top and bottom port respectively.
    i = port = 0
    path = []
    hit = 0
    mask = 0
    seen = set()
    while True:
        node = (x * (2 * n) + i) * 3 + port
        if node in seen:
            return LOOP, x, tuple(path), mask, hit
        seen.add(node)
        b = 1 << (2 * n - 1 - i)
        old = int(bool(x & b))
        out = L + old if port == S else S
        if old != rule[2 * port + old]:
            x ^= b
        step = 3 * i + out
        path.append(step)
        edge, j, incoming = links[step]
        if edge < 0:
            return (SOURCE if edge == -1 else TARGET), x, tuple(path), mask, hit
        if edge == cut:
            port = out
            hit += 1
        else:
            mask |= 1 << edge
            i, port = j, incoming


def periods(normal):
    # Only cycles with a successful delivery on every trip.
    done = set()
    result = {}
    for x in range(len(normal)):
        if x in done:
            continue
        pos = {}
        while x not in pos and x not in done:
            pos[x] = len(pos)
            step = normal[x]
            if step[0] != TARGET:
                break
            x = step[1]
        else:
            if x in pos:
                p = len(pos) - pos[x]
                for v, j in pos.items():
                    if j >= pos[x]:
                        result[v] = p
        done.update(pos)
    return result


class Row:
    def __init__(self, n, number):
        self.n = n
        self.rule = rule_bits(number)
        self.links = wires(n)
        self.normal = [self.travel(x) for x in range(1 << (2 * n))]
        self.cycle = periods(self.normal)
        self.same = {}

    def travel(self, x, cut=-3):
        return walk(self.n, self.rule, self.links, x, cut)

    def silent(self, x, y):
        seen = set()
        value = True
        while x != y and (x, y) not in seen:
            if (x, y) in self.same:
                value = self.same[x, y]
                break
            seen.add((x, y))
            a, b = self.normal[x], self.normal[y]
            if a[0] != TARGET or b[0] != TARGET or a[2] != b[2]:
                value = False
                break
            x, y = a[1], b[1]
        for k in seen:
            self.same[k] = value
        return value

    def ordinary(self, x, count):
        for _ in range(count):
            run = self.normal[x]
            assert run[0] == TARGET
            x = run[1]
        return x

    def before_hit(self, path, cut):
        for j, step in enumerate(path):
            if self.links[step][0] == cut:
                return path[:j + 1]
        raise ValueError('missed cut')

    def experiments(self, counts):
        n = self.n
        counts['layouts'] = len(self.normal)
        counts['cyclic'] = len(self.cycle)
        counts['all'] = len(self.cycle) * (3 * n - 1)
        for x, p in sorted(self.cycle.items()):
            _, z, path, edges, _ = self.normal[x]
            base = len(path)
            counts['unused'] += 3 * n - 1 - edges.bit_count()
            assert self.ordinary(z, 2 * p - 1) == x
            for cut in range(3 * n - 1):
                if not (edges >> cut) & 1:
                    continue
                dest, a, first, used, hits = self.travel(x, cut)
                assert hits and self.before_hit(first, cut) == self.before_hit(path, cut)
                if dest != TARGET:
                    counts['first_' + dest] += 1
                    continue
                cost = len(first)
                if cost <= base:
                    counts['shorter' if cost < base else 'level'] += 1
                    continue
                counts['delayed'] += 1
                if not used & ~edges:
                    counts['no_new'] += 1
                    continue
                if not self.silent(a, z):
                    counts['visible'] += 1
                    continue
                counts['hidden'] += 1
                y = self.ordinary(a, 2 * p - 1)
                assert self.silent(y, x)
                counts['different'] += (y != x)
                dest, b, second, _, hits2 = self.travel(y, cut)
                assert hits2 and self.before_hit(second, cut) == self.before_hit(first, cut)
                clean = dest == TARGET and self.silent(b, z)
                if dest != TARGET:
                    result = dest
                elif len(second) == cost:
                    result = 'equal'
                elif len(second) > cost:
                    result = 'slower'
                else:
                    result = 'faster'
                    counts['on_time'] += (len(second) <= base)
                    counts['clean_fast'] += clean
                    counts['clean_time'] += (len(second) <= base and clean)
                counts[result] += 1
                yield (x, cut, p, base, cost, a, y, result,
                       len(second) if dest != LOOP else -1, b, hits, hits2, int(clean))


FIELDS = ('layouts cyclic all unused first_back first_loop shorter level delayed no_new '
          'visible hidden different faster equal slower back loop on_time clean_fast clean_time').split()


def main():
    print('n rule', *FIELDS)
    samples = {}
    for n in range(3, 7):
        for number in range(64):
            name = format(number, '06b')
            counter = Counter()
            row = Row(n, number)
            for entry in row.experiments(counter):
                x, cut, p, base, cost, a, y, kind, second, b, h, h2, clean = entry
                for label in [kind, 'changed_equal' if x != y and kind == 'equal' else '',
                              'clean_fast' if clean and kind == 'faster' else '',
                              'on_time' if kind == 'faster' and second <= base else '',
                              'clean_time' if kind == 'faster' and second <= base and clean else '']:
                    if label:
                        samples.setdefault((n, label), (name, *entry))
            c = counter
            assert c['all'] == sum(c[k] for k in FIELDS[3:9])
            assert c['delayed'] == sum(c[k] for k in FIELDS[9:12])
            assert c['hidden'] == sum(c[k] for k in FIELDS[13:18])
            print(n, name, *(counter[k] for k in FIELDS), flush=True)
    for key, value in sorted(samples.items()):
        print('case', *key, *value)


if __name__ == '__main__':
    main()
