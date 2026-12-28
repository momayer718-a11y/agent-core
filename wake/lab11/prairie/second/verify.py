"""Deterministic replay. No writes, including when printing generated data."""
from itertools import permutations
from pathlib import Path
from random import Random
import json
import sys

routes = [''.join(p) for p in permutations('1234567')]


def edges(s):
    return {int(a)*8+int(b) for a, b in zip('0'+s, s+'0')}


arcs = {s: edges(s) for s in routes}


def draws(rng, n):
    def birth():
        return ([rng.randrange(24) for _ in range(6)], rng.randint(1, 6),
                rng.randrange(4), rng.sample(range(7), 2))
    return [[birth() for _ in range(20)] for _ in range(n)]


def evolve(start, score, tape, mode='normal'):
    pop = start[:]
    seen = set()
    trace = []
    for turn in range(len(tape)+1):
        assert len(pop) == 24 and all(s in arcs for s in pop)
        seen.update(pop)
        ranked = sorted(pop, key=score.get, reverse=True)
        trace.append(score[ranked[0]])
        if turn == len(tape):
            break
        new = ranked[:4]
        for ids, k, chance, (i, j) in tape[turn]:
            a, b = [max((pop[t] for t in group), key=score.get)
                    for group in (ids[:3], ids[3:])]
            child = list(a if mode == 'copy' else
                         a[:k]+''.join(c for c in b if c not in a[:k]))
            if chance == 0 and mode != 'fixed':
                child[i], child[j] = child[j], child[i]
            new.append(''.join(child))
        pop = new
    assert trace == sorted(trace)
    return ranked, seen, trace


def trial(seed):
    rng = Random(seed)
    maps = [[rng.randrange(10) if i % 9 else 0 for i in range(64)]
            for _ in range(2)]
    islands = []
    for m in maps:
        score = {s: sum(m[e] for e in es) for s, es in arcs.items()}
        islands.append(evolve(rng.choices(routes, k=24), score, draws(rng, 12)))
    (src, left, _), (dst, right, _) = islands
    guests, hosts = src[:4], dst[:20]
    past = left | right
    best = max(map(score.get, past))
    cap = max(score.values())
    tape = draws(rng, 24)
    arms = {}
    for mode in ('normal', 'closed', 'fixed', 'copy'):
        start = dst if mode == 'closed' else hosts+guests
        final, _, trace = evolve(start, score, tape, mode)
        winner = final[0]
        assert trace[-1] <= cap and (trace[-1] <= best or winner not in past)
        arms[mode] = dict(route=winner, trace=trace, event=trace[-1] > best)
    return dict(seed=seed, maps=maps, source=src, local=dst, history=best,
                cap=cap, arms=arms)


def lines():
    for seed in range(22000, 22256):
        yield json.dumps(trial(seed), separators=(',', ':'))+'\n'


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions')
    if sys.argv[1:] == ['--emit']:
        sys.stdout.writelines(lines())
    else:
        with Path(__file__).with_name('data.jsonl').open('rb') as f:
            for i, line in enumerate(lines()):
                assert f.readline() == line.encode(), 22000+i
            assert not f.read(1)
        from audit import audit
        audit()
        print('OK 256 seeds, 1024 arms')
