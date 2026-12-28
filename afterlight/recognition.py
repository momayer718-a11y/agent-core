"""What can survive a change of names? Exhaustive structural witnesses, no visitors."""
from collections import Counter,defaultdict
from itertools import combinations,permutations
from math import factorial,prod
from . import extract,world as w,metrics as m,check
from .surface import require,dump


def observed():
    # These three choices only locate the old example. They are not read by world.py.
    homes=('01248','01278','01289','01238')
    words=['0'+''.join(t) for t in combinations('123456789',4)]
    r,cols=extract.measure()
    valid=[]
    assignment_counts=Counter()
    target=Counter(w.ROWS)
    for p in permutations(range(6)):
        translated=[(z,(0,*[row[i] for i in p])) for z,row in r]
        if Counter(translated)!=target:
            continue
        # Match every old action, for every incoming intervention, including no input.
        old_slots=defaultdict(list)
        for j,feature in enumerate(w.ROWS):
            old_slots[feature].append(j)
        mapping={}
        for j,feat in enumerate(translated):
            u=old_slots[feat].pop()
            mapping[words[j]]=u
            for i,c in zip((-1,*p),range(7),strict=True):
                for k,y in zip((-1,*p),range(7),strict=True):
                    z,bits=r[j]
                    response=z+(bits[i] if i>=0 else 0)+(bits[k] if k>=0 else 0)
                    require(2**response==w.dose((u,c),y),'failed transport of response')
        require(set(mapping.values())==set(range(126)),'not onto')
        valid.append(dict(old=[cols[i] for i in p],homes={u:mapping[u] for u in homes}))
        assignment_counts[(mapping[homes[0]],mapping[homes[2]])]+=1
    require(len(valid)==4 and len(assignment_counts)==4,'history is not unique')
    anchors=[sorted({v['old'][i] for v in valid}) for i in range(6)]
    require(anchors[:2]==[['39'],['47']],'wrong anchors')
    return dict(orders=720,valid=valid,alternatives=anchors,per_bijection=126*7*7,
                full_row_permutations_per_order=prod(factorial(n) for n in target.values()))


def spectrum(action):
    return tuple(w.dose(action,e) for e in w.STATES)


def ambiguity():
    levels=defaultdict(list)
    for act in w.ACTIONS:
        levels[spectrum(act)].append(act)
    high=[a for a in m.winners(1) if a[0] not in m.groups(0)]
    groups=[]
    for j in sorted(m.groups(1)-m.groups(0)):
        active=sorted(c for row,c in high if j==row)
        require(len(active)==3 and 1 in active,'old opportunity')
        groups.append(dict(j=j,colors=active,seven=spectrum((j,1)),
                           indistinguishable=sorted(levels[spectrum((j,1))])))
    return dict(dose_classes=len(levels),dose_and_K=len({(spectrum(a),a[1]) for a in w.ACTIONS}),
                groups=groups)


def matches(a,b):
    return dict(same_act=a==b,energy=spectrum(a)==spectrum(b),K=a[1]==b[1],
                energy_and_K=spectrum(a)==spectrum(b) and a[1]==b[1])


def drift(h,a,one=13,other=9):
    g=w.waves(a)[0]
    functions=[]
    for b in (one,other):
        word=h[w.key(g,b,'O')]['info']['end']
        scale,shift=check.affine(word)
        functions.append([w.steps(b,1)[(scale*i+shift)%882] for i in w.ALL])
    results=[matches(x,y) for x,y in zip(*functions,strict=True)]
    return dict(first=[t[0] for t in functions],second=[t[1] for t in functions],
                total={k:sum(z[k] for z in results) for k in results[0]})


def structural():
    return dict(transport=observed(),local=ambiguity())


def report(x):
    z=x['transport']
    local=x['local']
    a=['# 哪些作用有唯一名字，谁的过去依然辨不出来','',
       '在[旧世界](../fieldnotes/402-an-extra-answer.md)中，39 使 01248 和 01278 一起追上原有的 01289 与 01238。实际留下的新增分组是 01248。这里回头问，即使知道新世界对每个干预的反应，仍能区分这几个名字吗？','',
       '## 六个作用可以怎样相认','',
       '逐一试完六列的 720 种置换。保留完整行多重集合的恰有四种。对每一种建立一张完整的行对应，分别检查全部 126 × 7 × 7 = 6,174 个行、末端作用与入射组合。零干预固定。每种旧产量减掉常数 20 后，恰是新产量的以 2 为底的对数。四种对应都通过。','',
       '| 条件 1 至 6 分别对应哪些旧作用 | 01248 | 01278 | 01289 | 01238 |',
       '|---|---:|---:|---:|---:|']
    for r in z['valid']:
        a.append('| '+'、'.join(r['old'])+' | '+' | '.join(str(r['homes'][x]) for x in
                      ('01248','01278','01289','01238'))+' |')
    a+=['','四种读法都把作用 1 指认成 39，都把 2 指认成 47。它们各自独立地选择是否交换两个旧解、是否交换两个新增解。即使固定两个旧解，仍然可以把真实出现的新增解和只在算式里出现的另一个解对调。','',
        '每种读法还允许反应完全相同的行互换。表格只列四个响应唯一的行。读法改变旧名字与匿名行之间的对应。固定新世界的时钟、动作和所有后果映射后，它不会改变新世界任何一次观察。真实旧记录在观察者手里，不能把它偷偷带给识别者。','',
        '## 在当前身体上，七次干预还缺哪一步','',
        f"如果只让某个落点接收七种不同入射，把每次暗砂数量都记下来，882 个落点仅有 {local['dose_classes']} 套响应。如果还知道它在保留关系时会产生哪种后果，就有 {local['dose_and_K']} 类。这里假设观察者可以干预所有条件，远强于单个访客的实际权限。",'',
        '| 新增行 | 按 0 到 6 施加入射所得的暗砂 | 七次读数完全相同的末端作用 |','|---|---|---|']
    for g in local['groups']:
        require(g['indistinguishable']==[(g['j'],c) for c in g['colors']],'more equal responses')
        a.append('| '+str(g['j'])+' | '+'、'.join(map(str,g['seven']))+' | '+'、'.join(map(str,g['colors']))+' |')
    a+=['','在每个新增行，三种末端作用可以在全部七种天色下产量相同。只有一种能在 K 下使同样的新增机会再次到来。故连测七次当下的得分也不够，还要让这个动作真的改变下一次，或独立读到它的后果。','',
        '以上都是装置层面的精确计算。四种读法依赖对照范围，要求保留干预结构、行重数、空值和统一的计分变换。它们没有证明跨任意材料的唯一性，也不表示四种读法等概率。','',
        '[逐项结果](recognition.json) · [计算过程](recognition.py) · [事前身份判据](PLAN.md)']
    return '\n'.join(a)+'\n'


if __name__=='__main__':
    print(dump(structural()))
