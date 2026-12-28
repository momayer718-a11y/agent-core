"""Physical tests of the two readouts. No extra visitors."""
from itertools import permutations
from starts import (BLADES,DIES,SIZE,V,mapping)
from meter import decode,partners
from probes import perturb


def physical(states):
    for r in states:
        w,m,g=r['world'],mapping(r['seed']),r['g']
        for kind,item,p in [('unchanged','',w),*perturb(w,m)]:
            both=decode(p,m,g)
            d,c=both['direct'],both['mixed']
            yield dict(slot=r['slot'],kind=kind,item=item,
                       direct=[d['h'],d['w'],d['same_true'],d['usable']],
                       mixed=[c['h'],c['w'],c['same_true'],c['usable']])


def ambiguity(states):
    for r in states:
        if r['arm'] not in 'LB':
            continue
        w,m,g=r['world'],mapping(r['seed']),r['g']
        p=w['pos']
        pairs=[k+j for k in BLADES for j in DIES if p[k]==p[j]!='x']
        same={j:j for j in DIES}
        possible=[]
        for code in (same,partners(g),partners(5-g)):
            possible.append({lengths for lengths in permutations(V) if
                   all(lengths[BLADES.index(k)]==SIZE[code[j]] for k,j in pairs)})
        alt=decode(w,m,5-g)['mixed']
        yield dict(slot=r['slot'],pairs=pairs,using_other_order=alt,
                   candidates=list(map(len,possible)),union=len(set.union(*possible)))
