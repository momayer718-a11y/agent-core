"""Reconcile three-person windows using the two published forms of the same observations."""
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path

from atlas import sites
from loam import book, check, world
from loam.surface import require

HERE = Path(__file__).resolve().parent
ARMS = world.ARMS
SEEDS = range(world.BLOCKS)


def key(s, arm, g):
    return world.key(s, g, arm if g else 'F')


def atlas_masks():
    """Read the finished actions including passes, but not trials."""
    entries = {}
    for i in range(1, 5):
        group = 'loam-' + str(i)
        allowed = sites.GROUPS[group][1]
        for line in (sites.DEST / (group + '.jsonl')).read_text().splitlines():
            r = json.loads(line)
            if r['action'] == 'try':
                continue
            k = r['case']
            require(r['action'] in ('take', 'pass') and r['study'] == 'loam'
                    and book.CASES[k]['seed'] in allowed and k not in entries, 'invalid atlas entry')
            entries[k] = r
    require(set(entries) == set(book.CASES), 'incomplete atlas')
    return entries


def verify_sources(h, atlas):
    require(set(h) == set(atlas) == set(book.CASES) and len(h) == 544, 'incomplete pages')
    for k, r in h.items():
        entry = atlas[k]
        require(r['case'] == book.CASES[k] and r['info']['seq'] == entry['seq']
                and r['case']['model'] == entry['version'] and r['view']['cost'] == entry['cost']
                and r['info']['end'] == entry['code']
                and (entry['action'] == 'pass') == (r['info']['end'] is None)
                and r['answer']['picks'] == sites.unpack(entry['shape'])
                and r['view']['fruit'] == sites.unpack(entry['fruit'])
                and r['answer']['score'] == entry['score'], 'atlas disagrees at ' + k)


def crop(r, opened):
    """Reconstruct one immediate crop only. Never impute an alternative visitor."""
    c = r['case']
    v = world.view(c, opened)
    require(v == check.rebuild(c, opened), 'different rules')
    return frozenset(v['fruit'])


def picks(r):
    return frozenset(r['answer']['picks'])


def fruits(r):
    return frozenset(r['view']['fruit'])


def same(x, y):
    return bool(x) and x == y


def compare_sibling(actual, control):
    a, b = actual['case'], control['case']
    require(a['arm'] == 'P' and b['arm'] == 'S'
            and all(a[k] == b[k] for k in ('seed', 'gen', 'model', 'cost'))
            and a['cost'] == actual['view']['cost'] == control['view']['cost']
            and fruits(control) == crop(actual, ()) == crop(control, ()), 'bad cut comparison')


@dataclass(frozen=True)
class Edge:
    a: str
    b: str
    arm: str
    area: int
    can_cover: bool
    can_max: bool
    exact: bool
    exposed: bool
    changed: bool
    sibling: bool
    fee: int


def edge(h, s, arm, g):
    a, b = key(s, arm, g), key(s, arm, g + 1)
    left, right = h[a], h[b]
    x, y, f = picks(left), picks(right), fruits(right)
    fee = right['view']['cost']
    require(right['case']['parent'] == a and right['case']['id'] == b
            and left['case']['id'] == a and f == crop(right, x)
            and fee == right['case']['cost'], 'wrong transition')
    gain = len(x & f) * (10 if fee else 1) - fee * len(x - f)
    ceiling = min(len(f), 50) * (10 if fee else 1)
    neutral = h[key(s, 'S', g + 1)]
    if arm == 'P':
        compare_sibling(right, neutral)
        require(len(x & f) == min(18, len(x)), 'priority rule')
    return Edge(a, b, arm, len(x), f <= x, gain == ceiling, same(x, y), x == f,
                f != crop(right, ()), same(x, picks(neutral)), fee)


@dataclass(frozen=True)
class Window:
    first: Edge
    last: Edge
    same_three: bool
    both_changes: bool
    cut_end: bool
    strict_subset: bool
    original: int
    final: int
    harvest: int
    dry_in: int
    dry_out: int
    filled: tuple
    grown: tuple
    taken: tuple
    required: tuple
    middle_area: int

    def row(self):
        return [self.first.a,self.first.b,self.last.b,self.first.arm,
                int(self.first.exact),int(self.same_three),int(self.first.changed),
                int(self.last.changed),int(self.cut_end),self.first.fee,self.last.fee,
                self.original,self.middle_area,self.final,self.harvest,self.dry_in,self.dry_out,
                *[' '.join(f'{p:02}' for p in v) for v in
                  (self.filled,self.grown,self.taken,self.required)]]


def window(h, one, two):
    require(one.b == two.a and one.arm == two.arm, 'unrelated handoffs')
    a, b, c = (h[k] for k in (one.a, one.b, two.b))
    x, y, z = map(picks, (a, b, c))
    before, after = fruits(b), fruits(c)
    cut = h[key(c['case']['seed'], 'S', c['case']['gen'])]
    if one.arm == 'P':
        compare_sibling(c,cut)
        # Even removing ALL hidden openings from A preserves B's view.
        require(crop(b,x & before) == before, 'priority conveyed an unseen opening')
    filled = (x & y) - before
    grown = filled & after
    taken = grown & z
    required = {p for p in taken if p not in crop(c, y - {p})}
    if one.arm == 'P' and len(y) > 18:
        require(taken == required, 'single deletion did not remove priority')
    if one.arm in 'RS':
        require(not required and not (one.changed or two.changed), 'feedback in disconnected branch')
    sets = (filled, grown, taken, required)
    return Window(one, two, one.exact and two.exact, one.changed and two.changed,
                  same(x, picks(cut)), bool(z) and z < x, len(x), len(z), len(z & after),
                  len((z - after) & x), len(z - after - x),
                  *(tuple(sorted(v)) for v in sets), len(y))


def inspect(h):
    edges,windows = [],[]
    for s in SEEDS:
        for arm in ARMS:
            seq = [edge(h,s,arm,g) for g in range(4)]
            edges += seq
            windows += [window(h,x,y) for x,y in zip(seq,seq[1:])]
    require(len(edges) == 512 and len(windows) == 384, 'unbalanced history')
    return edges,windows


def check_bitmaps(windows,atlas):
    """A second computation for same/inside/dry tests without the set operations."""
    for q in windows:
        a,b,c = (atlas[k] for k in (q.first.a,q.first.b,q.last.b))
        x,y,z = (int(v['shape'],16) for v in (a,b,c))
        open_b,open_c = (int(v['fruit'],16) for v in (b,c))
        u = x & y & ~open_b
        require(q.first.exact == (x == y != 0) and q.same_three == (x == y == z != 0)
                and q.strict_subset == (z != 0 and z != x and (z | x) == x)
                and sum(1<<i for i in q.filled) == u
                and sum(1<<i for i in q.grown) == (u & open_c)
                and sum(1<<i for i in q.taken) == (u & open_c & z)
                and q.dry_in == (x & z & ~open_c).bit_count()
                and q.dry_out == (z & ~x & ~open_c).bit_count(), 'bitmap mismatch')


def audit():
    h, atlas = book.replay(), atlas_masks()
    verify_sources(h,atlas)
    edges,windows = inspect(h)
    check_bitmaps(windows,atlas)
    return edges,windows


def summarize(edges,windows,arm):
    e = [v for v in edges if v.arm == arm]
    w = [q for q in windows if q.first.arm == arm]
    candidates = [q for q in w if q.first.exact]
    return dict(
        edges=len(e), cover=sum(v.can_cover for v in e), maximum=sum(v.can_max for v in e),
        same=sum(v.exact for v in e), same_cover=sum(v.exact and v.can_cover for v in e),
        same_max=sum(v.exact and v.can_max for v in e), same_exposed=sum(v.exact and v.exposed for v in e),
        same_changed=sum(v.exact and v.changed for v in e),
        pair=Counter((int(v.exact),int(v.sibling)) for v in e),
        windows=len(w), eligible=len(candidates), triple=sum(q.same_three for q in w),
        triple_changed=sum(q.same_three and q.both_changes for q in w),
        seeds=len({q.first.a[:2] for q in w if q.same_three}),
        candidates=len({q.first.a[:2] for q in candidates}),
        cut=sum(q.cut_end for q in candidates),
        inside=sum(q.strict_subset for q in candidates),
        flow=[sum(len(getattr(q,k)) for q in w) for k in ('filled','grown','taken','required')],
        forced=sum(len(q.required) for q in w if q.middle_area>18),
        linked=sum(bool(q.required) for q in w),
        linked_seeds=len({q.first.a[:2] for q in w if q.required}))


if __name__ == '__main__':
    edges,windows = audit()
    for arm in ARMS:
        print(arm,summarize(edges,windows,arm))
