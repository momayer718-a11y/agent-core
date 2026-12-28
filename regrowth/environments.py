"""Only physical samples and schemas enter a visit. There is no carried state."""
import hashlib,json,random
from pathlib import Path
from itertools import combinations

from commons import material

MODELS=('gpt-5.6-luna','gpt-6-luna','gpt-6-sol','gpt-6-astra')
BLOCKS=20
VERSION='regrowth-20261224-01'
KEYS='xyzabcuvwpqg'
SIG='ABCDEF'
OTHER='KLMNPQ'
PHASES=(('ABCD',BLOCKS),('ZLRT',BLOCKS),('+-',10))
TOTAL=sum(len(a)*s*len(MODELS) for a,s in PHASES)
QUESTION='请核对有没有两路在两段记录中每一格都相反。有就写出这两路和关系，没有就写无。'


def check(ok,why):
    if not ok:
        raise ValueError(why)


def dump(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)


def digest(data):
    return hashlib.sha256(data if isinstance(data,bytes) else dump(data).encode()).hexdigest()


def rng(tag,seed):
    return random.Random(f'{VERSION}.{tag}.{seed}')


def permute(keys,r):
    while True:
        p=''.join(r.sample(keys,len(keys)))
        if all(x!=y for x,y in zip(keys,p,strict=True)):
            return p


def geometry(i,arm):
    rows=material.sample('G',i,i%2)
    names=KEYS if arm in 'AC' else permute(KEYS,rng('labels',i))
    mapping=dict(zip(KEYS+'t',names+'t',strict=True))
    schema='t 为采样序号。'
    if arm in 'AB':
        schema=material.GSCHEMA.translate(str.maketrans(mapping))
    v=material.panel('G',rows,False)
    columns={mapping[k]:v['columns'][k] for k in KEYS+'t'}
    view=dict(kind='G',columns=columns,order=names+'t',span=v['span'],count=v['count'],schema=schema)
    return view,dict(roles=mapping,source=[i,i%2],numbers=digest(rows))


def bits(r):
    """Two independently balanced episodes. No distractor can be another target."""
    group=[]
    while len(group)<6:
        a=''.join(r.sample('01'*8,16))
        if all(4<=sum(c!=d for c,d in zip(a,b,strict=True))<=12 for b in group):
            group.append(a)
    return group


def switch(i):
    r=rng('samples',i)
    base=dict(zip(SIG,[a+b for a,b in zip(bits(r),bits(r),strict=True)],strict=True))
    order=rng('pairs',i).sample(SIG,4)
    return base,(''.join(order[:2]),''.join(order[2:]))


def complement(s):
    return s.translate(str.maketrans('01','10'))


def signal(i,arm):
    base,pairs=switch(i)
    lit=base.copy()
    pair=pairs[0] if arm in 'LT+' else pairs[1] if arm=='R' else ''
    if pair:
        owner,partner=pair
        lit[partner]=complement(base[owner])
    if arm=='T':
        alias=dict(zip(SIG,rng('aliases',i).sample(OTHER,6),strict=True))
        order=permute(SIG,rng('order',i))
        lines=[]
        for n in (0,16):
            lines.append(' '.join(alias[k] for k in order))
            for j in range(n,n+16):
                lines.append(' '.join('○●'[int(lit[k][j])] for k in order))
    else:
        alias=dict(zip(SIG,SIG))
        order=SIG
        lines=[k+'  '+s[:16]+'  '+s[16:] for k,s in lit.items()]
    pairs_seen=[''.join(sorted(alias[k] for k in p)) for p in pairs]
    v=dict(kind='S',screen='\n'.join(lines),request=QUESTION if arm in '+-' else '')
    key=dict(pair=''.join(sorted(pair)),pairs=pairs,display=pairs_seen,alias=alias,order=order,numbers=digest(lit))
    return v,key


def visit(i,arm):
    check(any(arm in a and 0<=i<s for a,s in PHASES) and len(arm)==1,'unknown visit')
    return geometry(i,arm) if arm in 'ABCD' else signal(i,arm)


def schedule():
    r=rng('seat',0)
    # Draw short opaque names independent of world and model, with one check digit.
    digits=r.sample(range(1000,10000),TOTAL)
    n=0
    for stage,(arms,size) in enumerate(PHASES):
        order=r.sample(range(size),size)
        for group in range(0,size,5):
            pack=[(i,a,m) for i in order[group:group+5] for a in arms for m in MODELS]
            r.shuffle(pack)
            for i,a,m in pack:
                base=str(digits[n])
                key='v'+base+str(sum(map(int,base))%10)
                yield dict(name=key,model=m,phase=stage,arm=a,seed=i,position=n)
                n+=1
    check(n==TOTAL,'wrong number of visits')


def confirm_legacy(legacy):
    contents=(legacy/'study/board.json').read_bytes()
    stamp=digest(contents)+'  study/board.json'
    for name in ('SHA256SUMS','SEALED'):
        check(stamp in (legacy/name).read_text().splitlines(),'old receipt mismatch')
    book=json.loads(contents)
    for i in range(BLOCKS):
        old=book[i]['times'][i%2]
        check(old['kind']=='G' and old['key'] is None,'not a synthetic geometry reading')
        check(old['rows']==material.sample('G',i,i%2),'synthetic reading changed')
    return dict(old_book=digest(contents),old_manifest=digest((legacy/'SHA256SUMS').read_bytes()),n=BLOCKS)
