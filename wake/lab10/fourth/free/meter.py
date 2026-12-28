"""Same movements and rules as the original workshop, with item-specific charges."""
from starts import (BLADES,SIZE,DIES,ORDERS,TOOLS,apply,begin,links,mapping,distance,require)


def receipt(d,m,g,rates):
    _,demand,jobs=ORDERS[g]
    p=d['world']['pos']
    hit=sum(m[k]==v for k,v in zip(d['rush'],demand))
    fee=12*(4-hit) if d['rush'] else 0
    travel=raw=waste=0
    items=[]
    for (k,j),(v,n),factor in zip(d['ship'],jobs,rates):
        amount=m[k]+SIZE[j]
        units=n*distance(p[k],p[j])
        raw+=units
        travel+=units*factor
        waste+=20*n*(amount!=v)
        items.append(dict(tools=k+j,length=amount,ok=amount==v,travel=units*factor))
    measure=len(d['probes'])*4
    rest=measure+d['moved']+waste+fee
    return dict(hit=hit,rush_fee=fee,measure=measure,moved=d['moved'],travel=travel,
                unscaled=raw,waste=waste,other=rest,total=rest+travel if d['ship'] else None,
                good=sum(item['ok'] for item in items),items=items)


def partners(g):
    mixed={v for v,n in ORDERS[g][2] if v not in (4,8,14,22)}
    choices={}
    for j,v in SIZE.items():
        k,=[k for k in DIES if v+SIZE[k] in mixed]
        choices[j]=k
    return choices


def decode(w,m,g):
    p=w['pos']
    partner=partners(g)
    paired={k:SIZE[partner[next(j for j in DIES if SIZE[j]==v)]] for k,v in m.items()}
    def count(d):
        return dict(d,same_true=sum(p[a]==p[b] for a,b in d['right']))
    return {'direct':count(links(w,m)),'mixed':count(links(w,paired))}


def record(o,row):
    i=o['slot']
    s,g,a=o['seed'],o['g'],o['arm']
    require(type(row['slot']) is int and row['slot']==i and set(row)==
            {'slot','returned','sealed','errors','calls'},'seat or schema')
    require(type(row['calls']) is list and type(row['errors']) is int and
            row['returned'] is True and row['sealed'] is True,'return or seal')
    m=mapping(s)
    before=decode(o['world'],m,g)
    d=begin(o['world'])
    touched=set()
    cuts=[]
    bad=[]
    outputs=[]
    for num,cmd in enumerate(row['calls'],1):
        require(type(cmd) is list and all(type(x) is str for x in cmd),'arguments')
        if not apply(d,cmd):
            bad.append(num)
        elif cmd[0]=='cut':
            cuts.append(''.join(cmd[1:]))
            outputs.append([m[k] for k in cmd[1:]])
        elif cmd[0]=='put':
            touched.update(cmd[1::2])
    require(d['sealed'] and d['errors']==row['errors']==len(bad),'invalid receipt')
    end=decode(d['world'],m,g)
    bill=receipt(d,m,g,o['rates'])
    used={item['tools'] for item in bill['items'] if item['ok']}
    changes={}
    for mode in ('direct','mixed'):
        r=set(end[mode]['right'])
        delta=r-set(before[mode]['right'])
        changes[mode]=dict(added=sorted(delta),used_new=sorted(used & delta),
                          used=sorted(used & r))
    old,newer,fake=o['old'],o['newer'],o['false_pair']
    def select(pair):
        return d['rush'][ORDERS[g][1].index(SIZE[pair[1]])] if d['rush'] else None
    rushchoices={name:select(pair) for name,pair in [('old',old),('newer',newer)]}
    def correct(pair):
        return pair in used
    at_end=old in end['direct']['right']
    return dict(slot=i,seed=s,g=g,arm=a,parent=o['parent'],status=d['status'],
                rush=d['rush'],choices=rushchoices,
                old_hit=select(old)==old[0],newer_hit=select(newer)==newer[0],
                followed_error=select(fake)==fake[0],cuts=cuts,readings=outputs,
                skipped=''.join(k for k in BLADES if k not in d['probes']),
                bad=bad,world=d['world'],start=before,end=end,changes=changes,
                old_back=old in changes['direct']['added'],old_readable=at_end,
                old_untouched=at_end and not touched.intersection(old),
                fake_intact=d['world']['pos'][fake[0]]==d['world']['pos'][fake[1]]!='x',
                old_product=correct(old),new_product=correct(newer),**bill)


def build(initial,rows,n):
    require(len(initial)==48 and len(rows)==n and 1<=n<=48,'missing or duplicate')
    return [record(o,r) for o,r in zip(initial,rows)]
