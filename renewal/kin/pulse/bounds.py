"""Exact secondary score range after maximizing one's own payoff, even with ties."""
from functools import lru_cache
from itertools import permutations
import sys

from . import draw, optimum as opt, world as w, results, pages
from .surface import dump,require


def extrema(mode,grid,bonus):
    """Return highest reward, number of ways, minimum and maximum bonus among those ways."""
    n=len(grid)
    @lru_cache(None)
    def solve(i,used):
        if i==n:
            return (0,1,0,0)
        best,count,lo,hi=-1,0,0,0
        for j,extra in enumerate(bonus[i]):
            bit=1<<j
            if used&bit:
                continue
            v,c,a,b=solve(i+1,used|bit if mode=='C' else 0)
            v+=grid[i][j]
            if v>best:
                best,count,lo,hi=v,c,a+extra,b+extra
            elif v==best:
                count+=c
                lo,hi=min(lo,a+extra),max(hi,b+extra)
        return best,count,lo,hi
    answer=solve(0,0)
    if n<=7 and mode=='C':
        values=[(opt.cross(grid,t),opt.cross(bonus,t)) for t in permutations(range(n))]
        bonuses=[b for score,b in values if score==answer[0]]
        require((len(bonuses),min(bonuses),max(bonuses))==answer[1:],'range mismatch')
    solve.cache_clear()
    return answer


@lru_cache(None)
def envelope(b,m):
    panel=w.pairing(b)['raw']
    base=opt.plans(b)[m]
    diff=[[x-y for x,y in zip(a,c)] for a,c in zip(panel['A'],panel['B'])]
    bounds={}
    for k in 'ABX':
        best,count,lo,hi=extrema(m,panel[k],diff)
        require((best,count)==(base[k]['top'],base[k]['ways']),'optimality comparison')
        bounds[k]=(lo,hi)
    low=bounds['A'][0]-bounds['B'][1]
    high=bounds['A'][1]-bounds['B'][0]
    width=bounds['X'][1]-bounds['X'][0]
    require(0<=low<=high and width>=0,'maximum reward would favour switching')
    shared,_,_,_=extrema(m,[[i+j for i,j in zip(x,y)] for x,y in zip(panel['A'],panel['B'])],diff)
    common=shared==base['A']['top']+base['B']['top']
    require(common==(low==0),'wrong common optimum')
    return dict(AB=[low,high],XY=[-width,width],common=common,deltas=bounds)


def table():
    return {w.key(b,m,''): envelope(b,m) for m in 'FC' for b in draw.GROUPS}


def read(history):
    rows=results.analyze(history)
    visits={q['id']:q for q in rows['rows']}
    records=[]
    for p in rows['pairs']:
        b,m,k=p['b'],p['m'],p['kind']
        env=envelope(b,m)
        lo,hi=env[k]
        x=p['indexed']
        state='missing' if x is None else 'below' if x<lo else 'above' if x>hi else 'inside'
        require(not p['both_top'] or state=='inside','optimum outside envelope')
        v=[visits[n] for n in p['ids']]
        records.append(dict(b=b,m=m,k=k,ids=p['ids'],lo=lo,hi=hi,gap=x,state=state,
                            losses=[q['top']-q['score'] if q['assignment'] else None for q in v],
                            both=p['both_top'],common=env['common']))
    return records


def pair_label(code):
    a,b=code
    return str(a) if a==b else f'{a} 至 {b}'


def print_table():
    out=['# 即使都拿最高分，原配能比互换好多少','',
         '[给出这一问的两份交件](../../../fieldnotes/186-lost-thirty-two.md) · [所有边界](bounds.json) · [独立计算](bounds.py)','',
         '这里允许观察者保留索引。任一份动作叫 q，给它算两个值，一个是它当时应收到的件数，另一个是 f(q) 即同一动作在 A 的收益减去在 B 的收益。两人各回原处比互换多收的件数，就是第一人的 f 减去第二人的 f。X、Y 也放回同一对 A、B 上算。','',
         '先取当前收益最大的所有指派，在这些指派中分别取 f 的最小和最大。两个端点相减，得出整对的最小值和最大值。边界之间不保证每个整数都能取到。F 每行独立，C 在所有已经用过的货口子集上做递推，同时算最高分、达到的方式数和附带的差值范围。小表也枚举全部排列复核。','',
         '| 组 | 模式 | AB 均最优时原配优势 | XY 均最优时原配优势 | A、B 有共同最优动作 |',
         '|---:|---|---:|---:|---|']
    for b in draw.GROUPS:
        for m in 'FC':
            x=envelope(b,m)
            out.append(f"| {b} | {m} | {pair_label(x['AB'])} | {pair_label(x['XY'])} | {'有' if x['common'] else '无'} |")
    out+=['','在 AB 上，一个人选了自己这边的最优动作，就不可能换成别人的动作后得到更多。因而两人都最优时，总原配优势必定非负。若没有任何一个共同最优指派，它必定严格为正，即使没人知道“来源”是什么。X、Y 都在同一张表上行动，如果最优有不同的并列，彼此互换也同样最优，所以范围关于零对称。','']
    return '\n'.join(out)


def note(data):
    label=dict(missing='未交',below='低于',above='高于',inside='之内')
    out=['# 这 40 对真实行动落在全体最优能解释的范围吗','',
         '[最高分的可行范围](BOUNDS.md) · [逐份动作](RESULTS.md) · [按对核查](inside.json)','',
         'A、B 的原配优势是两份实际方案各回来源，比互换后多收多少件。对 X、Y 也在原 A、B 表上计这项差。表中只有边界是估算上限的对照，实交永远按当时操作。若观察到的差值在范围内，也不能反推两人都拿了最高分。','',
         '| 组 | 模式 | 首份 | 次份 | 各自少收 | 同时最优的优势范围 | 实际优势 | 在范围 |',
         '|---:|---|---|---|---|---:|---:|---|']
    for v in data:
        links=' | '.join(f'[{x}](live/{x}.md)' for x in v['ids'])
        shown=lambda a:str(a) if a is not None else '—'
        lose=' / '.join(map(shown,v['losses']))
        out.append(f"| {v['b']} | {v['m']} | {links} | {lose} | {pair_label((v['lo'],v['hi']))} | {shown(v['gap'])} | {label[v['state']]} |")
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    z=table()
    files={'bounds.json':dump(z)+'\n','BOUNDS.md':print_table()}
    if '--theory' not in sys.argv:
        data=read(pages.replay())
        require(len(data)==40,'incomplete pairs')
        files.update({'inside.json':dump(data)+'\n','INSIDE.md':note(data)})
        print([(r['b'],r['m']+r['k'],r['state']) for r in data if r['state']!='inside'])
    opt.write_files(files,'--write' in sys.argv)
