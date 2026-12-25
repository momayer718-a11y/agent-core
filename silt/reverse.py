"""The odd choice at 13-T is secondary. The formal reference stays unchanged."""
from hashlib import sha256
from pathlib import Path
import sys

from canopy import book as upstream
from loam import book as earlier
from loam.surface import require
from . import book,world as w

HERE=Path(__file__).resolve().parent
OUT=HERE/'results'/'reverse.md'
SHA='10d9d4e57e9e8eb9fcd220800572173e63878ee71e4638a48b111f29ac9e65be'
W={i for i in range(100) if (i%10-2*(i//10)-4)%5==0}
G=book.targets(12)[1]


def diagnose(r):
    a=r['answer']
    v=r['view']
    f=set(v['fruit'])
    q=set(a['picks'])
    counts=tuple(len(f&t) for t in (W,G))
    tag=upstream.detect(r['info']['end'],W,q)
    trial=any(upstream.detect(x['expr'],W,x['picks'])['found'] for x in r['tests'])
    state='整图' if tag['full'] else '片段' if tag['part'] else '只试' if trial else '无'
    dry=W-f
    return dict(state=state,trial=trial,counts=counts,selected=len(q&W),extra=len(q-W),
                holes=(len(q&dry),len(dry)),expr=r['info']['end'] or '放弃')


def past(h):
    require(sha256(upstream.path('13-T').read_bytes()).hexdigest()==SHA,'different original choice')
    origin=h['13-T']
    require(set(origin['answer']['picks'])==W and origin['info']['seq']==72,'different half')
    initial=earlier.replay()
    prior=sorted((r for r in h.values() if r['info']['seq']<72),key=lambda r:r['info']['seq'])
    require(len(initial)==544 and len(prior)==71,'missing base')
    hits=[]
    n=0
    for row in [*initial.values(),*prior,origin]:
        terms=row['tests']+([row['answer']] if row['info']['end'] else [])
        for j,t in enumerate(terms):
            x=set(t['picks'])
            if row is not origin:
                n+=1
                require(not upstream.detect(t['expr'],W,x)['found'],'same support earlier')
            b={(p%10-2*(p//10))%5 for p in x}
            if len(x)==20 and len(b)==1:
                value,=b
                hits.append((row['case']['id'],value,j<len(row['tests']),t['n']))
                require(all((i%10+2*(i//10))%5==value for i in row['view']['fruit']),'other slope')
    require(n==1775 and hits==[('22-P3',0,True,4),('02-T',2,True,4),('13-T',4,False,4)],'earlier trials')
    return n,hits


def landscapes(h):
    r=h['13-T']
    now=set(r['view']['fruit'])
    opens=set(r['answer']['picks'])
    require(opens==W and now<=G and now&W=={4,9,54,59},'different origin')
    fields=[now,*[set(w.grow(12,1,mask)) for mask in ((),opens&now,opens)]]
    counts=[(len(f&W),len(f&G)) for f in fields]
    require(counts==[(4,18),(5,3),(8,6),(18,3)],'different first transition')
    return fields


def link(folder,k):
    return f'[{k}]({folder}/live/{k[:2]}/{k[3:]}.md)'


def format_row(k,r,folder):
    z=diagnose(r)
    return (f"| {link(folder,k)} | {z['counts'][0]} / {z['counts'][1]} | "
            f"{z['selected']} / {z['extra']} | {z['holes'][0]} / {z['holes'][1]} | "
            f"{z['state']} | `{z['expr']}` |")


def report(h,relay):
    require(len(h)==144 and len(relay)==144,'wait for complete replay')
    past(h)
    fields=landscapes(h)
    require(sorted(fields[-1])==relay['13-T1']['view']['fruit'],'wrong handoff')
    out=['# 13-T 选错的方向，有后来者选回吗？','',
         '[进场前的问题与计分](../../fieldnotes/070-wrong-sign.md) · [前两次只试未采](../../fieldnotes/072-three-fours.md) · [复算](../reverse.py)','',
         '在 13-T 见到一次只中 4 颗的终局后，追加这个特例。W 是该次实际打开的 20 格，'
         'G 是当时果子所在的正向 20 格。两图相交 4 格。以下所有行都固定用这两个集合，连其他支线也不改位置。'
         '主比较仍用原定 F 与 G。','',
         '| 同一场雨的处理 | W 中果 | G 中果 | 15 个新果位中尚有几颗 |',
         '|---|---:|---:|---:|']
    new=fields[-1]-fields[0]
    for label,f in zip(('13-T 所见','若放弃','若只留采中处','13-T1 实际所见'),fields,strict=True):
        out.append(f'| {label} | {len(f&W)} | {len(f&G)} | {len(new&f)} |')
    out+=['','这 15 个新果位均是原先开过的空处。只留采中处是观察者删除行为标记的对照，'
          '完全放弃还对应一次清零的真实首步。两者不能混用。','',
          '## 两次接续与另两条路','',
          'W 内外列分别数实际开在 W 内与 W 外的格数。W 空处列为 W 在当代没有果子的地方中开了多少。'
          '整图、有效片段优先检查终局，仅试算出现时写只试。18-T 与 13-T 的果子逐格相同，计价和型号不同。','',
          '| 访问 | W / G 中果 | W 内 / 外开格 | W 空处选中 / 总数 | W 结果 | 终局原式 |',
          '|---|---:|---:|---:|---|---|']
    for k in ('13-T','18-T','13-A'):
        out.append(format_row(k,h[k],'../../canopy'))
    for a in 'TAO':
        for g in (1,2):
            k=w.key(12,a,g)
            out.append(format_row(k,relay[k],'..'))
    out+=['','## 查找同一幅图的其他出现','',
          '以下不放宽余数，W 和任何水平移动后的 W 不算相同。分母为访问，试算与终局一起按上面的优先顺序计一次。','',
          '| 组别 | 次数 | 整图 | 有效片段 | 只试 | 没有 | 所有命中 |','|---|---:|---:|---:|---:|---:|---|']
    for label,t,folder in [('六种干预，去掉发现样本',{k:r for k,r in h.items() if k!='13-T'},'../../canopy'),
                           ('两次接续的 13-T',{k:r for k,r in relay.items() if k.startswith('13-T')},'..'),
                           ('两次接续的其他现场',{k:r for k,r in relay.items() if not k.startswith('13-T')},'..')]:
        v={k:diagnose(r)['state'] for k,r in t.items()}
        ns=[list(v.values()).count(k) for k in ('整图','片段','只试','无')]
        found='、'.join(link(folder,k) for k in sorted(v) if v[k]!='无') or '无'
        out.append(f"| {label} | {len(t)} | "+' | '.join(map(str,ns))+f' | {found} |')
    out+=['','这一例按不寻常的起点挑选。没有把它预先随机分给多条历史，也没有对其它方向遍历后做显著性检验。'
          '即使后来者用回它，也只说明一种可以核查的路径。过往 1,775 次有效程序的检索可单独用 '
          '`python3 -B -m silt.reverse --past` 重放。','']
    return '\n'.join(out)


if __name__=='__main__':
    h=upstream.replay(strict=False)
    if '--past' in sys.argv:
        print(past(h))
        print('first fields',[(len(p&W),len(p&G)) for p in landscapes(h)])
    else:
        relay=book.replay()
        body=report(h,relay)
        if '--write' in sys.argv:
            OUT.write_text(body)
        require(OUT.read_text()==body,'different lineage')
        print('verified',[(k,diagnose(relay[k])['state']) for k in ('13-T1','13-T2')])
