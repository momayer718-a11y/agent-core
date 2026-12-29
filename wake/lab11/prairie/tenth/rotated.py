"""Uniform starts, identical rule, locally rotated ports. No day-to-day reset."""
from collections import Counter
from itertools import product
from rail import wires, rule_bits, TARGET, SOURCE, LOOP

FIELDS = ('start bad_return bad_loop ready uniform cuts unused first_back first_loop '
          'shorter level delayed no_new visible hidden different '
          'fast equal slow back loop on_time clean_fast clean_time '
          'lasting punctual remote remote_time raw_lasting raw_time raw_remote raw_both').split()


class Layout:
    def __init__(self, n, rotation, number, links=None):
        self.n = n
        self.links = links or wires(n)
        self.offset = (0, 0, *rotation)
        self.masks = [1 << j for j in reversed(range(2 * n))]
        self.rule = rule_bits(number)
        self.free = {}

    def run(self, state, cut=-3, freeze=0):
        if cut == -3 and state in self.free:
            return self.free[state]
        x = state
        i = incoming = used = 0
        seen = set()
        steps = []
        while True:
            mark = x * (6 * self.n) + 3 * i + incoming
            if mark in seen:
                status = LOOP
                break
            seen.add(mark)
            offset = self.offset[i]
            port = (incoming - offset) % 3
            mask = self.masks[i]
            bit = int(bool(x & mask))
            out = (offset + 1 + bit) % 3 if not port else offset
            if not freeze & mask and bit != self.rule[port * 2 + bit]:
                x ^= mask
            step = i * 3 + out
            steps.append(step)
            edge, j, entry = self.links[step]
            if edge < 0:
                status = SOURCE if edge == -1 else TARGET
                break
            if edge == cut:
                incoming = out
            else:
                i, incoming = j, entry
                used |= 1 << edge
        result = (status, x, tuple(steps), used)
        if cut == -3:
            self.free[state] = result
        return result

    def steady(self, state):
        seen = {}
        while state not in seen:
            seen[state] = len(seen)
            status, state, _, _ = self.run(state)
            if status != TARGET:
                return status, 0, 0
        return state, seen[state], len(seen) - seen[state]

    def same(self, a, b):
        pairs = set()
        while a != b and (a, b) not in pairs:
            pairs.add((a, b))
            dest, a, route, _ = self.run(a)
            _, b, expected, _ = self.run(b)
            if dest != TARGET or route != expected:
                return False
        return True

    def wait(self, a, p):
        for _ in range(2 * p - 1):
            a = self.run(a)[1]
        return a

    def prefix(self, route, cut):
        for i, step in enumerate(route):
            if self.links[step][0] == cut:
                return route[:i + 1]
        raise AssertionError('cut not hit')

    def coverage(self, steps):
        return sum(self.masks[i] for i in {s // 3 for s in steps})

    def strict_remote(self, x, y, cut, p, normal, first):
        diff = x ^ y
        ends = self.coverage([s for s, link in enumerate(self.links) if link[0] == cut])
        if not diff or diff & ends or diff & self.coverage(normal[2]):
            return False
        if diff & ~self.coverage(first[2]):
            return False
        control = self.run(x, cut, diff)
        return (control[0] == TARGET and control[2] == first[2]
                and self.same(control[1], normal[1]) and self.wait(control[1], p) == x)

    def forever(self, y, cut, p, normal, cost):
        seen = {}
        lengths = []
        while y not in seen:
            seen[y] = len(lengths)
            dest, state, route, _ = self.run(y, cut)
            if dest != TARGET or len(route) >= cost or not self.same(state, normal[1]):
                return False, False, -1, lengths
            lengths.append(len(route))
            y = self.wait(state, p)
        return True, max(lengths) <= len(normal[2]), seen[y], lengths

    def examine(self, bit, counts):
        n = self.n
        counts['start'] += 1
        x, warm, p = self.steady(bit * ((1 << (2 * n)) - 1))
        if x in (SOURCE, LOOP):
            counts['bad_return' if x == SOURCE else 'bad_loop'] += 1
            return
        counts['ready'] += 1
        counts['uniform'] += warm == 0
        counts['cuts'] += 3 * n - 1
        normal = self.run(x)
        status, z, path, mask = normal
        base = len(path)
        assert self.wait(z, p) == x
        counts['unused'] += 3 * n - 1 - mask.bit_count()
        while mask:
            cut = (mask & -mask).bit_length() - 1
            mask &= mask - 1
            first = self.run(x, cut)
            status, a, detour, used = first
            if status != TARGET:
                counts['first_' + status] += 1
                continue
            cost = len(detour)
            if cost <= base:
                counts['shorter' if cost < base else 'level'] += 1
                continue
            counts['delayed'] += 1
            if not used & ~normal[3]:
                counts['no_new'] += 1
                continue
            if not self.same(a, z):
                counts['visible'] += 1
                continue
            counts['hidden'] += 1
            y = self.wait(a, p)
            counts['different'] += (y != x)
            dest, b, route, _ = self.run(y, cut)
            assert self.prefix(route, cut) == self.prefix(detour, cut) == self.prefix(path, cut)
            if dest != TARGET:
                counts[dest] += 1
                continue
            second = len(route)
            if second >= cost:
                counts['equal' if second == cost else 'slow'] += 1
                continue
            counts['fast'] += 1
            clean = self.same(b, z)
            on_time = second <= base
            counts['on_time'] += on_time
            counts['clean_fast'] += clean
            counts['clean_time'] += (clean and on_time)
            record = ['fast']
            if on_time:
                record.append('on_time')
            sustain, punctual, mu, lengths = self.forever(y, cut, p, normal, cost)
            if sustain:
                record.append('lasting')
                if punctual:
                    record.append('punctual')
                remote = self.strict_remote(x, y, cut, p, normal, first)
                if remote:
                    record.append('remote')
                    if punctual:
                        record.append('remote_time')
                if not warm:
                    record.append('raw_lasting')
                    if punctual:
                        record.append('raw_time')
                    if remote:
                        record.append('raw_remote')
                    if remote and punctual:
                        record.append('raw_both')
                for key in record:
                    if key not in ('fast', 'on_time'):
                        counts[key] += 1
            yield record, (x, warm, p, cut, base, cost, second, a, y, b,
                           mu, ','.join(map(str, lengths)) or '-')


def validate(c, n):
    assert c['start'] == 3 ** (2 * n - 2)
    assert c['start'] == sum(c[k] for k in FIELDS[1:4])
    assert c['cuts'] == c['ready'] * (3 * n - 1) == sum(c[k] for k in FIELDS[6:12])
    assert c['delayed'] == sum(c[k] for k in FIELDS[12:15])
    assert c['hidden'] == sum(c[k] for k in FIELDS[16:21])


def main():
    print('n rule bit', *FIELDS, flush=True)
    examples = {}
    for n in range(3, 6):
        links = wires(n)
        buckets = {(r, b): Counter() for r in range(64) for b in range(2)}
        for offset in product(range(3), repeat=2 * n - 2):
            name = ''.join(map(str, offset))
            for r in range(64):
                layout = Layout(n, offset, r, links)
                for bit in (0, 1):
                    for flags, record in layout.examine(bit, buckets[r, bit]):
                        for flag in flags:
                            examples.setdefault((n, flag), (name, format(r, '06b'), bit, *record))
        for (r, bit), c in buckets.items():
            validate(c, n)
            print(n, format(r, '06b'), bit, *(c[k] for k in FIELDS))
        print(end='', flush=True)
    for key, value in sorted(examples.items()):
        print('case', *key, *value)


if __name__ == '__main__':
    main()
