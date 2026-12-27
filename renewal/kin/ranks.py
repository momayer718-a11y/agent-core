"""Replace every score by its equivalence class or its order. Independent simultaneous enumeration."""
from functools import lru_cache
from itertools import combinations,permutations
import json
import sys

from . import graphs as g, readout as rr, pages, world as w
from .surface import require,dump

ALL=(1<<40320)-1
POS=tuple(combinations(range(8),2))
ORDER=('apart_eq','apart_rank','apart','eq','rank','together')
TITLES=dict(apart_eq='只认同分，每步换口',apart_rank='能比较高低，每步换口',
            apart='知道分数，每步换口',eq='只认同分，口能对应',rank='能比较高低，口能对应',
            together='知道分数，口能对应')


@lru_cache(None)
def planes():
    """Bit k is the kth of 8! bijections. Each fixed labelled pair has exactly one preimage."""
    data={p:{q:bytearray(5040) for q in POS} for p in POS}
    for k,placement in enumerate(permutations(range(8))):
        off=k//8
        val=1<<(k%8)
        for pair,ref in zip(POS,combinations(placement,2)):
            data[pair][tuple(sorted(ref))][off]|=val
    ans={p:{q:int.from_bytes(v,'little') for q,v in row.items()} for p,row in data.items()}
    for row in ans.values():
        require(sum(row.values())==ALL and all(x.bit_count()==1440 for x in row.values()),
                'incomplete position table')
    return ans


def amounts(tag):
    direct={tuple(map(int,x)) for x in tag.split('.')}
    relay={tuple(sorted((a,b))) for a,b in POS if (a,b) not in direct and
            any(tuple(sorted((a,m))) in direct and tuple(sorted((b,m))) in direct for m in range(8))}
    return {edge:(sum(vals[k] for k in relay),sum(vals[k] for k in direct))
            for edge,vals in planes().items()}


def prices(order,inputs):
    acc=[0]*6
    for link in order:
        for i,selected in enumerate(inputs[link]):
            while selected:
                acc[i],selected=acc[i]^selected,acc[i]&selected
                i+=1
    return tuple(acc)


def equal(a,b):
    same=ALL
    for x,y in zip(a,b,strict=True):
        same&=~(x^y)
    return same


def lower(a,b):
    mask=0
    for x,y in zip(a,b,strict=True):
        mask=(~x&y)|(mask&~(x^y))
    return mask


def value(s):
    return tuple(ALL if s&(1<<i) else 0 for i in range(6))


def possibilities(v):
    # Partition the 40,320 compatible positions by possible score, independently of old histograms.
    pool={0:ALL}
    for j,bits in enumerate(v):
        nxt={}
        for x,mask in pool.items():
            if (present:=mask&bits):
                nxt[x+(1<<j)]=present
            if (absent:=mask&~bits):
                nxt[x]=absent
        pool=nxt
    return pool


def matches(sets):
    # Is there a system of distinct representatives for the groups of equal scores?
    owner={}
    def assign(i,seen):
        for j in sorted(sets[i]):
            if j not in seen:
                seen.add(j)
                if j not in owner or assign(owner[j],seen):
                    owner[j]=i
                    return True
        return False
    return all(assign(i,set()) for i in range(len(sets)))


def increasing(sets):
    previous=-1
    for valid in sets:
        previous=min((s for s in valid if s>previous),default=None)
        if previous is None:
            return False
    return True


def query(t):
    # Reverse time, draw unrelated names for each reader, retain only anonymous incidence.
    batch=t['tests']+([t['answer']] if t['answer']['picks'] else [])
    names=g.shuffle('anonymous:'+t['case']['id'],range(8))
    q=[]
    for event in reversed(batch):
        market,order=event['picks']
        mapping=dict(zip(order,names,strict=True))
        pairs=tuple(sorted(tuple(sorted(map(mapping.__getitem__,s))) for s in t['view'][market]))
        q.append((pairs,event['score']))
    return q


def read(seq,known,inputs):
    # Each group is a list of observed trials with indistinguishable outcomes.
    if not seq:
        return {k:True for k in ORDER+('last',)}
    literal=ALL
    groups={}
    available={}
    last=apart=True
    for position,(job,amount) in enumerate(seq):
        if job not in known:
            bits=prices(job,inputs)
            known[job]=bits,possibilities(bits)
        v,pool=known[job]
        literal&=pool.get(amount,0)
        apart&=amount in pool
        if position==0:
            last=amount in pool
        groups.setdefault(amount,[]).append(v)
        if amount in available:
            available[amount].intersection_update(pool)
        else:
            available[amount]=set(pool)
    levels=sorted(groups)
    sets=[available[k] for k in levels]
    aprank=increasing(sets)
    apeq=aprank or matches(sets)
    tie=ALL
    reps=[]
    for k in levels:
        options=groups[k]
        reps.append(options[0])
        for other in options[1:]:
            tie&=equal(options[0],other)
    order=tie
    for a,b in zip(reps,reps[1:]):
        order&=lower(a,b)
    # Inequality without the direction is weaker information than a strict ranking.
    if order:
        same=True
    else:
        distinct=tie
        for a,b in combinations(reps,2):
            distinct&=~equal(a,b)
            if not distinct:
                break
        same=bool(distinct)
    require((not literal or order and apart) and (not order or same and aprank) and
            (not same or apeq) and (not apart or aprank),'wrong nesting')
    return dict(last=last,apart_eq=apeq,apart_rank=aprank,apart=apart,eq=same,
                rank=bool(order),together=bool(literal))


def summarize(answers):
    stats={}
    for k in ORDER:
        sizes=[len(v[k]) for v in answers.values()]
        stats[k]=dict(n=len(sizes),unique=sizes.count(1),total=sum(sizes),
                      all_left=sizes.count(66),small=min(sizes),large=max(sizes))
    return stats


def calculate():
    h=pages.replay(strict=False)
    inputs={k:query(t) for k,t in h.items() if t['case']['task'] in 'DE'}
    out={name:{k:[] for k in ORDER+('last',)} for name in inputs}
    keys=sorted(json.loads((w.HERE/'space.json').read_text())['classes'])
    require(len(inputs)==96 and len(keys)==66,'incomplete basis')
    for shape in keys:
        table=amounts(shape)
        known={}
        for name,q in inputs.items():
            z=read(q,known,table)
            if not h[name]['answer']['picks']:
                z['last']=True
            for k,b in z.items():
                if b:
                    out[name][k].append(shape)
    saved=json.loads((w.HERE/'footprints.json').read_text())
    for name,row in out.items():
        previous=saved['visits'][name]
        require(all(row[k]==previous['answers'][k] for k in ('last','apart','together')),
                'independent solver disagrees '+name)
        require(all(previous['true'] in row[k] for k in ORDER),'lost a real outcome')
    combined={}
    for name,data in saved['joined'].items():
        a,b=(out[i] for i in data['ids'])
        combined[name]={k:sorted(set(a[k])&set(b[k])) for k in ORDER}
    stats=summarize(combined)
    for key in ORDER:
        fixed=robust=0
        for name,t in saved['joined'].items():
            sets=[set(row['none'])&set(combined[name][key]) for row in t['lost']]
            fixed+=sum(len(v)==1 for v in sets)
            robust+=all(len(v)==1 for v in sets)
        stats[key].update(fixed=fixed,robust=robust)
    return dict(stats=stats,singles=summarize(out),visits=out,joined=combined)


def note(data):
    out=['# 连得分也没有了，反推还剩多少','',
         '[看到具体数字的对照](FOOTPRINTS.md) · [所有剩余候选](ranks.json) · [独立穷举](ranks.py)','',
         '逆序读每个人的全部有效安装，八个插口也各自重新换名。只给每一步中哪些口之间有需求。读者仍知道计分方式和 66 种合法形状，但不一定知道每一步具体得几分。','',
         '1. 只认同分。某两次结果一样还是不一样？不知道哪个高。任何与整串相等关系一致的数字都行，不等的两次不能恢复成相等。','2. 能比高低。可以再问哪一个结果较高。相等和严格大小次序都要保持，间隔和数字不必还原。','3. 知道分数。恢复当时精确得分，用于与先前读法交叉核对。','',
         '每种都对照两种条件。能跨步认出同一个口，要求同一副接线解释所有体验。每步换口，允许每次独立新排列。无论哪种，两个人之间都不沿用任何插口名、分数名或高低标尺。','',
         '| 读法 | 单人唯一 / 96 | 合读唯一 / 48 | 合读平均候选数 | 合读仍有 66 种 | 再给残图唯一 / 414 | 任漏一次都能恢复 / 48 |',
         '|---|---:|---:|---:|---:|---:|---:|']
    for k in ORDER:
        s=data['stats'][k]
        out.append(f"| {TITLES[k]} | {data['singles'][k]['unique']} | {s['unique']} | {s['total']/48:.2f} | {s['all_left']} | {s['fixed']} | {s['robust']} |")
    out+=['','## 按实物逐件核对','',
          '每列为同一件物品两次独立租用各自可行的形状求交后，还剩多少种。这里完全不给旧线的相遇图。','',
          '| 原物 | '+' | '.join(TITLES[k] for k in ORDER)+' |','|---|'+ '---:|'*6]
    for key,v in sorted(data['joined'].items()):
        out.append(f'| [{key}](live/{key}.md) | '+' | '.join(str(len(v[k])) for k in ORDER)+' |')
    out+=['','## 独立核验','',
          '每种形状同时保留 40,320 个可能的插口排列，为每个需求对分别算出直连或中转。逐位累加成总分，再逐次交集。只看同分时，要求不同分数组之间的结果互不相等。每步换口时，不同分数组各自可用的结果必须能分别选出不同的值。比较大小则需存在严格递增的一组值。具体数字条件下，对 96 份记录逐个比较所有 66 种候选的相容性，终局、独立换口、保留对应三种解都与第一次穷举完全一致。','',
          '同一条记录重排步骤、统一更换插口名，不改变可行性。真正提供限制的是多次行动共用一套接线和得分规律。没有把行动次序本身说成记忆。这里仍然是事后读数，不是新来访者的选择。','']
    return '\n'.join(out)


if __name__=='__main__':
    z=calculate()
    rr.write_files({'ranks.json':dump(z)+'\n','RANKS.md':note(z)},'--write' in sys.argv)
    print(dump(z['stats']))
