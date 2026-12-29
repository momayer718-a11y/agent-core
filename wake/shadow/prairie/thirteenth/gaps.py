"""Enumerate the dense end by deleting buttons from both panels."""
from collections import Counter
from itertools import combinations, permutations
from math import comb

from census import restore, search
from panel import connected, digits, edges, encode, namings, orbit, row, word_string


def portable_count(n,group):
    if len(group)==1:
        from math import factorial
        return n**n-factorial(n)+1
    seen = set()
    count = 1
    for x in range(n):
        if x in seen:
            continue
        seen.update(p[x] for p in group)
        stabilizer = [p for p in group if p[x]==x]
        count *= sum(all(p[y]==y for p in stabilizer) for y in range(n))
    bijections = sum(all(g[p[x]]==p[g[x]] for g in group[1:] for x in range(n))
                     for p in namings(n))
    return count-bijections+1


def classes(n,k):
    buttons = tuple(permutations(range(n),2))
    seen = set()
    for missing in combinations(buttons,k):
        if any((b,a) in missing for a,b in missing):
            continue
        code = encode(n,set(buttons)-set(missing))
        if code in seen:
            continue
        family,group = orbit(n,code)
        seen.update(family)
        # Conjugating the graph preserves both counts used below.
        yield min(family),len(family),group


def compare(n,k,code,size,base,full):
    buttons = edges(n,code)
    sparse = search(n,buttons)
    if sparse.keys()!=full.keys():
        raise ValueError('lost capacity')
    pairs = Counter((full[f][0],sparse[f][0]) for f in full)
    equal = sum(count for (a,b),count in pairs.items() if a==b)
    if any(a>b for a,b in pairs):
        raise ValueError('impossible improvement')
    extra = max(b-a for a,b in pairs)
    witness = min(f for f in full if sparse[f][0]-full[f][0]==extra)
    stats = row(n,k,code,size,len(full),equal,len(full)-equal,max(a for a,b in pairs),
                max(b for a,b in pairs),extra,digits(witness),
                word_string(restore(full,witness,base)),word_string(restore(sparse,witness,buttons)))
    return stats,[row(n,k,code,a,b,pairs[a,b]) for a,b in sorted(pairs)]


def experiment(verbose=False):
    groups = ['n,removed,code,labeled,automorphisms,portable,full']
    budget = ['n,removed,total,pair_missing,complete,full,classes_complete,classes_full']
    counts = ['n,removed,portable,classes,labeled']
    prices = ['n,removed,code,labeled,effects,equal,slower,max_base,max_new,max_extra,effect,base_word,new_word']
    joint = ['n,removed,code,base_length,new_length,count']
    for n in range(3,7):
        optimum = None
        base = tuple(permutations(range(n),2))
        full = search(n,base)
        for k in range(n-1):
            labeled,types = Counter(),Counter()
            both = complete = winners = 0
            for code,size,group in sorted(classes(n,k)):
                if not connected(n,edges(n,code)):
                    raise ValueError('cut too small')
                portable = portable_count(n,group)
                ok = len(group)==1
                groups.append(row(n,k,code,size,len(group),portable,int(ok)))
                types[portable] += 1
                labeled[portable] += size
                complete += size
                if ok:
                    both += size
                    winners += 1
                    if optimum is None:
                        optimum = k
                    if k==optimum:
                        summary,profile = compare(n,k,code,size,base,full)
                        prices.append(summary)
                        joint.extend(profile)
            if complete!=comb(n*(n-1)//2,k)*2**k:
                raise ValueError('incomplete orbit coverage')
            total = comb(len(base),k)
            budget.append(row(n,k,total,total-complete,complete,both,sum(types.values()),winners))
            counts.extend(row(n,k,v,types[v],labeled[v]) for v in sorted(types))
        if optimum is None:
            raise ValueError('missing path construction')
        if verbose:
            print('Minimum deletions',n,optimum,flush=True)
    return dict(gaps=groups,budget=budget,diversity=counts,price=prices,costs=joint)


if __name__=='__main__':
    print(*experiment()['budget'],sep='\n')
