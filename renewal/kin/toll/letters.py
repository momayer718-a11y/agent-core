"""Two independent impressions from the same cut, or from unrelated cuts?"""
from collections import Counter
from fractions import Fraction
from itertools import combinations
import sys
from . import theory as th, world as w
from .surface import require,dump


def calculate():
    # Any first matching can be taken to the first listed one by a permutation.
    allmarks=tuple(th.all_matchings())
    first=allmarks[0]
    base=th.candidates(first)
    by_origin={z:Counter() for z in base}
    overlap=Counter()
    for m in allmarks:
        sets=set(base).intersection(th.candidates(m))
        overlap[len(sets)]+=1
        for z in sets:
            by_origin[z][len(sets)]+=1
    same=by_origin[base[0]]
    require(all(a==same and sum(a.values())==225 for a in by_origin.values()),'different common priors')
    rows=[]
    for k in range(7):
        p=Fraction(same[k],225)
        q=Fraction(overlap[k],4725)
        require(p==q*k*Fraction(7,2),'likelihood')
        # Every four-pair impression has the same 768 permutations mapping it to any other one.
        require(q==Fraction(overlap[k]*768,3628800),'permutation rate')
        rows.append(dict(k=k,related=same[k],independent=overlap[k],p=str(p),q=str(q),
                         factor=str(p/q) if q else None))
    return rows


def panel(b,source,aligned):
    l=w.layout(b)
    m=w.trace(l['source'],l['rotors'][1]) if source=='A' else l['base']
    alphabet=w.ABC[2]
    lookup=l['names'][2] if aligned else alphabet
    return tuple(sorted(tuple(sorted(lookup.index(ch) for ch in pair)) for pair in w.print_edges(m,l['names'][2])))


def observations():
    rows=[]
    for source in 'AX':
        for aligned in (True,False):
            marks={b:panel(b,source,aligned) for b in w.SEEDS}
            fits={b:set(th.candidates(m)) for b,m in marks.items()}
            tally=Counter()
            details=[]
            for a,b in combinations(w.SEEDS,2):
                common=sorted(fits[a]&fits[b])
                if source=='A' and aligned:
                    require(w.layout(a)['source'] in common,'lost source')
                tally[len(common)]+=1
                details.append(dict(a=a,b=b,candidates=common))
            rows.append(dict(source=source,aligned=aligned,counts=[tally[k] for k in range(7)],
                             all_at_once=sorted(set.intersection(*fits.values())),details=details))
    return rows


def gather():
    return dict(prediction=calculate(),settings=observations())


def note(d):
    lines=['# 两封信共用一套指代时，能排除一些身世','',
           '[提出问题](../../../fieldnotes/212-two-letters.md) · [单张基准](INVERSE.md) · [枚举](letters.py) · [所有结果及 612 个配对](letters.json)','',
           '先假设每个原分组等可能。给同一分组用两个独立均匀转盘留两张清单，工件一一对应。和两张无关的均匀清单比。给任何一张第一清单重新命名，都可以化为同一张特定清单。对这张的六个可能来历，每个都枚举全部 225 张第二清单。再枚举全部 4,725 张不相关的第二清单。','',
           '| 共同允许的分组 K | 同一个分组 / 225 | 独立 / 4,725 | 同一分组再独立换名 / 4,725 | 同一与独立的似然比 |',
           '|---:|---:|---:|---:|---:|']
    for r in d['prediction']:
        lines.append('| '+' | '.join(map(str,[r['k'],r['related'],r['independent'],r['independent'],r['factor'] or '不出现']))+' |')
    lines+=['','两张清单来自同一分组时，192/225 约 85.3% 能锁定唯一共同候选。两张完全无关时，仍有 1,152/4,725 约 24.4% 也能锁定一个。能解释两张清单的分组只有一个，并不足以证明它们有共同来历。','',
            '设第一张为 M，第二张为 N。给了 M，原分组余下六种等可能。N 恰好允许其中 K 种。','',
            '~~~text','P(N | M，共同分组) = K / (6 × 225)','P(N | M，两张独立) = 1 / 4725',
            '两者之比 = 7 × K / 2','~~~','',
            '在两个假设及先验都已指定的前提下，共同候选越多，越支持两张之间有联系，却越难回答究竟是哪一个分组。这一比值不能直接当作同源概率。','',
            '独立替第二张的十件重新随机换名并撤掉对应。每一张可能的第二清单恰好都有 768 种置换可以得到。于是，即使同一分组真的重复出现，观察到的两张也完全像独立抽取。','',
            '## 固定到本次第二代的 18 张 ZA 和 18 张 ZX 面板','',
            '一类把来自原关系 T 的分组用槽内方式留四道痕，一类忽略 T。使用在最初就固定的配置。后台按原工件对应，另一读法只看展示字母，假设两张里的同字母对应同一件。每行给出 18 选 2 的全部 153 对。','',
            '| 清单 | 对齐办法 | 没有共同解 | 只有一个 | 两个 | 三个 | 四个 | 五个 | 六个 | 18 张同时相容数 |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in d['settings']:
        lines.append('| '+' | '.join(map(str,['Z'+r['source'],'工件' if r['aligned'] else '字母',*r['counts'],len(r['all_at_once'])]))+' |')
    lines+=['','同一张面板被用了 17 次。表里是这套固定材料的比较，不当成 153 次独立实测。只有观察者能做这次联合读取。来访者不能访问别人的清单。','']
    return '\n'.join(lines)


def files():
    d=gather()
    return {'letters.json':dump(d)+'\n','LETTERS.md':note(d)}


if __name__=='__main__':
    th.save(files(),'--write' in sys.argv)
