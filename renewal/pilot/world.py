"""Pilot transitions. No natural-language history reaches a visitor."""
from functools import lru_cache
import json
from pathlib import Path
import random

from loam import book, check, world as old
from loam.surface import require, dump
from ..criteria import HIDDEN, CUES, LEFT, RIGHT, score

VERSION = 'fruit-detour-pilot-1'
HERE = Path(__file__).resolve().parent
BOARD = frozenset(range(100))
BLOCKS = (1, 2)
ROOTS = (3, 4)
LANES = 'LUV'
STAGES = (1, 2, 3, 4)
TAGS = tuple(str(o)+lane for o in ROOTS for lane in LANES)


def rng(b, g, purpose):
    return random.Random(f'{VERSION}:{b}:{g}:{purpose}')


@lru_cache(None)
def origin():
    page = book.path('15-D2').read_text()
    log = json.loads(page.split('```json\n')[-1].split('\n```')[0])
    require(len(log['try']) == 4 and log['end'] == log['try'][2], 'different predecessor')
    past = book.CASES['15-D3']
    v = dict(fruit=[], cost=1)
    x, y = (set(check.independent(expr, v)['picks']) for expr in log['try'][2:])
    require(len(x) == len(y) == 35 and x-y == LEFT and y-x == RIGHT | {78}, 'wrong difference')
    a, b = (tuple(check.rebuild(past, z)['fruit']) for z in (x, y))
    require(all(list(q) == old.view(past, z)['fruit'] for q, z in ((a, x), (b, y)))
            and set(a)-set(b) == {78} and set(b)-set(a) == {80}
            and (set(a)|set(b)) & HIDDEN == CUES, 'wrong founding crop')
    return a, b


def weather(b, g):
    require(b in BLOCKS and g in STAGES, 'unknown block')
    if g == 1:
        return old.rain(14, 3)
    gen = rng(b, g, 'weather')
    order = sorted(BOARD-HIDDEN)
    gen.shuffle(order)
    rest = order[68:] + sorted(HIDDEN)
    gen.shuffle(rest)
    return order[:68] + rest


def shuffle_order(b, g):
    require(g in (1, 3), 'originating stage')
    return rng(b, g, 'relocate').sample(range(100), 100)


def allocation(b, g):
    return old.MODELS[(2*(b-1)+g-1) % 4], b-1


def ordering(g):
    opts = [(b, tag) for b in BLOCKS for tag in TAGS]
    # Shuffle local seats with a block-specific seed, interleave the two queues.
    keys = {b: rng(b, g, 'seats').sample(list(TAGS), len(TAGS)) for b in BLOCKS}
    return sorted(opts, key=lambda u: (keys[u[0]].index(u[1]), u[0]))


def parameters():
    return dict(version=VERSION, opening=origin(),
                rain={f'{b}-{g}': weather(b, g) for b in BLOCKS for g in STAGES},
                transfer={f'{b}-{g}': shuffle_order(b, g) for b in BLOCKS for g in (1, 3)},
                order={str(g): ordering(g) for g in STAGES})


def alter(y, f, order):
    """Constant score and crop. No change to a protected or fruit-bearing point."""
    require(set(order) == BOARD and len(order) == 100, 'permutation required')
    eligible = BOARD - HIDDEN - f
    old_dry = y & eligible
    fixed = y - eligible
    new = [p for p in order if p in eligible][:len(old_dry)]
    result = fixed | frozenset(new)
    require(len(y) == len(result) <= 50 and (y ^ result) <= eligible
            and (y & f) == (result & f), 'lost current payoff')
    return result


def handoff(b, g, lane, parent):
    """g is the target stage. Only input from the previous visit is the mask
    plus its visible fruit for the two matched substitutions."""
    y = frozenset(parent['answer']['picks'])
    f = frozenset(parent['view']['fruit'])
    replace = (g, lane) in ((2, 'U'), (4, 'V'))
    z = alter(y, f, shuffle_order(b, g-1)) if replace else y
    order = weather(b, g)
    crop = sorted([p for p in order if p not in z][:18])
    require(len(crop) == 18 and not HIDDEN.intersection(crop)
            and not set(crop).intersection(z), 'wrong depletion')
    return crop


def wave(g, completed):
    """Merge only equal panels in the same block and stage BEFORE assignment."""
    require(g in STAGES, 'unknown stage')
    prev = {}
    for record in completed.values():
        c = record['case']
        if c['gen'] != g-1:
            continue
        for tag in c['tags']:
            require((c['block'], tag) not in prev, 'duplicate ancestry')
            prev[c['block'], tag] = record
    reps = {}
    for b in BLOCKS:
        model, fee = allocation(b, g)
        unique = {}
        for tag in TAGS:
            if g == 1:
                crop = list(origin()[int(tag[0])-3])
            else:
                require((b, tag) in prev and len(prev) == 12, 'missing previous stage')
                crop = handoff(b, g, tag[1], prev[b, tag])
            name = unique.setdefault(tuple(crop), tag)
            if (b, name) not in reps:
                reps[b, name] = dict(id=f'{b:02}-{g}-{name}', gen=g, block=b, model=model,
                                     tags=[], view=dict(cost=fee, fruit=crop))
            reps[b, name]['tags'].append(tag)
    return [reps[key] for key in ordering(g) if key in reps]


def derive(case, info):
    require(set(info) == {'seq','try','end','see','reject'} and type(info['seq']) is int
            and 1 <= info['seq'] <= 32 and isinstance(info['try'], list)
            and type(info['see']) is int and 1 <= info['see'] <= 12
            and type(info['reject']) is int and info['reject'] >= 0
            and info['see']+len(info['try']) <= 12, 'invalid visit counters')
    v = case['view']
    attempts = [check.independent(expr, v) for expr in info['try']]
    end = info['end']
    answer = check.independent(end, v) if end is not None else dict(picks=[], n=0, score=0)
    return dict(case=case, view=v, info=info, tests=attempts, answer=answer,
                s=score(answer['picks']))


def route(history, b, g, tag):
    found = [t for t in history.values() if t['case']['block'] == b and
             t['case']['gen'] == g and tag in t['case']['tags']]
    require(len(found) == 1, 'missing or nonunique location')
    return found[0]


if __name__ == '__main__':
    print(dump(parameters()))
