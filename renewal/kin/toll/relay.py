"""A constant hidden partition and a chain of fresh optimal solvers.
Condition on a fixed middle matching. All orderings of ten pieces are symmetric.
"""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import sys
from . import theory as th, world as w
from .surface import dump,require


def fraction(n,d):
    return str(Fraction(n,d))


@lru_cache(None)
def gather():
    ordered=tuple(th.all_matchings())
    # Each bit indexes one of the 126 possible historical 5+5 partitions.
    index={z:1<<i for i,z in enumerate(th.CELLS)}
    pool={m:sum(index[z] for z in th.candidates(m)) for m in ordered}
    middle=ordered[0]
    candidates=pool[middle]
    options=[(m,v,candidates&v,(candidates&v).bit_count()) for m,v in pool.items() if candidates&v]
    require(sum(o[3] for o in options)==1350,'conditional total')
    fixed=Counter()
    relay=Counter()
    same_parent=Counter()  # Last two emitters agree. Include the origin by multiplying the denominator by six.
    edge_case=0
    distribution=Counter()
    tv=0
    n=0
    example=None
    for m,x,a,r in options:
        for p,z,b,s in options:
            n+=1
            j=(a&b).bit_count()
            # Given the middle list, the two labels are either tied
            # (one draw), or independent (two draws among the same six).
            fixed[j]+=6*j
            relay[j]+=r*s
            same_parent[j]+=j
            distribution[(r,s,j)]+=1
            tv+=abs(6*j-r*s)
            if not j and x&z:
                edge_case+=r*s
                if example is None and r==s==(x&z).bit_count()==1:
                    def decode(mask):
                        return next(q for q,v in index.items() if v&mask)
                    example=dict(M1=m,M2=middle,M3=p,common12=decode(a),
                                 common23=decode(b),common13=decode(x&z))
    d=1350**2
    require(sum(fixed.values())==sum(relay.values())==d==6*sum(same_parent.values()),'bad total')
    require(example is not None and edge_case<=relay[0],'missing counterexample')
    for i in range(3):
        for j in range(i+1,3):
            x,y=(example['M'+str(k+1)] for k in (i,j))
            expected=example['common'+str(i+1)+str(j+1)]
            require(set(th.candidates(x))&set(th.candidates(y))=={expected},'pair witness')
    require(len(set(example['common'+s] for s in ('12','23','13')))==3,'same cut')
    return dict(middle=middle,compatible=len(options),ordered_visible_pairs=n,denominator=d,
           fixed=fixed,relay=relay,same_parent=same_parent,all_three_denominator=6*d,
           unchanging_probability=fraction(sum(same_parent.values()),6*d),
           impossible=fraction(relay[0],d),all_pairs_still_possible=edge_case,
           misleading=fraction(6*(d-relay[0])-sum(same_parent.values()),6*d),
           error_given_compatible=fraction(6*(d-relay[0])-sum(same_parent.values()),6*(d-relay[0])),
           variation=fraction(tv,2*d),example=example,
           law=[list(k)+[v] for k,v in sorted(distribution.items())])


def note(q):
    def txt(s):
        return ''.join(str(i) for i in s)
    def show(m):
        return ' '.join(map(txt,m))
    examples=q['example']
    d=q['denominator']
    k=q['relay'][0]
    e=q['all_pairs_still_possible']
    changed=6*(d-k)-sum(q['same_parent'].values())
    lines=['# 相邻的每一步都能解释，整条历史却可以无解','',
           '[先问的问题](../../../fieldnotes/214-copy-or-handoff.md) · [程序](relay.py) · [联合计数](relay.json) · [两张之间的几率](LETTERS.md)','',
           '这一节只构造严格的对照，没有新增实际访问。十件跨次一一对应。初始五五分均匀，每次槽内接触的转盘独立均匀。','',
           '## 两张表，任何统计量都分不开这两个世界','',
           '一个世界始终保持第一份分组，每次从它压出新表。另一个世界从第二次开始，拿到表的新人从当场六个满分分法里等可能选一个，完全按自己的新分法压出下一张表。','',
           '第一张表 M 在两边都均匀。看到 M 以后，固定世界中的旧分组等可能是六个候选之一。接力世界中的新分组同样从这六个里面等可能选一个。于是任意两张相邻表 M、N，若它们共有 K 个候选，两个世界里的条件概率都是 K / 1,350。初始均匀分布在接力世界也保持不变。','',
           '所以两张表只要符合这些假设，哪怕能读到完整的表，仍然无法区分。一个世界必定沿用原分组，另一个世界在第一步就有 5/6 的机会换掉它。若能直接读取前后动作，或者打破这些取样假设，问题会不同。','',
           '## 只多看一张','',
           '固定中间的表 M₂，所有中间表都可由换名得到。记前两表公共候选数为 r，后两表为 s，三张的共同候选数为 j。给定中间表，固定世界两侧是同一个分组的两次独立压痕。接力世界中前一次分组和新选出的分组在中间表的六种候选里独立取值。','',
           '~~~text','P(M₁, M₃ | M₂，固定) = 6j / 1350²','P(M₁, M₃ | M₂，接力) = rs / 1350²','~~~','',
           f"中间表的两侧各有 {q['compatible']:,} 张可能与之相容。逐一检查 {q['ordered_visible_pairs']:,} 种有顺序的两侧组合，其他组合两边概率都为零。再把产生第一张表的分组也纳入计数，总分母为 {6*d:,}。",'',
           '| 三表共同候选数 j | 固定 | 接力 | 接力中后两次同分组 | 接力中三次同分组 |','|---:|---:|---:|---:|---:|']
    for j in range(7):
        lines.append('| '+' | '.join(map(str,[j,6*q['fixed'][j],6*q['relay'][j],6*q['same_parent'][j],q['same_parent'][j]]))+' |')
    lines+=['',f"接力世界有 {100*k/d:.2f}% 的情况不可能由一个固定分组解释。其中 {6*e:,} 条路径甚至任意两张都相容。另有 {changed:,} 条确实换了分组，三张却仍容许一个单一起点的解释。在三张都说得通的接力路径里，这类占 {100*changed/(6*(d-k)):.2f}%。",'',
            '这里的一直没换指三张表背后的两个相邻交接都沿用最初分组。产生前一张表的初始分组在它的六种来历中独立均匀抽取。后两次相同的计数还得再除以 6，三次都相同总计 1/36。','',
            '## 逐对都有唯一解，三个解却互不相同','',
            '~~~text']
    for i in ('1','2','3'):
        lines.append('M'+i+'    '+show(examples['M'+i]))
    lines.append('')
    for name in ('12','23','13'):
        lines.append('M'+name[0]+' 与 M'+name[1]+' 的唯一共同分组    '+txt(examples['common'+name]))
    lines+=['~~~','','每串分组只写含 0 的一边。三张共同候选为零。这样的清单能由逐次重新做决定产生。只拿这三张去寻找同一位从未变过的作者，会把相邻两次之间的连续性推得太远。','',
            '本轮真实三代之间只有两次传递。这里的第三张表是装置枚举，不能据此宣称真实来访者按这个基准行动。','']
    return '\n'.join(lines)


def files():
    d=gather()
    return {'relay.json':dump(d)+'\n','RELAY.md':note(d)}


if __name__=='__main__':
    th.save(files(),'--write' in sys.argv)
