"""Post hoc: replay the first receiving generation with parent slot labels."""
from collections import Counter
from random import Random
from pathlib import Path
import json
from verify import routes, draws, evolve, arcs


def probe():
    totals = Counter()
    for line in Path(__file__).with_name('data.jsonl').read_text().splitlines():
        d = json.loads(line)
        r = Random(d['seed'])
        for _ in range(112):
            r.randrange(10)
        for _ in range(2):
            r.choices(routes, k=24)
            draws(r, 12)
        tape = draws(r, 1)
        home = d['local']
        opened = home[:20]+d['source'][:4]
        m = d['maps'][1]
        scores = {s: sum(m[i] for i in arcs[s]) for s in set(home+opened)}
        def parents(pop):
            return [max(group, key=lambda i: scores[pop[i]])
                    for ids, *_ in tape[0] for group in (ids[:3], ids[3:])]
        a, b = parents(opened), parents(home)
        totals['guest_selected'] += any(i >= 20 for i in a)
        totals['parent_route_change'] += any(opened[i] != home[j] for i,j in zip(a,b))
        totals['guest_elite'] += any(i >= 20 for i in sorted(
            range(24), key=lambda i: scores[opened[i]], reverse=True)[:4])
        # Use the same production routine with one generation only.
        def first(pop):
            return evolve(pop, {s: sum(m[i] for i in arcs[s]) for s in routes}, tape)[0]
        totals['ranked_change'] += first(opened) != first(home)
        totals['champion_change'] += d['arms']['normal'] != d['arms']['closed']
    print(totals)


if __name__ == '__main__':
    probe()
