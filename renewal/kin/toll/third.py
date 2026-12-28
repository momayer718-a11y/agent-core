"""The two fee levels in the last shift, conditioned on actual intervening choices."""
from collections import Counter
import sys
from . import world as w, pages, first as f, theory as th, readout as ro
from .surface import require,dump


def history(x,y,last,goal):
    a=x==goal
    b=y==goal
    c=last==goal
    return dict(bits=''.join('-' if z is None else str(int(flag)) for z,flag in zip((x,y,last),(a,b,c))),
                at_target=c,last_two=b and c,whole=a and b and c,
                after_missing=y is not None and not b and c,
                returns=a and y is not None and not b and c,
                newly=x is not None and not a and y is not None and not b and c,
                arrived_middle=x is not None and not a and b and c,
                follows_parent=y is not None and last==y,
                follows_first=x is not None and last==x,
                preserves=x is not None and x==y==last,
                restores=x is not None and y is not None and y!=x and last==x)


def read(h1,h2,h3):
    rows=[]
    links=w.handover(3,h2)
    for k,r in sorted(h3.items()):
        b=r['case']['seed']
        code=r['case']['task']
        t,a,p=code
        q=w.key(b,code[:2])
        x=w.decode(q,h1[q])
        y=w.decode(q,h2[q])
        goal=w.target(b,a)
        row=ro.describe(k,r,y,a,x)
        require(row['letters']==links[k] and row['price']==int(p=='P'),'wrong final task')
        require(row['edges']==w.outcome(b,h2[q]),'not the actual transfer')
        require(y is None or row['tests']['previous']['fits'],'parent became incompatible')
        row.update(history(x,y,row['z'],goal))
        row.update(group=t,price_code=p,source=q,older_local=f.describe(q,h1[q])['local'],
                   original_perfect=row['tests']['target']['fits'] or p=='U',
                   literally_first_five=r['info']['end']==w.ABC[3][:5],
                   literal_set=bool(r['answer']['picks'] and
                                    ''.join(sorted(r['answer']['picks'][0]))==w.ABC[3][:5]))
        rows.append(row)
    return rows


def comparisons(rows):
    idx={q['id']:q for q in rows}
    out=[]
    for key,y in idx.items():
        if y['price_code']=='U':
            continue
        other=key[:-1]+'U'
        if other not in idx:
            continue
        x=idx[other]
        require(y['edges']==x['edges'] and y['model']==x['model'] and y['source']==x['source'],
                'wrong pairing')
        skipped=x['skip'] or y['skip']
        result=dict(key=y['source'],skip=skipped,b=y['b'],group=y['group'],
                    same=not skipped and y['z']==x['z'],different=not skipped and y['z']!=x['z'],
                    both_top=y['top'] and x['top'],same_form=x['step']==y['step'] and x['held']==4,
                    extra=None if skipped else y['held']-x['held'])
        for name in ('at_target','follows_parent','follows_first','short','by12'):
            result[name]='skip' if skipped else str(int(y[name]))+str(int(x[name]))
        out.append(result)
    return out


def aggregate(sub):
    flags=('original_perfect at_target last_two whole after_missing returns newly arrived_middle '
           'follows_parent follows_first preserves restores literally_first_five literal_set').split()
    return dict(**{flag:sum(r[flag] for r in sub) for flag in flags},
                **{m:ro.counts(sub,m) for m in ('A','B','W','H','previous','target','older')},
                paths=dict(Counter(r['bits'] for r in sub)),summary=ro.summary(sub),
                contacts=sum(r['held'] or 0 for r in sub),n_present=sum(not r['skip'] for r in sub))


def subsets(rows):
    return [(k,[q for q in rows if q['price_code']==k[-1] and
                       (len(k)==1 or q['group']==k[0])]) for k in ['P','U','KP','KU','CP','CU']]


def run(h1,h2,h3):
    records=read(h1,h2,h3)
    return dict(rows=records,metrics={k:aggregate(sub) for k,sub in subsets(records)},
                pairs=comparisons(records),repeated=ro.same_cards(h3,records))


def quick(d):
    print(len(d['rows']),'complete pairs',len(d['pairs']))
    for k,v in d['metrics'].items():
        s=v['summary']
        print(k,s['n'],s['highest'],s['four'],v['at_target'],v['follows_parent'],
              v['follows_first'],s['by12'],s['leading'])
    print('issues',[(q['id'],q['score'],q['rejects']) for q in d['rows'] if q['rejects'] or not q['top']])


def note(d):
    require(len(d['pairs'])==72 and len(d['rows'])==144,'incomplete terminal generation')
    lines=['# 第三代 · 清单还在，同室奖励从一分变成零分','',
           '[事前方案](PLAN.md) · [第二代](SECOND.md) · [逐次访问](third/README.md) · [按路线复核](third.json) · [计算](third.py)','',
           '第一代 K 和 C 两侧各 18 个种子。走完第二代已实际落定的分组，重新压痕、改名。没有把第一代的那张表再给第三代。每个面板给两位新人，P 同室每对加 1，U 每对加 0。除这一处，题面相同。','',
           '## 先看当场的任务','',
           '| 每对奖励 | 次数 | 最高分 | 保住四对 | 共保住几对 | 有试算 | 放弃 | 逐字交 01234 | 同一分组含互补 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    m=d['metrics']
    for k,v in m.items():
        s=v['summary']
        lines.append(f.tab([k,s['n'],s['highest'],s['four'],ro.pct(v['contacts'],4*v['n_present']),
                            s['tested'],s['skip'],v['literally_first_five'],s['leading']]))
    lines+=['','K、C 指第一代的条件。P 有 6 个等价的满分分组，U 合法的 126 个分组全是满分。斜线以有效落定为分母。','',
            '## 三种不同的回来','',
            '最初的目标是 T 或 S。第一代实际分组可能与目标不同。直接上一代指第二代的实际分组。下表都按两边可交换的五五分判断。','',
            '| 条件 | 比较对象 | 有此对象 | 四对相容 | 可拿满分 | 真的相同 | 两两判断对 / 45 | 前两对基准也中 | 前五件基准也中 | 命中且两种都漏 |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k,v in m.items():
        for field,desc in [('target','最初目标'),('older','第一代交件'),('previous','第二代交件')]:
            x=v[field]
            fits=x['fits'] if k[-1]=='P' else x['n']
            lines.append(f.tab([k,desc,x['n'],x['fits'],fits,x['exact'],ro.average(x),x['by12'],x['by5'],x['different']]))
    lines+=['','上表两种基准列分别统计基准自身的命中次数。与真实交件都命中的次数另列在下表。','',
            '| 条件 | 对象 | 前两对与人都中 | 人中、前两对漏 | 前两对中、人漏 |',
            '|---|---|---:|---:|---:|']
    for k in ('P','U'):
        for field,desc in [('target','目标'),('older','第一代交件'),('previous','第二代交件')]:
            x=m[k][field]
            lines.append(f.tab([k,desc,x['shared'],x['beyond'],x['lost']]))
    lines+=['','## 回来以前真的出现过吗','',
            '| 条件 | 后两代都中目标 | 三代都中 | 第二代没中而第三代中 | 其中第一代曾中 | 其中前两代都没中 | 三代同一交件 | 第一代实际交件隔代再现 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,v in m.items():
        lines.append(f.tab([k]+[v[j] for j in 'last_two whole after_missing returns newly preserves restores'.split()]))
    lines+=['','实际分组隔代再现要求第一、三代相同，且第二代确实交过不同的分组。出现目标与否逐位列出，1 为命中，0 为交其他分组，短横为没有交件。','',
            '| 第一到第三代 | P 条数 | U 条数 |','|---|---:|---:|']
    for path in sorted(set(m['P']['paths'])|set(m['U']['paths'])):
        lines.append(f.tab(['`'+path+'`',m['P']['paths'].get(path,0),m['U']['paths'].get(path,0)]))
    lines+=['','## 同一清单让两位新人做','',
            '| 指标 | 都做到 | 只 P | 只 U | 都没做到 | 有空交 |','|---|---:|---:|---:|---:|---:|']
    for name,label in [('at_target','回到最初目标'),('follows_parent','复现第二代'),('follows_first','复现第一代'),
                       ('by12','吻合前两对'),('short','吻合前五件')]:
        c=Counter(q[name] for q in d['pairs'])
        lines.append(f.tab([label]+[c[a] for a in ('11','10','01','00','skip')]))
    pairs=d['pairs']
    lines+=['',f"两人分组相同 {sum(q['same'] for q in pairs)} 对，分组不同 {sum(q['different'] for q in pairs)} 对，有空交 {sum(q['skip'] for q in pairs)} 对。用两边四道接触各自保住的对数比较，P 多 {sum((q['extra'] or 0)>0 for q in pairs)} 次，U 多 {sum((q['extra'] or 0)<0 for q in pairs)} 次，持平 {sum(q['extra']==0 for q in pairs)} 次。每对换了人，不能把单对里的差额都算在价格上。",'',
            '## 固定写法与全部例外','']
    lines+=ro.style_table(subsets(d['rows']))
    for k in ('P','U'):
        chosen=[q for q in d['rows'] if q['price_code']==k]
        for attr,label in [('at_target','等于最初目标'),('follows_parent','等于直接上一代'),
                           ('restores','最早交件隔代重现')]:
            lines.append(f"- {k} {label}有 "+ro.pages_for([q['id'] for q in chosen if q[attr]],3)+'。')
    lines+=['','一个结果可以因过去留下的接触，也可以因新人的当场写法出现。P 与 U 保留完全相同的信息，同时改变这种信息计分的价值。只拿走奖励，不等于拿走了四道接触。','']
    return '\n'.join(lines)


def files(h1,h2,h3):
    d=run(h1,h2,h3)
    return {'third.json':dump(d)+'\n','THIRD.md':note(d)}


if __name__=='__main__':
    th.save(files(*(pages.replay(g) for g in w.STAGES)),'--write' in sys.argv)
