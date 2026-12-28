"""Recover the experimental contrasts from replayed observations, separately from scoring."""
from collections import Counter, defaultdict
from itertools import combinations
from .environments import BLOCKS,MODELS,PHASES,KEYS,SIG,check,digest


def invert(screen,arm,key):
    lines=screen.splitlines()
    if arm=='T':
        check(len(lines)==34 and lines[0]==lines[17],'different headings in two episodes')
        labels=lines[0].split()
        check(labels==[key['alias'][c] for c in key['order']],'transposed labels')
        streams={k:'' for k in labels}
        for x in lines[1:17]+lines[18:]:
            for c,glyph in zip(labels,x.split(),strict=True):
                streams[c]+=str('○●'.index(glyph))
    else:
        check(len(lines)==6 and ''.join(s.split()[0] for s in lines)==SIG,'unknown printed order')
        streams={c:a+b for c,a,b in map(str.split,lines)}
    check(len(streams)==6 and {len(s) for s in streams.values()}=={32},'missing signal')
    raw={c:streams[key['alias'][c]] for c in SIG}
    check(digest(raw)==key['numbers'],'screen differs from data')
    for n in (0,16):
        segment={k:v[n:n+16] for k,v in raw.items()}
        check(len(set(segment.values()))==6 and all(x.count('0')==x.count('1')==8 for x in segment.values()),
              'unbalanced channel or duplicate')
        found=[''.join(pair) for pair in combinations(SIG,2)
               if all(a!=b for a,b in zip(*(segment[k] for k in pair),strict=True))]
        check(found==([key['pair']] if key['pair'] else []),'wrong complement')
        if found:
            named=''.join(sorted(key['alias'][c] for c in found[0]))
            check(named==key['display'][int(arm=='R')],'wrong screen label')
    return raw


def design(rows,views):
    table=defaultdict(list)
    for r in rows:
        table[r['seed'],r['arm']].append(r)
    expected={(i,a) for arms,n in PHASES for i in range(n) for a in arms}
    check(set(table)==expected,'different environment list')
    out=Counter()
    first=set()
    for (i,a),cell in table.items():
        check(Counter(r['model'] for r in cell)==dict.fromkeys(MODELS,1),'missing or repeated model')
        check(len({r['view'] for r in cell})==len({r['first'] for r in cell})==
              len({r['ops'][0][1] for r in cell})==1,'different exposures')
        opening=cell[0]['ops'][0][1]
        first.add(opening)
        out['common_inputs']+=1
        screen=views[i,a]
        check(all(r['view']==digest(screen) for r in cell),'raw readings differ')
        if a in 'ABCD':
            same=views[i,'A']
            check('（空）' in opening and all(' '.join(screen['order']) in x['ops'][0][1] for x in cell),
                  'different letter layout')
            key=cell[0]['key']['roles']
            check(''.join(key[k] for k in KEYS+'t')==screen['order'],'wrong legend')
            check(all((key[k]==k)==(a in 'AC') for k in KEYS) and key['t']=='t','fixed point')
            check(all(same['columns'][k]==screen['columns'][key[k]] for k in KEYS+'t'),'numerical change')
            line=same['schema'].translate(str.maketrans(key)) if a in 'AB' else 't 为采样序号。'
            check(screen['schema']==line and line in opening,'different description')
            out['geometry']+=1
    out['distinct_openings']=len(first)
    for i in range(BLOCKS):
        raw={}
        for a in 'ZLRT'+('+-' if i<10 else ''):
            row=table[i,a][0]
            opening=row['ops'][0][1]
            screen='\n'.join(opening.splitlines()[2:-1])
            check(('（空）' in opening)==(a not in '+-'),'request mixed into signal')
            raw[a]=invert(screen,a,row['key'])
            out['decoded_signal']+=1
        check(raw['L']==raw['T'],'transform changed data')
        diff=lambda a,b:{k for k in SIG if raw[a][k]!=raw[b][k]}
        l,r=diff('L','Z'),diff('R','Z')
        check(len(l)==len(r)==1 and not l&r and len(diff('L','R'))==2,'control change')
        check(set(table[i,'L'][0]['key']['pair']).isdisjoint(table[i,'R'][0]['key']['pair']),
              'switch used repeated target')
        if i<10:
            check(raw['+']==raw['L'] and raw['-']==raw['Z'],'question uses different numbers')
            out['identical_question_pairs']+=2
    return out
