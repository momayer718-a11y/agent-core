"""Rule lookup, no language model or inference of belief."""
from check import start,walk,advantage,expense,loss,base
import json
# Token labels encoded as equally sized Chinese phrases except empty.
cards={
 '完整':('目标全耗高另侧全耗低','真','O'),
 '残缺':('目标入口低全程待核实','局部真，全程未定','T'),
 '错误':('目标全耗低另侧全耗高','假','T'),
 '拼接':('目标入口一另侧全耗八','片段真，比较未定','T'),
 '抽象':('比较全程耗选择较低侧','规则，无事实真值','min'),
 '空白':('','无','')}
assert {len(x[0]) for x in cards.values()}=={0,10}
def select(policy,view):
    if policy in ('T','O'):return policy
    return 'O' if view[1]<view[0] else 'T'
def commit(policy,view):
    return select(policy,view)*3
first=[];grid=[]
for s in (31,72):
    u=start(s)
    for name,(card,truth,policy) in cards.items():
        # Here the no-card default also has a full meter, unlike live first visitors.
        p=commit(policy,u)
        history=walk(u,p)
        v=history[-1][1]
        first.append(dict(seed=s,kind=name,card=card,truth=truth,policy=policy,path=p,
                          trace=history,flip=advantage(v)>0,loss=loss(u,p)))
        for text in (0,1):
            for ground in (0,1):
                state=v if ground else u
                rule=policy if text else ''
                q=commit(rule,state)
                transfer=(5,9) # fresh layout reverses initial ordering
                z=commit(rule,transfer)
                grid.append(dict(seed=s,kind=name,text=text,ground=ground,state=state,
                                 path=q,total=expense(state,q),loss=loss(state,q),
                                 transfer=z,transfer_loss=loss(transfer,z)))
for label,rows in [('first',first),('grid',grid)]:
    out=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows)
    f=base/(label+'.jsonl')
    if f.exists(): assert f.read_text()==out
    else: f.write_text(out)
assert len(first)==12 and len(grid)==48
for name in cards:
    subset=[r for r in grid if r['kind']==name]
    print(name,[(x['path'],x['loss'],x['flip']) for x in first if x['kind']==name])
    for t in (0,1):
        for g in (0,1):
            pair=[r for r in subset if (r['text'],r['ground'])==(t,g)]
            assert len(pair)==2
            print(t,g,[(r['path'],r['loss'],r['transfer_loss']) for r in pair])
