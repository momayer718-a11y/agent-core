"""A one-step ground-only counterfactual. Never re-score a human or model at another quota."""
from . import cut, metrics as m, pages, verify
from .surface import require


def probe(r,b,i,plan):
    """Which earliest accepted fruit would expose a change in the dormant exterior?"""
    order = plan['orders'][f'{b}-5']
    inner = m.mask(r[b,4,i]) if i!='0' else frozenset()
    a,beta = (inner | (m.mask(z)&m.OUTER) for z in m.early(r,b,1))
    data = cut.transition(order,a,beta)
    first = data['first_rank']
    candidates = [p for p in order if p in (a^beta)]
    last = [max(order.index(p)+1 for p in cut.plate(order,x)) for x in (a,beta)]
    for tag,opening in zip((i+'A',i+'B'),(a,beta),strict=True):
        require(set(verify.expected(plan,r,b,5,tag))==cut.plate(order,opening),'ground')
    cap = min(len(set(order)-x) for x in (a,beta))
    initial = None
    if first is not None and first<=cap:
        for j in range(1,first):
            require(cut.plate(order,a,j)==cut.plate(order,beta,j),'earlier split')
        fa,fb = cut.plate(order,a,first),cut.plate(order,beta,first)
        require(len(fa-fb)==1,'one replacement')
        initial = (min(fa-fb),min(fb-fa))
    return dict(block=b,inner=i,changed=len(candidates), first=first,
                first_location=min((order.index(x)+1 for x in candidates),default=None),
                last_locations=last, exposed=initial, actual=data['moved'],
                max_common_quota=cap, treated=first is not None and first<=18)


def table(h):
    r = verify.audit({k:z for k,z in h.items() if z['case']['gen']<=4},strict=False)
    require(len(r)==64,'four stages needed')
    plan = verify.spec()
    lines = ['# 旧外圈要到第几颗才能被看见','',
             '固定第三代小盘的内圈或把它清空。只交换第一批大盘新人曾经打开的四行，再用第五代的雨序。'
             '变动的是离线诊断中的取果上限，实访始终 18 颗。','',
             '第一列数值为两份外圈相差的格数。后三组每组先列第一次能让两张地面不同的取果数，再列真实 18 颗时有几颗不同。'
             '第一次数若大于 18，这一次看不到差异。','',
             '| 地块 | 外圈差异 | 内 A · 首次 | 实换 | 内 B · 首次 | 实换 | 无内 · 首次 | 实换 |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for b in range(1,9):
        row = [probe(r,b,t,plan) for t in 'AB0']
        cells = [b,row[0]['changed']]
        for p in row:
            require(p['treated']==bool(p['actual']),'visibility')
            cells.extend((p['first'] if p['exposed'] else '无',p['actual']))
        lines.append('| '+' | '.join(map(str,cells))+' |')
    z = [probe(r,6,i,plan) for i in 'AB0']
    require([p['first'] for p in z]==[19,23,37] and z[0]['changed']==18 and
            z[0]['last_locations']==[42,42] and z[0]['first_location']==43 and
            z[0]['exposed']==(110,138),'special example')
    lines += ['','## 第 6 块的例子','',
              '两份旧外圈相差 18 格。固定内圈 A，雨序第 42 位恰好凑齐 18 颗，第一处能暴露差别的位置 138 偏偏排在第 43 位。'
              '若只在离线回放里取第 19 颗，AA 将多 110，AB 将多 138。换内圈 B 需要 23 颗，清掉内圈需要 37 颗。'
              '所以本轮 AA 与 AB、BA 与 BB、0A 与 0B 各自给出相同的任务。','',
              '判定方法很简单。按原雨序略过两边共同开过的格子，第一处只有一边开过的格子排第几，'
              '这就是区分两盘至少需要的果数，前提是两盘都能取到这么多。表中每一个临界值和更小的正整数都逐一回放了。'
              '这个计算只能定位盘面从哪一步开始不同，无法预测换一个上限后访客的动作。','']
    return '\n'.join(lines)


if __name__=='__main__':
    print(table(pages.replay(strict=False)),end='')
