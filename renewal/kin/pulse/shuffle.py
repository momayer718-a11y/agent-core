"""Independent fixed-margin surrogates. No table produced here can reach the visitors."""
from collections import Counter
from random import Random
import sys
from . import world as w, optimum as opt
from .surface import dump,require

N=128
GROUPS=(1,6,7,8,9,10)
METHODS=('permutation','involution','diagonal')
NAMES={'permutation':'独立全排列','involution':'独立可逆','diagonal':'各保留自己的同分次数'}


def inventory(grid):
    return list(map(sum,grid))


def expand(counts):
    return [i for i,k in enumerate(counts) for _ in range(k)]


def arranged(initial,method,b,arm,run):
    rng=Random(f'paircontrols-v1:{method}:{b}:{arm}:{run}')
    n=len(initial)
    m=inventory(initial)
    table=[[0]*n for _ in range(n)]
    if method=='permutation':
        x=expand(m)
        after=x.copy()
        rng.shuffle(after)
        for a,c in zip(x,after):
            table[a][c]+=1
    else:
        taken=[initial[i][i] if method=='diagonal' else 0 for i in range(n)]
        for i,size in enumerate(taken):
            require(size%2==0,'odd fixed readout count')
            table[i][i]=size
        degree=[d-q for d,q in zip(m,taken)]
        if method=='diagonal':
            require(2*max(degree)<=sum(degree),'no loop-free pairing')
        rest=expand(degree)
        rng.shuffle(rest)
        half=len(rest)//2
        a=rest[:half]
        z=rest[half:]
        require(len(a)==len(z),'unpaired record')
        if method=='diagonal':
            for i in range(half):
                t=a[i]
                if z[i]!=t:
                    continue
                # A loop at t uses two of at most half the available endpoints. Some other
                # pair has neither end at t. Switch the two pairs, never creating a new loop.
                for _ in range(96):
                    j=rng.randrange(half)
                    if t!=a[j] and t!=z[j]:
                        break
                else:
                    j=next(j for j in range(half) if t!=a[j] and t!=z[j])
                z[i],z[j]=z[j],z[i]
            require(all(i!=j for i,j in zip(a,z)),'readout collision')
        for i,j in zip(a,z):
            table[i][j]+=1
            table[j][i]+=1
        require(table==list(map(list,zip(*table))),'not reversible')
        if method=='diagonal':
            require(taken==[table[i][i] for i in range(n)],'lost diagonal')
    require(inventory(table)==list(map(sum,zip(*table)))==m,'lost margins')
    return table


def run_group(b,method):
    p=w.pairing(b)['raw']
    targets=[set(opt.free(p[z])['forms']) for z in 'AB']
    scores=Counter()
    records=[]
    for seed in range(N):
        forms=[set(opt.free(arranged(p[z],method,b,z,seed))['forms']) for z in 'AB']
        def nearer(shape,i):
            return opt.dist(shape,targets[i])<opt.dist(shape,targets[1-i])
        strong=all(all(nearer(shape,i) for shape in items) for i,items in enumerate(forms))
        possible=all(any(nearer(shape,i) for shape in items) for i,items in enumerate(forms))
        split=not bool(forms[0]&forms[1])
        exact=all(s==t for s,t in zip(forms,targets))
        scores['forced_split']+=split
        scores['both_strict']+=strong
        scores['can_be_strict']+=possible
        scores['equal_sets']+=forms[0]==forms[1]
        scores['original_sets']+=exact
        require(not strong or split,'two directions and overlap')
        records.append([[opt.label(x) for x in sorted(z)] for z in forms])
    return dict(b=b,method=method,real_split=not bool(targets[0]&targets[1]),n=N,
                summary=dict(scores),forms=records)


def compute():
    rows=[]
    for b in GROUPS:
        for method in METHODS:
            q=run_group(b,method)
            print(b,method,q['summary'],flush=True)
            rows.append(q)
    return rows


def note(rows):
    out=['# 打乱前后对应，再把可逆性一点点还回来','',
         '[开跑前的追加问题](../../../fieldnotes/179-reversible.md) · [实际访客的独立设计](PLAN.md) · [逐种子的两个最优形状集](shuffles.json) · [代码](shuffle.py)','',
         '这里没有新会话。分析对象是不限容量时所有最优动作。发现例算一种素材，其余为第 6 至 10 组。每种素材、每个方法各用 128 对独立重排。与实际发放给两人逐字相同的 X、Y 对照不同。','',
         '1. 各自把 40,320 个后值重新全排列。可保留每行每列总数，不一定可逆。','2. 把 40,320 条记录随机分成 20,160 对，互相交换。一定可逆，且没有一条记录直接配给自身。两条记录可以同分。','3. 先为每个得分保留它在原表中交换后仍同分的条数。再对其余记录配对。遇到同分配对时，与另一对不含此分数的记录交换一端。这样的另一对必定存在，否则该分数占了超过一半的剩余端点。最终不再出现额外的同分配对。这个修补过程非均匀，不作检验概率。','',
         '第三种有意保留各自与原图相关的一层信息，各自有多少读数原地不变。于是即便余下部分被打散，也不应当把它当作完全无关的空白对照。','',
         '## 每行均为 128 对计算','',
         '强制不同表示两份表的最优形状集无交集。必然各偏自己表示各自所有最优形状都严格更近原来的同侧，而可能各偏自己只要求两侧各有一个。距离同事前方案。最后一列要求两侧最优形状集分别和原表完全相同。','',
         '| 素材 | 重排 | 原来强制不同 | 重排后强制不同 | 形状集相同 | 必然各偏自己 | 可能各偏自己 | 两边各自精确复原整组 |',
         '|---|---|---|---:|---:|---:|---:|---:|']
    for z in rows:
        t=z['summary']
        out.append(f"| {z['b']} | {NAMES[z['method']]} | {'是' if z['real_split'] else '否'} | {t['forced_split']} | {t['equal_sets']} | {t['both_strict']} | {t['can_be_strict']} | {t['original_sets']} |")
    out+=['','128 个种子的范围是 0 至 127。具体格式见计算文件。每种最优结果的未用货口在记录中省略，按原表的类别数补零即可。没有删除任何种子。这些计算说明在既定目标下可行的形状，不告诉我们来访者真实如何选。','']
    return '\n'.join(out)


if __name__=='__main__':
    rows=compute()
    opt.write_files({'shuffles.json':dump(rows)+'\n','SHUFFLES.md':note(rows)},'--write' in sys.argv)
