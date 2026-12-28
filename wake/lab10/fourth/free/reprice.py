"""Hold actual actions and the same physical opening fixed, changing only rates."""
from starts import SEEDS,mapping,require
from contrasts import cells
from meter import record
from verify_free import charge


def reprice(openings,rows,states,prices):
    start=cells(openings)
    end=cells(states)
    for seed in SEEDS:
        for g in (2,3):
            for a,b in ('RL','LR','ZB','BZ'):
                first,other=start[seed,g,a],start[seed,g,b]
                require(first['world']==other['world'],'counterfactual initial state')
                src,dst=end[seed,g,a],end[seed,g,b]
                row=rows[src['slot']-1]
                res=record(other,dict(row,slot=dst['slot']))
                require(all(res[k]==src[k] for k in
                        ('rush','readings','world','bad','good','other','moved','waste')),
                        'untargeted change')
                check=charge(g,b,mapping(seed),src['world']['pos'],row['calls'][-1][1:])
                require(check==(res['travel'],src['waste'],src['good']),'counterfactual bill')
                minimum=prices[dst['slot']-1]['minimum']
                value=res['travel']+res['moved']+res['waste']
                require(value>=minimum,'minimum')
                yield dict(seed=seed,g=g,direction=a+b,from_slot=src['slot'],to_slot=dst['slot'],
                           before=src['moved']+src['travel']+src['waste'],repriced=value,
                           minimum=minimum,gap=value-minimum,identical_rush=src['rush']==dst['rush'],
                           identical_tests=src['cuts']==dst['cuts'])
