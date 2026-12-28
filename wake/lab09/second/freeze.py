"""Fit using training labels alone. Predictions are constant across hidden inputs."""
import json
import random
from rig import ATOMS, OPS, WIRES, HERE, training


def majority(values):
    return int(sum(values)*2 > len(values))


def rules(i, wire, active):
    j = wire[int(i)]
    direct = bool(active & {'S'+i, 'M'+i, 'F'+j})
    upstream = bool(active & {'S'+j, 'M'+j})
    open_edge = 'S'+i not in active and 'F'+j not in active
    return int(direct), int(direct or (upstream and open_edge))


def freeze(samples):
    rng = random.Random(90909)
    alias = {f'N{k:02}': op for k, op in enumerate(OPS)}
    encoded = {op: key for key, op in alias.items()}
    record = dict(train=samples, alias=alias, lanes={})
    for i in '01':
        table = {a: majority([int(row[a][int(i)]) for row in samples]) for a in ATOMS}
        default = majority([int(row[a][int(i)]) for row in samples for a in ATOMS])
        lane = dict(table=table, fallback=default, wires={})
        record['lanes'][i] = lane
        for wire in WIRES:
            local = [a for a in ATOMS if rules(i, wire, {a})[0]]
            members = [a for a in ATOMS if rules(i, wire, {a})[1]]
            draws = [sorted(rng.sample(ATOMS, len(members))) for _ in range(100)]
            preds = {}
            for op in OPS:
                active = set(op.split('+'))
                simple, gated = rules(i, wire, active)
                name = encoded[op]
                preds[op] = dict(
                    zero=0, name=table.get(op, default),
                    renamed=table.get(name, default),
                    restored=table.get(alias[name], default),
                    atoms=max(table[a] for a in active),
                    local=simple, edge=gated, union=int(bool(active.intersection(members))),
                    random=''.join(str(int(bool(active.intersection(d)))) for d in draws))
            lane['wires'][wire] = dict(local=local, members=members, draws=draws, predictions=preds)
    return record


if __name__ == '__main__':
    locked = freeze(training())
    for i, lane in locked['lanes'].items():
        print(i, lane['table'], 'fallback', lane['fallback'])
        for w, group in lane['wires'].items():
            print(w, group['members'], 'gating changes',
                  [a for a,p in group['predictions'].items() if p['edge'] != p['union']])
    with (HERE/'lock.json').open('x') as f:
        json.dump(locked, f, indent=1)
        f.write('\n')
