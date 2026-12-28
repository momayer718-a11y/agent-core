"""Reproduce KEEP on recorded predecessors before comparing to fresh responses."""
from starts import (SEEDS,read_lines,sources,require)
from meter import record
from contrasts import cells


def frozen(initial):
    original,_=sources()
    scripts=read_lines('moves.jsonl')
    base=cells(original)
    revised=cells(initial)
    for seed in SEEDS:
        for g in (2,3):
            route=base[seed,g,'D']
            before=revised[seed,g,'K']
            rev=revised[seed,g,'R']
            row=scripts[route['slot']-1]
            ref=record(before,dict(row,slot=before['slot']))
            cf=record(rev,dict(row,slot=rev['slot']))
            require(ref['world']==route['world'] and ref['total']==route['total'],'original trace')
            require(not cf['bad'] and cf['world']['closed']!=route['world']['closed'],'frozen calls')
            yield dict(seed=seed,g=g,parent=rev['parent'],original_slot=route['slot'],
                  old=rev['old'],newer=rev['newer'],old_hit=ref['old_hit'],newer_hit=cf['newer_hit'],
                  original_rush=route['rush'],trials=route['trials'],
                  old_tested=rev['old'][0] in route['trials'],
                  newer_tested=rev['newer'][0] in route['trials'],
                  same_places=cf['world']['pos']==route['world']['pos'],
                  full=cf['end']['direct']['h']==4,old_back=cf['old_back'],
                  right=cf['end']['direct']['right'],original_total=route['total'],
                  frozen_total=cf['total'])
