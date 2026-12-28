import json
from collections import Counter
from pathlib import Path

rows = [json.loads(s) for s in Path(__file__).with_name('cases.jsonl').read_text().splitlines()]
print("clock graph hits known copy direct clock_ok key_ok perfect multi_map multi_graph conflict worst_seed worst_graph worst_hits")
for c in range(3):
    for b in (None,0,1):
        r = [x for x in rows if x['c']==c and b in (None,x['b'])]
        w = min(r,key=lambda x:x['hits'])
        print(c,b,*(sum(x[k] for x in r) for k in ('hits','known','copy','direct')),
              sum(x['clock']==c for x in r),sum(x['guess']==x['key'] for x in r),
              sum(x['hits']==42 for x in r),sum(x['fits']>1 for x in r),
              sum(x['graphs']>1 for x in r),sum(bool(x['conflicts']) for x in r),
              w['seed'],w['b'],w['hits'])
    print('graphs/conflict count/clock count',Counter((x['graphs'],len(x['conflicts']),len(x['clocks'])) for x in rows if x['c']==c))
    print('all imperfect cases',[(x['seed'],x['b'],x['hits']) for x in rows if x['c']==c and x['hits']!=42])
