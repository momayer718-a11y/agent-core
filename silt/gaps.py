"""Track the two missing points per site without feeding labels back to the panel."""
import argparse
from pathlib import Path

from canopy import book as parent, world as prior
from loam.surface import require
from . import book, world as w

OUT=Path(__file__).resolve().parent/'results'/'gaps.md'


def site(old,h,s,arm):
    require(arm in ('A','T'),'no inherited coordinates on O')
    r=old[prior.key(s,arm)]
    a,b=(h[w.key(s,arm,g)] for g in (1,2))
    target=book.targets(s)[arm=='T']
    fruits=[set(c['view']['fruit']) for c in (r,a,b)]
    opened=[set(c['answer']['picks']) for c in (r,a,b)]
    holes=target-fruits[0]
    shift=prior.condition(s)[2] if arm=='T' else 0
    require(len(holes)==2 and len(fruits[0])==18 and fruits[0]<=target,'not two holes')
    for g in (1,2):
        require(set(w.grow(s,g,opened[g-1]))==fruits[g],'inconsistent field')
    harvested=set(w.grow(s,1,opened[0]&fruits[0]))
    rain=[set(w.grow(s,g,())) for g in (1,2)]
    f,hits,dry=prior.source()
    rows=[]
    for p in sorted(holes):
        raw,=prior.shift([p],-shift)
        require(raw in f and (raw in hits) != (raw in dry),'unknown origin')
        bits=[p in place for place in (opened[0],fruits[1],opened[1],fruits[2],opened[2])]
        keep=[p in w.grow(s,g,opened[g-1]-{p}) for g in (1,2)]
        for i,other in enumerate(keep):
            require(not other or bits[2*i+1],'removal helped this point')
            require(bits[2*i] or other==bits[2*i+1],'removal of absent opening mattered')
        chain=all(bits)
        rows.append(dict(seed=s,arm=arm,point=p,raw=raw,hit=raw in hits,
                         bits=bits,harvest=p in harvested,rain=[p in z for z in rain],
                         keep=keep,chain=chain,necessary=chain and not any(keep)))
    return rows


def extract(old,h,seeds=range(w.BLOCKS)):
    out=[]
    for s in seeds:
        a,t=(site(old,h,s,arm) for arm in 'AT')
        require({r['raw'] for r in a}=={r['raw'] for r in t},'shift mismatch')
        out+=a+t
    require(len({(r['seed'],r['arm'],r['point']) for r in out})==len(seeds)*4,'duplicate')
    return out


def bits(xs):
    return ''.join('1' if x else '0' for x in xs)


def counts(rows):
    # The four cumulative columns start from the first rain within each stratum.
    return [len(rows),*[sum(all(r['bits'][1:i+1]) for r in rows) for i in range(1,5)],
            sum(r['necessary'] for r in rows),
            sum(not r['bits'][1] and r['bits'][3] for r in rows),
            sum(not r['bits'][1] and all(r['bits'][2:]) and not r['keep'][1] for r in rows)]


def report(old,h):
    rows=extract(old,h)
    out=['# 96 个空处与后来的两场雨','',
         '[问题提出时的 05 号](../../fieldnotes/061-price-of-two.md) · [逐格重算](../gaps.py) · [正式配对结果](all.md)','',
         '每一份上游 A、T 现场有 18 颗果子，参照图却有 20 格。差出来的两格就是这里的空处。'
         '编号为 10y+x。每份天气两路各两处。T 按水平位移还原后与 A 逐点配对。'
         '这些位置来自同一张首代图，同一现场里的动作也相关，不能把它们当成 96 次独立发明。','',
         '## 从当时的空处，到第二位继任者的动作','',
         '分组后从左到右累计，前一步成立才计下一步。双次必需还要求两次分别删去该格的开格行为，'
         '下一次该处都不再结果。每次只动一次开格，保留其余位置和当次天气。'
         '末两列另计。迟长是第一场雨没有在此结果、第二场雨才有。迟长并接手还要求第一位继任者在此采空，'
         '单删这次开格便不会结果，随后第二位采到。','',
         '| 上游条件 | 空处 | 一雨结果 | 又采 | 二雨再果 | 再采 | 双次必需且连采 | 迟长 | 迟长并接手 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for label,part in [('全部',rows),('A',[r for r in rows if r['arm']=='A']),
                       ('T',[r for r in rows if r['arm']=='T']),
                       ('最初 22 号采中',[r for r in rows if r['hit']]),
                       ('最初 22 号采空',[r for r in rows if not r['hit']]),
                       ('这次上游有开',[r for r in rows if r['bits'][0]]),
                       ('这次上游未开',[r for r in rows if not r['bits'][0]])]:
        out.append('| '+label+' | '+' | '.join(map(str,counts(part)))+' |')
    out+=['','## 删去哪一次动作，哪一颗果子才会消失','',
          '每格写实际有果而改动后没果的数量，另列反向变化。只算第一场雨，按上游是否打开这个空处分层。'
          '即使某个空处没开，删掉别处的开格仍可能让它在候补顺序中升到前 18 位。','',
          '| 上游 | 改动 | 空处 | 实际有果 | 改后有果 | 有变无 | 无变有 |','|---|---|---:|---:|---:|---:|---:|']
    for opened in (True,False):
        part=[r for r in rows if r['bits'][0]==opened]
        for label,key in [('单删此格',lambda r:r['keep'][0]),('只留采中',lambda r:r['harvest']),
                          ('全部放弃',lambda r:r['rain'][0])]:
            pairs=[(r['bits'][1],key(r)) for r in part]
            ns=[len(pairs),sum(x for x,y in pairs),sum(y for x,y in pairs),
                sum(x and not y for x,y in pairs),sum(y and not x for x,y in pairs)]
            out.append('| '+('开' if opened else '没开')+' | '+label+' | '+' | '.join(map(str,ns))+' |')
    out+=['','## 每个位置的完整记录','',
          '首代一列写反向移回 22 号的位置及当时的得失。五位码依次为上游开格、一雨结果、'
          '第一人开格、二雨结果、第二人开格。1 表示是，0 表示否。只留采中列写上游拿掉所有采空行为后'
          '第一场雨是否在该处结果。单删和全删两列均按两场雨的顺序，各自写删除之后会不会结果。'
          '第二场雨的改动基于真实发生的第一人动作，不串联假想的访问。','',
          '| 上游 | 空处 | 首代 | 五位码 | 只留采中 | 单删此处 | 全删当步 | 实访 |',
          '|---|---:|---|---|---|---|---|---|']
    for r in rows:
        s,a=r['seed']+1,r['arm']
        link=f'[{s:02d}-{a}](../../canopy/live/{s:02d}/{a}.md)'
        visits='、'.join(f'[{a}{g}](../live/{s:02d}/{a}{g}.md)' for g in (1,2))
        status='中' if r['hit'] else '空'
        out.append(f"| {link} | {r['point']:02d} | {r['raw']:02d} {status} | `{bits(r['bits'])}` | "
                   f"{int(r['harvest'])} | `{bits(r['keep'])}` | `{bits(r['rain'])}` | {visits} |")
    out+=['','这里只追踪一格果子有没有依赖一次行动。若前人正好开 18 格，下一盘的 18 颗果子'
          '必定覆盖全部开格。果子留下由宿主保证，后来者还要不要开则来自新会话。'
          '单格删除没有重跑人的选择。整幅图有没有回来另查正式配对结果。','']
    return '\n'.join(out)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    old=parent.replay()
    h=book.replay()
    require(len(old)==prior.TOTAL and len(h)==w.TOTAL,'not all visits complete')
    body=report(old,h)
    if args.write:
        OUT.write_text(body)
    require(OUT.read_text()==body,'different site traces')
    print('verified',counts(extract(old,h)))


if __name__=='__main__':
    main()
