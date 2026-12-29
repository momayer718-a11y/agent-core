"""Support of the predeclared distance check. The one-opening path suffices."""
from collections import Counter
from basins import travel, distance
from chamber import A,N,csv_text
from ports import DOORS


def closest():
    # Arrival at the second port truncates a one-port excursion in its own cell.
    # If it is reached the minimum is zero either way. Otherwise both paths agree.
    bymask = {}
    masks = []
    for i in range(N):
        mask = 0
        for _,cell,*_ in travel(i,A,(A,)):
            mask |= 1<<cell
        masks.append(mask)
        if mask not in bymask:
            sites = [c for c in range(16) if mask>>c&1]
            bymask[mask] = {b:min(distance(b//4,c) for c in sites) for b in DOORS}
    return {b:bytes(bymask[m][b] for m in masks) for b in DOORS}


def pack(b,table,detail,closest_row):
    groups = [Counter() for _ in range(3)]
    for i,(_,j,*_,pos,neg) in enumerate(detail[1:]):
        c = groups[min(2,closest_row[i])]
        c['n'] += 1
        if table[A][i][0]>32:
            continue
        c['on'] += 1
        cold = table[b][i][0]
        hot = table[b][j][0]
        c['cold_late'] += cold>32
        c['gain'] += cold>32>=hot
        c['loss'] += hot>32>=cold
        c['long_gain'] += pos>=3
        c['long_loss'] += neg>=3
    return [(b,k,*(c[key] for key in HEADER[2:])) for k,c in enumerate(groups)]


HEADER = ('B','distance','n','on','cold_late','gain','loss','long_gain','long_loss')


if __name__=='__main__':
    from pathlib import Path
    from basins import compare,decompose,responses
    rows = [HEADER]
    dist = closest()
    for b in DOORS:
        table = responses(b)
        detail = compare(b,table,b,decompose(table[b]))[3]
        rows.extend(pack(b,table,detail,dist[b]))
    Path('distance.csv').write_text(csv_text(rows))
    print(csv_text(rows))
