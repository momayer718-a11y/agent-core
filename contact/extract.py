"""Read only the synthetic predecessor and only retain unlabelled 16-position sets."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import random
import sqlite3
import sys

from .port import dump, valid
from .world import ISLES, SITES, goals


def load(old):
    p = old/'drift/private/live.sqlite'
    digest = sha256(p.read_bytes()).hexdigest()
    valid(f'{digest}  drift/private/live.sqlite' in (old/'SHA256SUMS').read_text().splitlines(), 'predecessor')
    with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as db:
        rows = {(i,g,a):(json.loads(v),json.loads(z)) for i,g,a,v,z in db.execute(
            'SELECT island,phase,arm,input,result FROM decisions')}
    valid(len(rows)==144, 'incomplete predecessor')
    history=[]
    for i in ISLES:
        names = {g:random.Random(f'mosaic-v1|drift|{i}|{g}|addresses').sample(SITES,16)
                 for g in 'pr'}
        item = {}
        for a in 'XYM':
            panel, chosen = rows[i,'p',a]
            if a != 'M':
                k = 'XY'.index(a)
                known = {x[k]:x[-1] for x in panel['surface'] if x[-1]!='·'}
                valid(len(known)==2, 'two labels')
                target = sorted(p for p,x in zip(names['p'],panel['surface'],strict=True)
                                if known[x[k]] == panel['want'])
                t = 'good' if k==(i//4)%2 else 'other'
                item[t] = target
                key = 'T' if t=='good' else 'F'
            else:
                key = 'M'
            item[key] = sorted(names['p'][q-1] for q in chosen)
            for g in 'fs':
                obs, out = rows[i,g,a]
                holes = sorted(p for p,x in zip(names['r'],obs['table'],strict=True) if x[-1]=='·')
                valid(holes == item[key], 'recording does not match observed gaps')
                item[key+g] = sorted(names['r'][q-1] for q in out)
        valid(all(len(x)==len(set(x))==8 for x in item.values()), 'bad memory')
        history.append(item)
        axes = goals(history,i)
        valid(len({tuple(p in t for t in axes) for p in SITES})==16, 'four independent features')
    return history


if __name__ == '__main__':
    with Path(sys.argv[2]).open('x') as f:
        f.write(dump(load(Path(sys.argv[1]).resolve()))+'\n')
