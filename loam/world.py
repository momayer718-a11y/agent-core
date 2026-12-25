"""Only the set actually opened affects the next crop. Everything else is exogenous."""
from hashlib import sha256
import random

VERSION = 'loam-v1'
MODELS = ('gpt-5.6-luna', 'gpt-6-luna', 'gpt-6-sol', 'gpt-6-astra')
ARMS = 'PDSR'
BLOCKS = 32
TOTAL = BLOCKS * 17


def rng(*args):
    return random.Random(':'.join(map(str, (VERSION, *args))))


def original(seed):
    return list(range(100)) if seed % 8 < 4 else sorted(rng('soil', seed).sample(range(100), 18))


def rain(seed, generation):
    return rng('weather', seed, generation).sample(range(100), 100)


def field(seed, generation, arm, opened=()):
    if (generation, arm) == (0, 'F') or arm == 'R':
        return original(seed)
    if arm not in 'PDS' or not 1 <= generation <= 4:
        raise ValueError('invalid branch')
    order = rain(seed, generation)
    if arm in 'PD':
        marked = set(opened)
        order.sort(key=lambda i: (i in marked) != (arm == 'P'))
    return sorted(order[:18])


def key(s, g, a):
    return f'{s+1:02d}-{a}{g}'


def actors(seed, g):
    rotation = rng('models', seed//16).sample(MODELS, 4)
    return rotation[(seed+g) % 4], (seed//8 + seed%4 + g) % 2


def schedule():
    # Opaque entrance names are drawn privately, independently of this public ordering.
    k = 0
    groups = list(range(BLOCKS//8))
    rng('groups').shuffle(groups)
    for block in groups:
        for g in range(5):
            wave = [(i, a) for i in range(8*block, 8*block+8) for a in ('F' if not g else ARMS)]
            rng('wave', block, g).shuffle(wave)
            for s, a in wave:
                model, cost = actors(s, g)
                parent = key(s, g-1, ('F' if g == 1 else a)) if g else None
                yield dict(id=key(s, g, a), seed=s, gen=g, arm=a, model=model,
                           cost=cost, pos=k, parent=parent)
                k += 1


def view(case, opened=()):
    return dict(cost=case['cost'], fruit=field(case['seed'], case['gen'], case['arm'], opened))


def fingerprint(data):
    return sha256(data).hexdigest()
