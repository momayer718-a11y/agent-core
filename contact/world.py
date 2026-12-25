"""Experiments are finite and local. Only physical coordinates pass between acts."""
import hashlib
import random

from .port import machine, valid

ISLES = range(16)
PLATES = range(4)
SITES = range(16)
MODELS = ('gpt-5.6-luna', 'gpt-6-luna', 'gpt-6-sol', 'gpt-6-astra')
SEED = 'contact-v1'
THRESHOLD = 6


def rng(*keys):
    return random.Random('|'.join(map(str, (SEED,) + keys)))


def token(key):
    return 'c' + hashlib.sha256(repr((SEED, key)).encode()).hexdigest()[:9]


def order(i, role):
    channel = 'AD' if role in 'AD' else 'C' if role == 'C' else 'B'
    return rng(i, 'positions', channel).sample(SITES, 16)


def owner(role, i, j):
    base = rng('body', i).sample(MODELS, 4)
    offset = 0 if role in 'AD' else 2 if role in 'CR' else 1
    return base[(j + offset) % 4]


def manual_fee(i, role, j):
    if role not in 'AD':
        return 3
    group = rng('manual', i).choice([1,2,3])
    expensive = ((j in (0, group)) == (i % 2 == 0))
    return 4 * int(expensive == (role == 'A'))


def goals(old, i):
    # Unordered material positions. The four interests are orthogonal.
    x, y = [set(old[i][k]) for k in ('good', 'other')]
    z = set(range(0, 16, 2))
    w = set(range(8))
    return (x, y, z, w)


def table(old, i):
    axes = goals(old, i)
    mix = rng(i, 'mix').sample(PLATES, 4)
    signs = rng(i, 'signs').choices((0,1), k=4)
    locs = rng(i, 'locations').sample(PLATES, 4)
    result = []
    for p in SITES:
        a, b, c, d = [int(p in axes[x]) for x in mix]
        lamps = (a, b, int(a == c), int(b == d))
        result.append(''.join(str(int(lamps[j] != signs[j])) for j in locs))
    valid(len(set(result)) == 16, 'ambiguous lamps')
    return result


def positive(old, i, role, j):
    axis = goals(old, i)[j if role in 'AD' else 0]
    if role == 'C' and (i // 2) % 2:
        return set(SITES) - axis
    return axis


def support(i, j, correct):
    plus = rng(i,j,'chalk-plus').sample(sorted(correct),4)
    minus = rng(i,j,'chalk-minus').sample(sorted(set(range(1,17))-set(correct)),4)
    bad = rng(i,j,'chalk-bad').choice(plus + minus)
    return {str(p): '+' if (p in correct) != (p == bad) else '-' for p in plus + minus}


def contacts(i, role, receipt):
    return {order(i, role)[j-1] for j in receipt['picked']}


def touch(pulse, markings, threshold=THRESHOLD):
    # No model, score, goal, tool, rank, ID or tie-break enters this function.
    return {j for j in PLATES if len(pulse & markings[j]) >= threshold}


def marks(data, i, bank):
    return [contacts(i, bank, data[bank,i,j]) for j in PLATES]


def original(old, data, i):
    return touch(set(old[i]['M']), marks(data, i, 'A'))


def successors(old, data, i):
    after = marks(data, i, 'D')
    return {j: sorted(touch(contacts(i,'B',data['B',i,j]), after))
            for j in sorted(original(old, data, i))}


def focal(old, data, i):
    active = original(old, data, i)
    return rng(i,'focal').choice(sorted(active or PLATES))


def donor(i,j):
    return (j + rng(i,'other-tools').randrange(1,4)) % 4


def residual(data, role, i, j):
    if role in 'ADN':
        return None
    bank = 'D' if role == 'C' else 'A'
    k = donor(i,j) if role == 'S' else j
    return data[bank,i,k]['tool']


def setup(old, data, key):
    role, i, j = key
    labels = positive(old, i, role, j)
    layout = order(i,role)
    lamps = table(old,i)
    view = [lamps[p] for p in layout]
    target = [q for q,p in enumerate(layout,1) if p in labels]
    panel = dict(lamps=view, ink=support(i,j,target) if role in 'AD' else {},
                 limit=6 if role in 'AD' else 3, fee=manual_fee(i,role,j),
                 slot=machine(residual(data, role, i, j), view))
    valid(len(target) == 8, 'unbalanced task')
    return panel, target


def roster(old, data, stage):
    if stage == 0:
        batch = [(g,i,j) for i in ISLES for g in 'AD' for j in PLATES]
    elif stage == 1:
        batch = [('B',i,j) for i in ISLES for j in sorted(original(old,data,i))]
    elif stage == 2:
        batch = [('C',i,j) for i in ISLES for j in sorted(set().union(*successors(old,data,i).values()))]
    else:
        valid(stage == 3, 'bad cohort')
        batch = [(g,i,j) for i in ISLES for g in 'BC' for j in PLATES if (g,i,j) not in data]
        batch += [(g,i,focal(old,data,i)) for i in ISLES for g in 'NSR']
    rng('order',stage).shuffle(batch)
    return batch


def utility(receipt, target):
    chosen = set(receipt['picked'])
    hits = len(chosen.intersection(target))
    return 3*(2*hits-len(chosen))-receipt['fee']
