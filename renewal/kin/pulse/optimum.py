"""Independent assignment optima. No optimiser or expected output appears in the terminal."""
from collections import Counter
from functools import lru_cache
from itertools import product, permutations
import sys

from . import draw, world as w, verify
from .surface import require,dump


def write_files(files,write):
    for name,doc in files.items():
        path=w.HERE/name
        if write:
            path.write_text(doc)
        else:
            require(path.read_text()==doc,'report drift '+name)



def form(items,n):
    sizes=Counter(items)
    return tuple(sorted(sizes.values(),reverse=True)+[0]*(n-len(sizes)))


def label(shape):
    return '+'.join(str(i) for i in shape if i) or '空'


def dist(shape,opts):
    return min(sum(abs(i-j) for i,j in zip(shape,alt,strict=True))//2 for alt in opts)


def free(grid):
    n=len(grid)
    choices=[[j for j,v in enumerate(row) if v==max(row)] for row in grid]
    shapes=Counter(form(z,n) for z in product(*choices))
    return dict(top=sum(map(max,grid)),ways=sum(shapes.values()),forms=sorted(shapes))


@lru_cache(None)
def matching(table):
    """Assign one more row to each unused column, counting all ties."""
    n=len(table)
    @lru_cache(None)
    def solve(mask):
        i=mask.bit_count()
        if i==n:
            return 0,1,()
        best,num,example=-1,0,None
        for j,val in enumerate(table[i]):
            bit=1<<j
            if bit&mask:
                continue
            score,count,tail=solve(mask|bit)
            test=score+val
            if test>best:
                best,num,example=test,count,(j,)+tail
            elif test==best:
                num+=count
        return best,num,example
    return solve(0)


def certificate(matrix,assignment):
    """A maximum perfect matching admits prices with equality on every assigned pair."""
    n=len(assignment)
    require(sorted(assignment)==list(range(n)),'not a bijection')
    cost=[0]*n
    for _ in range(n):
        for a,row in zip(assignment,matrix):
            for j,value in enumerate(row):
                cost[j]=max(cost[j],cost[a]+value-row[a])
    slack=[row[j]-cost[j] for row,j in zip(matrix,assignment)]
    require(all(slack[i]+cost[j]>=matrix[i][j] for i in range(n) for j in range(n)) and
            sum(slack)+sum(cost)==sum(row[j] for row,j in zip(matrix,assignment)),
            'unproven assignment')
    return sum(slack)+sum(cost)


def limited(grid):
    top,ways,path=matching(tuple(map(tuple,grid)))
    require(certificate(grid,path)==top,'incorrect ceiling')
    if len(grid)<=7:
        brute=Counter(sum(row[c] for row,c in zip(grid,z)) for z in permutations(range(len(grid))))
        require(max(brute)==top and brute[top]==ways,'permutation check')
    return dict(top=top,ways=ways,forms=[(1,)*len(grid)],example=path)


def cross(table,assignment):
    return sum(row[j] for row,j in zip(table,assignment,strict=True))


@lru_cache(None)
def plans(b):
    p=w.pairing(b)['raw']
    return {m:{a:solve(p[a]) for a in 'ABX'} for m,solve in [('F',free),('C',limited)]}


def measure():
    verify.design()
    return {str(b):plans(b) for b in draw.GROUPS}


def note(data):
    lines=['# 来人以前，先算接线的限制能决定什么','',
           '[取样与判据](PLAN.md) · [初始关系和全部顺序](orders.json) · [最优性证书](optimum.py) · [逐组数据](optimum.json)','',
           '由两种方法独立列举全部 40,320 种初始安装。第一种把机器映射到插口，第二种把插口还原为机器。都交换 2、5 号插口上的机器。每个格子的计数相同。改名后，A、B 表和两份共同打乱的表，逐行、逐列合计完全一致。','',
           '## 当货口可以接多种货','',
           '下表是规则允许的全部最优形状，完全不需要来访者。比如 3+3+1 表示有两个口各接三类货，一个口接一类。没用到的口省略。每组 X 和 Y 是同一张打乱的表。若 A、B 两列没有交集，拿到最高分本身就足以让形状分开。若有交集，即使都最优也可以丢掉出处。','',
           '| 组 | 类别数 | A 的最优形状 | B 的最优形状 | 两侧有交集 | 随机打乱后 |',
           '|---|---:|---|---|---|---|']
    def forms(v):
        return ' 或 '.join(label(z) for z in v['forms'])
    for b,x in data.items():
        a,z,r=[x['F'][m] for m in 'ABX']
        shared='有' if set(a['forms'])&set(z['forms']) else '无'
        lines.append(f"| {b} | {len(a['forms'][0])} | {forms(a)} | {forms(z)} | {shared} | {forms(r)} |")
    lines+=['','## 货口各接一类时','',
            '合法解去名后只能是一排 1。若观察者保留行列对应，仍能问最优分配是否同时适合两个表。求 A+B 的最优得分，与分别求两表最优再相加的值比较。相等当且仅当有共同最优解。下表各列写最高分和达到它的不同安装数。','',
            '| 组 | A | B | 共同打乱 | A、B 存在同一份最优指派 |',
            '|---|---|---|---|---|']
    for b,x in data.items():
        a,z,r=[x['C'][m] for m in 'ABX']
        m=w.pairing(int(b))['raw']
        both=limited([[i+j for i,j in zip(v,q)] for v,q in zip(m['A'],m['B'])])
        yes='有' if both['top']==a['top']+z['top'] else '无'
        s=' | '.join(f"{y['top']}（{y['ways']} 种）" for y in (a,z,r))
        lines.append(f'| {b} | {s} | {yes} |')
    lines+=['','每行可重用货口时，逐行取最大并枚举并列。每口只接一类时，按已用货口子集做动态规划并累加并列。另为每个解构造一对行列价格。所有格子的价格之和都不低于该格件数，选中的每格恰好相等，因此任何一一分配都不会超出这个上界。七行及以下还穷举了所有排列。','']
    return '\n'.join(lines)


if __name__=='__main__':
    data=measure()
    write_files({'optimum.json':dump(data)+'\n','OPTIMUM.md':note(data)},'--write' in sys.argv)
    print('checked F and C for',len(data),'groups')
