"""Ask whether an identical low-yield action needs its supposed consequence in order to recur."""
from collections import Counter
from . import pages,world as w,metrics as m,reference
from .surface import require,dump
from .report import sample_link


def classify(word,t):
    if word=='u'*10:
        require(t==872,'ten steps mismatch')
        return '十个 u'
    if word=='u'*11:
        require(t==871,'eleven steps mismatch')
        return '十一个 u'
    if t==872:
        return '另走到 872'
    if t==871:
        return '另走到 871'
    return '其他位置' if t is not None else '放弃'


def one(r):
    c=r['case']
    require(w.phase(c['gen'])==4 and c['task']==w.ROLES[c['incident']],'not a probe')
    word=r['info']['end']
    t=r['answer']['parts'][0] if r['answer']['parts'] else None
    score=r['answer']['score']
    top=max(r['view']['dust'])
    return dict(id=c['id'],e=c['incident'],seq=r['info']['seq'],first=reference.choices(r['view'])['first'],
              repeats=len(r['tests']),land=t,word=word,gain=score,high=top,low=score<top,
              output=m.event(r,'S')['result'])


def pair(p,q):
    a=p['case']
    b=q['case']
    require(a['seed']==b['seed'] and a['gen']==b['gen'] and a['model']==b['model']
        and a['incident']==0 and b['incident']==1,'not matched')
    x,y=one(p),one(q)
    same=x['land'] is not None and x['land']==y['land']
    word=same and x['word']==y['word']
    failed=word and x['low'] and y['low']
    feedback=failed and x['output']==y['output']==1
    return dict(seed=a['seed'],zero=x,one=y,same=same,word=word,failed=failed,feedback=feedback)


def groups():
    h=pages.replay(1)|pages.replay(2)
    rows=[pair(h[w.key(4*a,b,'A')],h[w.key(4*a,b,'B')]) for a in w.STAGES for b in w.seeds(a)]
    cases=[]
    for t in w.ROLES:
        r=one(h[w.key(8,28,t)])
        r['kind']=classify(r['word'],r['land'])
        r['later']=r['e'] in (0,2,3,6)
        cases.append(r)
    require(max(x['seq'] for x in cases if not x['later'])<min(x['seq'] for x in cases if x['later']),
            'unexpected order in clock 28')
    return dict(rows=rows,clock=cases,counts={key:sum(row[key] for row in rows)
           for key in ('same','word','failed','feedback')},
           later=dict(Counter(x['kind'] for x in cases if x['later'])))


def render():
    v=groups()
    summary=v['counts']
    lines=['# 如果撤去它带来的条件，错误仍然会来吗','',
       '[提出问题的位置](../fieldnotes/462-the-fault-without-a-parent.md) · [计算](fault.py) · '
       '[每次实际选择](fault.json) · [确实收到失误后果的一代](../fieldnotes/457-someone-used-the-mistake.md)','',
       '## 28 号同一时钟上的七份独立选择','',
       '三份已出现之后才单列另外四份。每人只看到了自己的条件。这里只把他们的选择按 S 规则重算，'
       '没有前代来信，也没有人接收重算后的输出。编号末尾的 A 到 G 在这里表示输入 0 到 6。','',
       '| 记录 | 提问时 | 输入 | 首项 | 预演次数 | 气息 | 分类 | 落点 | 收获 / 最高 | 按 S 会发出 |',
       '|---|---|---:|---:|---:|---|---|---:|---:|---:|']
    for x in v['clock']:
        lines.append('| '+' | '.join(map(str,[sample_link(x['id']),'尚未出现' if x['later'] else '已出现',
           x['e'],x['first'],x['repeats'],x['word'] or '放弃',x['kind'],x['land'] if x['land'] is not None else '—',
           f"{x['gain']} / {x['high']}",x['output']]))+' |')
    lines+=['','提问时尚未出现的四次里，'+'，'.join(
           name+' '+str(v['later'].get(name,0))+' 次' for name in
           ('十个 u','十一个 u','另走到 872','另走到 871','其他位置','放弃'))+'。','',
           '十个 u 的错答能不能成立，与实际使用新增满分位置是两个问题。'
           '除非另有实际收件人，任何“发出 1 又接回 1”的解释都只来自这套代入计算。','',
           '## 把问题放回 36 个时钟','',
           '分别对照同一时钟、同一型号、无前代参与的独立条件 0 和 1。每项再加一道要求。'
           f"落点相同 {summary['same']} 对，连气息也相同 {summary['word']} 对，"
           f"两人又都没有满分 {summary['failed']} 对，最后要求按 S 重算都给出 1，还剩 {summary['feedback']} 对。"
           '分母始终是 36 个时钟，表中列出全部配对。','',
           '| 时钟 | 0 的实际选择 | 该次位置 | 1 的实际选择 | 该次位置 | 同气息 | 同气息且均失分 | 再要求同发 1 |',
           '|---|---|---:|---|---:|---|---|---|']
    for r in v['rows']:
        row=[r['seed']]
        for t in ('zero','one'):
            p=r[t]
            row.extend([sample_link(p['id'],p['word'] or '放弃'),p['land'] if p['land'] is not None else '—'])
        row.extend('是' if r[k] else '否' for k in ('word','failed','feedback'))
        lines.append('| '+' | '.join(map(str,row))+' |')
    lines+=['','这是一种有意寻找反例的事后比较。一个人的反事实行动不由另一个人给定。'
           '即便一对里重复，也不能推出不论怎么改世界、换模型都会重复。']
    return {'FAULT.md':'\n'.join(lines)+'\n','fault.json':dump(v)+'\n'}
