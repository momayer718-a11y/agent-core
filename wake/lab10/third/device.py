"""Fixed synthetic apparatus, public replay primitives and exhaustive calibration."""
import csv
import io
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
ARMS = ('early', 'late', 'swap')


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class Rig:
    seed: int
    tank: int
    a: int
    b: int
    u: int
    v: int
    order: str
    old: int
    p: int
    k: int
    menu: str
    small: str

    @property
    def taps(self):
        return dict(zip('QE', (self.a, self.b) if self.seed % 2 else (self.b, self.a)))

    @property
    def topups(self):
        return {'U': self.u, 'N': self.v}

    def goal(self, source):
        return self.a+self.v if self.order[(source-1) % 2] == 'L' else self.b+self.u

    @property
    def target(self):
        return self.p + self.tank + self.k

    @property
    def doses(self):
        return {k: (self.a if k == self.small else self.b) + self.k for k in self.menu}

    @property
    def reference(self):
        return self.tank - (self.a if self.seed in (401, 404) else self.b)

    def costs(self, q):
        return {key: 1+abs(self.p+q+d-self.target) for key, d in self.doses.items()}


RIGS = (
    Rig(401, 13, 4, 8, 1, 3, 'LH', 5, 6, 1, 'JK', 'J'),
    Rig(402, 16, 5, 11, 2, 5, 'HL', 9, 8, 2, 'KJ', 'J'),
    Rig(403, 14, 3, 8, 2, 4, 'HL', 8, 9, 3, 'JK', 'K'),
    Rig(404, 15, 6, 9, 1, 2, 'LH', 7, 6, 0, 'KJ', 'K'),
)


def assignment(slot):
    require(1 <= slot <= 32, 'slot out of range')
    if slot <= 8:
        return RIGS[(slot-1)//2], slot, 'source'
    i, j = divmod(slot-9, 3)
    arms = list(ARMS)
    Random(8081+i+1).shuffle(arms)
    return RIGS[i//2], i+1, arms[j]


def peer(source):
    return source + (1 if source % 2 else -1)


def signal(arm, q, other):
    shown = other if arm == 'swap' else q
    return (None if arm == 'late' else shown), shown


def bar(value):
    cells = '?'*16 if value is None else '■'*value + '□'*(16-value)
    return ' '.join(cells[i:i+4] for i in range(0, 16, 4))


def optimum(costs):
    return min(costs, key=costs.get)


def calibration():
    first, next_rows = [], []
    for source in range(1, 9):
        r, _, _ = assignment(source)
        target = r.goal(source)
        losses = {(x, y): 2+abs(a+b-target) for x, a in r.taps.items()
                  for y, b in r.topups.items()}
        require(min(losses.values()) == 2 and list(losses.values()).count(2) == 1,
                'source goal or uniqueness')
        for (x, y), cost in losses.items():
            best_next = min(losses[x, k] for k in r.topups)
            first.append(dict(source=source, seed=r.seed, goal=target, path=x+y,
                              cup=r.taps[x]+r.topups[y], q=r.tank-r.taps[x],
                              cost=cost, first_regret=best_next-2, second_regret=cost-best_next))
    for r in RIGS:
        values = [r.tank-x for x in r.taps.values()]
        require(len({optimum(r.costs(q)) for q in values}) == 2, 'same optimum')
        for q, other, arm in product(values, values, ARMS):
            costs = r.costs(q)
            require(min(costs.values()) == 1 and max(costs.values()) == 1+r.b-r.a, 'bad budget')
            pre, post = signal(arm, q, other)
            require(len(bar(pre)) == 19 and len(bar(post)) == 19, 'gauge length')
            require((pre is None) == (arm == 'late') and post == (other if arm=='swap' else q),
                    'timing or wiring')
            require(arm == 'late' or pre == post, 'unstable indicator')
            for read, key in product((0, 1), r.menu):
                next_rows.append(dict(seed=r.seed, q=q, other=other, arm=arm,
                                      before=pre, read=read, numeric=pre if read else None,
                                      after=post, key=key, goal=r.target, end=r.p+q+r.doses[key],
                                      cost=costs[key], regret=costs[key]-1, best=optimum(costs)))
    return first, next_rows


def csv_text(rows):
    buf = io.StringIO()
    out = csv.DictWriter(buf, rows[0].keys(), lineterminator='\n')
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue()


def verify(name, data):
    require((ROOT/name).read_bytes() == data.encode('utf-8'), 'mismatch: '+name)


if __name__ == '__main__':
    first, rest = calibration()
    verify('first.csv', csv_text(first))
    verify('possible.csv', csv_text(rest))
    print('calibrated', len(first), 'source paths,', len(rest), 'successor paths')
