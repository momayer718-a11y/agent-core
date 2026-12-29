"""Physical holes and wrong marks, once. No interrupted reading changes the law."""
from collections import Counter,defaultdict
from rings import D,TRIPLES,Press,read,table,readout,endtype,group_list,transform

ARMS=(5,6,7)
LABELS='ERVwvzxo?'
END='firstEnd period cycle verdict blanks blocks'


def change(h,j,c):
    return h[:j]+c+h[j+1:]


def missing(h,mask):
    return ''.join('.' if (mask>>i)&1 else a for i,a in enumerate(h))


def runlen(h):
    return min(8,max(map(len,''.join('.' if a=='.' else ' ' for a in h+h).split(' '))))


def grade(goal,cycle):
    if not cycle:
        return '?'
    if cycle==[goal]:
        return 'E'
    old=readout(goal)
    assert old in 'ST'
    new=endtype(cycle)
    if new in 'ST':
        return 'R' if old==new else 'V'
    if new in ('+','-'):
        return 'w' if (new=='+')==(old=='S') else 'v'
    return {'zero':'z','stop':'x','other':'o'}[new]


def outcome(machine,h,goal):
    path,t,v=machine.path(h)
    labels=Counter(readout(x) for x in path)
    if t is None:
        return (len(path),'-',v,'?',labels['B'],labels['X'])
    y=path[t:]
    return t,len(y),','.join(y),grade(goal,y),labels['B'],labels['X']


def source():
    for r in read('rings2'):
        if r['endings'][4] in 'ST':
            assert len(set(r['endings'][4:7]))==len(set(r['phase'][4:7]))==1
            h=r['h']
            goal=transform(D,int(r['phase'][4]),1 if r['endings'][4]=='S' else -1)
            yield h,goal


def clean(presses,h,goal):
    paths=[q.path(h) for q in presses]
    path,t,v=paths[0]
    assert all(item==paths[0] for item in paths)
    assert t==len(path)-1 and path[-1]==goal==v
    assert all('.' not in u for u in path)
    return path


def stable():
    items=[]
    for g,code in group_list():
        q=Press(code)
        for mask in range(256):
            h=missing(D,mask)
            items.append((g,'gap',mask,h,h.count('.'),runlen(h),'-',*outcome(q,h,D)))
        for j in range(8):
            for amount in range(1,8):
                h=change(D,j,D[(j+amount)%8])
                items.append((g,'mark',j,h,0,0,amount,*outcome(q,h,D)))
    assert len(items)==4368
    return items


def compare_tables(codes):
    entries=[]
    for i,t in enumerate(TRIPLES):
        cells=[codes[g][i] for g in ARMS]
        if '.' not in t:
            assert len(set(cells))==1 and cells[0]!='.'
        if len(set(cells))>1:
            assert t.count('.')==1 and len(set(cells))==3
            entries.append((t,*cells))
    assert len(entries)==80
    return entries


def histories():
    arms=dict(group_list())
    ps=[Press(arms[g]) for g in ARMS]
    seen=Counter()
    fields=defaultdict(list)
    ends=[]
    for h,goal in source():
        path=clean(ps,h,goal)
        last=len(path)-1
        flags=Counter()
        for age,board in enumerate(path):
            for j in range(8):
                y=change(board,j,'.')
                for g,q in zip(ARMS,ps):
                    result=outcome(q,y,goal)
                    seen[g]+=1
                    flags[g,result[3]]+=1
                    fields[g].append((h,age,last,board,j,goal,*result))
        for g in ARMS:
            assert sum(flags[g,k] for k in LABELS)==8*len(path)
            ends.append((h,g,goal,last,8*len(path),*(flags[g,k] for k in LABELS)))
    assert len(ends)==596*3 and len(set(seen.values()))==1
    return fields,ends


def tables():
    data=compare_tables(dict(group_list()))
    records,ends=histories()
    result={'differ.tsv':table('input g5 g6 g7',data),
            'broken.tsv':table('g test index damaged holes longest shift '+END,stable()),
            'families.tsv':table('h g goal last forks exact phase reversed same other zero stop mixed cut',ends)}
    for g,seq in records.items():
        result[f'age{g}.tsv']=table('h age last current site goal '+END,seq)
    return result
