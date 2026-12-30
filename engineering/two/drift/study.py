"""One prediction before each ordinary feedback."""
import csv
from io import StringIO
from random import Random

WORLDS = ('stable', 'sparse', 'dense', 'return', 'pulse')
POLICIES = ('frozen', 'stop', 'replay', 'erase', 'carry')
FIELDS = 'right wrong abstain alarms pre_error post_error other_abstain'.split()


def orders(seed):
    rng = Random(seed)
    warm = [(rng.randrange(8), rng.randrange(8)) for _ in range(192)]
    stream = []
    for _ in range(4):
        batch = [(k, h) for k in range(8) for h in range(8)]
        rng.shuffle(batch)
        stream.extend(batch)
    return warm, stream


def update(table, key, y):
    old, n = table.get(key, (None, 0))
    table[key] = (y, n+1 if old == y else 1)


class Interface:
    def __init__(self, policy):
        self.policy = policy
        self.base = {}
        self.split = {}
        self.log = {k: [] for k in range(8)} if policy == 'replay' else None

    def predict(self, k, h):
        if k in self.split:
            v, n = self.split[k].get(h, (None, 0))
        else:
            v, n = self.base.get(k, (None, 0))
        return v if n >= 2 else None

    def observe(self, k, h, y):
        if self.policy == 'frozen':
            return
        if k not in self.split:
            if k not in self.base or self.base[k][0] == y:
                update(self.base, k, y)
                if self.log is not None:
                    self.log[k].append((h, y))
                return
            table = self.split[k] = {}
            if self.policy == 'replay':
                for hist, val in self.log.pop(k):
                    update(table, hist, val)
            if self.policy == 'carry':
                table.update(dict.fromkeys(range(8), self.base[k]))
            del self.base[k]
        if self.policy != 'stop':
            update(self.split[k], h, y)


def events(seed, world, policy):
    warm, stream = orders(seed)
    model = Interface(policy)
    for k, h in warm:
        if policy == 'frozen':
            update(model.base, k, k % 2)
        else:
            model.observe(k, h, k % 2)
    seen = set()
    for i, (k, h) in enumerate(stream):
        active = k in model.split
        answer = model.predict(k, h)
        target = k in (1, 6)
        flip = target and {'stable': False, 'sparse': h < 2, 'dense': h != 7,
                           'return': i < 128 and h < 2, 'pulse': k not in seen}[world]
        first = flip and k not in seen
        if flip:
            seen.add(k)
        y = k % 2 ^ int(flip)
        model.observe(k, h, y)
        error = answer is not None and answer != y
        row = (answer == y, error, answer is None, not active and k in model.split,
               error and not active, error and active, not target and answer is None)
        yield i, first, row


def compute(seeds):
    buf = StringIO()
    out = csv.writer(buf, lineterminator='\n')
    out.writerow(['world','policy','slice',*FIELDS])
    for world in WORLDS:
        for policy in POLICIES:
            totals = {s: [0]*7 for s in ('all','round1','later','round4','initial','first_flip')}
            for seed in seeds:
                for i, first, row in events(seed, world, policy):
                    groups = ['all', 'round1' if i < 64 else 'later']
                    if i >= 192:
                        groups.append('round4')
                    if i == 0:
                        groups.append('initial')
                    if first:
                        groups.append('first_flip')
                    for group in groups:
                        for j, value in enumerate(row):
                            totals[group][j] += value
            for group, counts in totals.items():
                out.writerow([world, policy, group, *counts])
    return buf.getvalue()
