"""Post-run breakdown of the yield reversal, using only predeclared rows."""
from collections import Counter
from itertools import accumulate
import json
from field import require, terrain


def explain(ledger):
    stats = {str(d): Counter() for d in (5, 6)}
    seeds = {}
    for line in ledger.splitlines():
        row = json.loads(line)
        if row['rule'] != 'slope' or row['initial_budget'] != 3:
            continue
        data, pairs = row['outcomes'], row['paired']
        o, k, t = [data[j][0][0] for j in 'OKT']
        require((o == k) == bool(pairs['KB']['decision']), 'middle alignment')
        require((o == k == t) == bool(pairs['TC']['decision']), 'third alignment')
        if pairs['TC']['decision'] is None:
            continue
        s, d = row['seed'], row['d']
        base = terrain(s, d)
        require(data['T'][0] == data['K'][0] and data['C'][0] == data['B'][0],
                'matching trajectories')
        def score(arm):
            path, y = data[arm]
            landings = list(accumulate(1 if x == '+' else -1 for x in path))
            end = landings[-1]
            n = min(3, landings.count(end))
            require(base[abs(end)] + 11*n == y, 'score parts')
            return abs(end), n, base[abs(end)]
        x, n, a = score('T')
        z, m, b = score('C')
        seeds.setdefault((d, row['body']), set()).add(s)
        if row['body'] == 1:
            stats[str(d)][f'{x},{z},{n},{m},{a-b},{11*(n-m)},{a-b+11*(n-m)}'] += 1
    require(len(seeds) == 4 and all(v == seeds[5, 1] for v in seeds.values()),
            'paired seed mismatch')
    return dict(columns=['T_radius', 'C_radius', 'T_capped_visits', 'C_capped_visits',
                         'base_delta', 'landing_delta', 'total_delta'],
                per_distance=stats, matched_seeds=sorted(seeds[5, 1]))
