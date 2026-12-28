"""Exploratory diagnostic of partial, signed effects on the same unseen inputs."""
import json
from device import SEEDS, PINS, PARTS, ROOT, evaluate, unseen, dump
from study import parent, final


def pairs(seed, word):
    support=set()
    hidden=set(unseen(seed))
    for x in hidden:
        for j,pin in enumerate(PINS):
            y=x^(1<<(5-j))
            if y not in hidden or y<=x: continue
            a,b=word>>x & 1, word>>y & 1
            if a!=b: support.add((pin,x,y,a,b))
    return support


def counts(group):
    return {k:n for k in PINS if (n:=sum(r[0]==k for r in group))}


def repeated(group):
    return [k for k,n in counts(group).items() if n>=3]


def check_segments(seats):
    results={}
    for s in SEEDS:
        lineage=[seats[parent(s,g)] for g in range(1,5)]
        chain=[pairs(s,int(final(r)['word'],16)) for r in lineage]
        rows=[]
        for j in range(1,4):
            row=lineage[j]
            prior=chain[j-1]
            shared=prior & chain[j]
            idle={k:prior & pairs(s,w) for k,w in evaluate(row['start']).items()}
            other=set().union(*(v for k,v in idle.items() if k in PARTS))
            rows.append(dict(slot=row['slot'],old=counts(prior),old_unchanged=counts(shared),
                signs=[list(t) for t in sorted(shared)],
                circuit_residue={k:counts(v) for k,v in idle.items() if v and k in PARTS},
                bare_contact={k:counts(v) for k,v in idle.items() if v and k in PINS},
                after_three=repeated(shared),new_vs_installed=repeated(shared-other),
                two_round=counts(shared & chain[j-2]) if j>=2 else None))
        results[str(s)]=dict(steps=rows,all_rounds=counts(set.intersection(*chain)))
    return results


if __name__=='__main__':
    seats={r['slot']:r for r in map(json.loads,(ROOT/'seats.jsonl').read_text().splitlines())}
    data=check_segments(seats)
    for s, item in data.items():
        for t in item['steps']:
            print(s, t['slot'],t['old_unchanged'],t['circuit_residue'],t['bare_contact'],
                  t['after_three'],t['two_round'])
    dump(ROOT/'fragments.json',data)
