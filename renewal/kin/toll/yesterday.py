"""When a second-shift mistake becomes a valid third-shift answer.

Separate the old partition, old scoring rule, and a possible response pattern.
Only the actual next panel can have a visitor. All six alternative panels are calculations.
"""
import sys

from . import first, pages, prefix, readout, theory as th, world as w
from .surface import require,dump


def digits(b,z):
    if z is None:
        return None
    one=w.displayed(b,3,z)
    return one if '0' in one else ''.join(v for v in w.ABC[3] if v not in one)


def middle(k,record):
    b=record['case']['seed']
    y=w.decode(k,record)
    if y is None:
        return dict(key=k,skipped=True)
    r=readout.describe(k,record)
    old=r['edges']
    rotor=w.layout(b)['rotors'][2]
    new=w.outcome(b,record)
    require(w.trace(y,rotor)==new and th.kept(new,y)==4,'not a local print')
    words=w.print_edges(new,w.layout(b)['names'][3])
    alternatives=[]
    for z in th.candidates(old):
        alt=w.trace(z,rotor)
        alternatives.append(dict(z=z,as_digits=digits(b,z),contacts=w.print_edges(alt,w.layout(b)['names'][3]),
                                 held=th.kept(alt,y),same_list=alt==new))
    require(len(alternatives)==6 and (y in th.candidates(old))==r['top'],'different task')
    form=prefix.describe(k,record)
    require(not form['literal'] or r['held']==3,'not a split')
    scores=[v['held'] for v in alternatives]
    return dict(key=k,b=b,skipped=False,y=y,digits=digits(b,y),answer=r['action'],old=old,display=r['letters'],
                new=new,words=words,actual=th.kept(new,y),higher_trial=r['higher_trial'],
                before=r['score'],lost=not r['top'],literal=form['literal'],equivalent=form['equivalent'],
                alternatives=alternatives,held=scores,viable=scores.count(4),
                necessary=max(scores)<4,shortfall=4-max(scores))


def observe(a,record):
    k=record['case']['id']
    require(k[:-1]==a['key'] and k[-1] in 'PU','wrong link')
    r=readout.describe(k,record,a['y'])
    require(r['edges']==a['new'] and r['letters']==a['words'] and r['price']==int(k[-1]=='P'),
            'different panel')
    z=r['z']
    form=prefix.describe(k,record)
    same=z==a['y']
    old_points=20+th.kept(a['old'],z) if z else None
    require(not same or (old_points==a['before'] and r['held']==4 and not form['equivalent']),
            'impossible content and shortcut')
    if same and a['lost']:
        require(old_points<24,'not a former mistake')
    return dict(key=k,skipped=r['skip'],label=r['model'],action=r['action'],held=r['held'],score=r['score'],
                previous_points=old_points,same=same,repair=old_points==24,prior=a['literal'],
                literal=form['literal'],equivalent=form['equivalent'],
                repeated=a['literal'] and form['literal'],repeat_set=a['equivalent'] and form['equivalent'],
                baseline12=r['tests']['previous']['by12'],baseline5=r['tests']['previous']['by5'],
                outside=same and not (r['by12'] or r['short']))


def gather(h2,h3=None):
    require(len(h2)==342 and (h3 is None or len(h3)==144),'unfinished generation')
    visits=[middle(w.key(b,t+a),h2[w.key(b,t+a)]) for b in w.SEEDS for t in 'KC' for a in 'AB']
    skipped=[r['key'] for r in visits if r['skipped']]
    bad=[r for r in visits if not r['skipped'] and r['lost']]
    result=dict(n=len(visits),skips=skipped,best=len(visits)-len(bad)-len(skipped),
                rows=bad,losses=len(bad),unique_panels=len({tuple(v['display']) for v in bad}),
                distinct_seeds=len({v['b'] for v in bad}),witness=sum(v['higher_trial'] for v in bad),
                copied=sum(v['literal'] for v in bad),equivalent=sum(v['equivalent'] for v in bad),
                necessary=sum(v['necessary'] for v in bad),still_possible=sum(v['viable'] for v in bad))
    if h3 is not None:
        for r in bad:
            r['incoming']={k:observe(r,h3[r['key']+k]) for k in 'PU'}
        result['totals']={}
        for title,subset in [('全部失分',bad),('六种替换都不保全',[r for r in bad if r['necessary']]),
                             ('逐字前五',[r for r in bad if r['literal']])]:
            result['totals'][title]={}
            for k in 'PU':
                v=[r['incoming'][k] for r in subset]
                fields='skipped same repair literal equivalent repeated repeat_set outside'.split()
                result['totals'][title][k]=dict(n=len(v),**{f:sum(x[f] for x in v) for f in fields},
                    both12=sum(x['same'] and x['baseline12'] for x in v),
                    both5=sum(x['same'] and x['baseline5'] for x in v))
    return result


def status(flag):
    return '是' if flag else '否'


def initial(d):
    out=['# 昨天失分的交件，能改变今天的满分条件吗','',
         '[何时提出](../../../fieldnotes/256-yesterday-wrong.md) · [第二代](SECOND.md) · [六种替代与每次动作](yesterday.json) · [计算](yesterday.py)','',
         f"72 条真实后续路线中，第二代得 24 分的有 {d['best']} 份，合法而失分的有 {d['losses']} 份，空交 {len(d['skips'])} 份。失分来自 {d['distinct_seeds']} 个种子、{d['unique_panels']} 种不同清单。亲自试到过更高分的有 {d['witness']} 份。与清单连写前五个字符逐字相同 {d['copied']} 份，分组相同含互补 {d['equivalent']} 份。",'',
         '第二代的实际落定按槽内重新取四对，故第三代若原样复现它必能保全四对。这是宿主的必然结果。再固定种子、编号及转盘，逐个改用第二代当时能拿满分的六种分组。看原来的失分分组与这六份新清单各有几对相容。每份答案只压一次，若恰好重合也不合并。','',
         '| 第二代 | 接触清单 | 终局 | 得分 | 见过更高 | 逐字前五 | 该分组换成数字 | 真正交下去的四对 | 六次替代各保几对 |',
         '|---|---|---|---:|---|---|---|---|---|']
    for r in d['rows']:
        out.append(first.tab([readout.pages_for([r['key']],2),' '.join(r['display']),r['answer'],r['before'],
                              status(r['higher_trial']),status(r['literal']),r['digits'],' '.join(r['words']),
                              ' '.join(map(str,r['held']))]))
    out+=['',f"实际 {d['losses']} 份全部可以保住四对。换成六种当时的满分分组，在 {d['losses']*6} 次替换中，{d['still_possible']} 次仍能保全。逐份看，{d['necessary']} 份只要改成任一种满分交件就会失去保全机会。",'',
          '数字统一写含 0 的一侧。上表包括所有第二代失分且按原计划得到后继的位置。若无交件就没有可追踪的分组。空交位置为 '+readout.pages_for(d['skips'],2)+'。','',
          '这些计算限制的是固定转盘与六个替代。换成另一台机器、让第二代交另一个低分分组，结论可能不同。第三代 U 没有奖励差，即便一对都没保住也能满分。','']
    return '\n'.join(out)


def last(d):
    out=['# 后人接回失分分组了吗，还是又出现了同样的错误','',
         '[只看第二代时的名单](YESTERDAY.md) · [完整结果](today.json) · [计算](yesterday.py) · [第三代](THIRD.md)','',
         '只看事前就会通往第三代、第二代交了合法失分分组的位置。拿第三代的实际落定回到第二代清单上打分，检验是否能补回当时丢掉的分数。P 每对加一，U 每对加零。','',
         '| 范围 | 价格 | 数量 | 空交 | 接回旧失分分组 | 旧题能满分 | 逐字前五 | 前后都逐字前五 | 接回且前两对也中 | 接回且 01234 也中 | 接回且两者都漏 |',
         '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for title,both in d['totals'].items():
        for k,row in both.items():
            out.append(first.tab([title,k]+[row[t] for t in 'n skipped same repair literal repeated both12 both5 outside'.split()]))
    out+=['','三组互相重叠。前两对基准会再补较早落单的一件。接回含互补的另一组。逐字前五要求提交顺序完全相同，比较的是各自清单中的头五个字符。','',
          '| 来源 | 第三代 | 实交 | 得分 | 保住新几对 | 旧题得分 | 接回旧交件 | 前后都逐字前五 |',
          '|---|---|---|---:|---:|---:|---|---|']
    for r in d['rows']:
        for k,t in r['incoming'].items():
            out.append(first.tab([readout.pages_for([r['key']],2),readout.pages_for([t['key']],3),
                                  t['action'] or '空交',t['score'],t['held'] if t['held'] is not None else '—',
                                  t['previous_points'] or '—',status(t['same']),status(t['repeated'])]))
    out+=['','接回旧失分分组必定保全当前四对，也就不可能是继续抄清单头五个字符。再做出一个能在旧题拿满分的分组又是另一件事。全程只读终局和试算，没有据此给任何人认定动机或内部算法。','']
    return '\n'.join(out)


def files(h2,h3=None):
    d=gather(h2,h3)
    if h3 is None:
        return {'yesterday.json':dump(d)+'\n','YESTERDAY.md':initial(d)}
    return {'today.json':dump(d)+'\n','TODAY.md':last(d)}


if __name__=='__main__':
    th.save(files(pages.replay(2),pages.replay(3) if '--later' in sys.argv else None),'--write' in sys.argv)
