"""No realized outgoing wire in twelve generations: count routes, not duplicate observations."""
from . import world as w, trajectory as tr, metrics as m, probes as p, unlabeled as u
from .surface import require

FIELDS={'hit':'原分组','made':'任一自洽单向组合','joint':'原方向联合','exact_joint':'原样联合'}
SETS={'empty':'十二次交空','strict':'且从未写过原分组或原方向','real':'交空且起点来自真实访客',
      'strict_real':'严格子集内的真实起点'}


def selected(h):
    found=[]
    for b in w.SEEDS:
        for t in w.COLD:
            trail=m.chain(h,b,t)
            if any(trail['word']):
                continue
            old=p.trail(h,b,t)
            seen={k:old[k]['full']['generations'] for k in ('hit','code','same_wire')}
            strict=not (seen['hit'] or seen['code'])
            source=trail['source']
            q=[h[w.key(g,b,t)] for g in range(1,13)]
            require(not any(x['view']['input'] for x in q[1:]) and q[0]['view']['input'],'missing link')
            found.append(dict(seed=b,task=t,id=f'{b:02}-{t}',start=trail['start'],source=source,
                              trials=sum(len(x['tests']) for x in q),rejections=sum(x['info']['reject'] for x in q),
                              seen=seen,empty=True,strict=strict,real=bool(source),strict_real=strict and bool(source)))
    return found


def compare(first,second,key):
    both=first[key] and second[key]
    return dict(neither=not (first[key] or second[key]),some=first[key] or second[key],
                both=both,identical=both and first['zone']==second['zone'] and first['out']==second['out'])


def summary(rows):
    result={'n':len(rows),'bases':len(set(x['seed'] for x in rows))}
    for a,b in ('WE','NZ'):
        s={}
        for prop in FIELDS:
            pairs=[compare(r['visits'][a],r['visits'][b],prop) for r in rows]
            counts={k:sum(x[k] for x in pairs) for k in ('neither','some','both','identical')}
            require(counts['neither']+counts['some']==len(rows) and
                    counts['some']>=counts['both']>=counts['identical'],'full roster')
            s[prop]=counts
        result[a+b]=s
    return result


def compute(h,d):
    data=selected(h)
    rows={v['id']:v for v in d['rows']}
    for obj in data:
        current={}
        keys=[w.key(13,obj['seed'],obj['task']+k) for k in 'WENZ']
        for k in keys:
            probe=rows[k]
            require(not (probe['incoming'] or probe['before'] or probe['effective_clear']),'wire was present')
            fields={t:probe[t] for t in ('id','zone','out','hit','code','joint','exact_joint','score')}
            current[k[-1]]=dict(fields,made=u.classify(probe)['made'])
        panels=[h[k]['view'] for k in keys]
        require(panels[0]==panels[1] and panels[2]==panels[3] and
                dict(panels[2],points=1)==panels[0] and len({rows[k]['model'] for k in keys})==1,
                'mismatched repeats')
        obj['visits']=current
    return dict(summary={k:summary([q for q in data if q[k]]) for k in SETS},rows=data)


def report(d):
    lines=['# 中间每次都空，末代还能重复做出来吗','',
           '看到[一条十二代一直交空的路线](../../../../../fieldnotes/404-twelve-empty.md)后加做的[分组检查](../../../../../fieldnotes/405-all-blank.md)。只筛前十二代，不看本次答案选人。每张图每种费用分两个方向各走一条路线。每路最后留下 W、E、N、Z 四人。本表中的 W、E 两人拿到同一面板、同一型号和空入口，N、Z 两人也相同，只有前两人有收益。','',
           '第一代看见过起点。严格子集要求每一次有效试算和终局都未写过原分组，也未写过任一能单独指定原分组的线。仅先后分开写过两部分也不能入选。被拒的输入不参与。四个范围互相重叠，不要相加。','',
           '## 每条路线在每项判据中最多算一次','',
           '原分组只查机区。自洽要求机区保全固定线、出口单独指向该机区。原方向联合再要求它属于该路起点。原样联合进一步要求原端点。“同一份”要求两次都符合且分组和端点同时相同。','',
           '| 范围 | 底图 | 路线 | 判据 | 开启至少一次 | 开启两次 | 开启同一份 | 无收益至少一次 | 无收益两次 | 无收益同一份 |',
           '|---|---:|---:|---|---:|---:|---:|---:|---:|---:|']
    for which,name in SETS.items():
        z=d['summary'][which]
        for key,label in FIELDS.items():
            v=[z[mode][key][k] for mode in ('WE','NZ') for k in ('some','both','identical')]
            lines.append(tr.tab([name,z['bases'],z['n'],label]+v))
    lines+=['','## 起点和四份原始提交','',
            '格内为统一编号下的分组与出口，点入可看当时的字母题面。旧分组和旧方向两列记录前十二代有效试算与终局中写出该项的世代数。这里只检查自己这一支。','',
            '| 路线 | 起点 | 曾写旧分组 | 曾写旧方向 | 严格 | W 计分 | E 计分 | N 无收益 | Z 无收益 |',
            '|---|---|---:|---:|---|---|---|---|---|']
    def cell(r):
        return f"[{r['zone'] or '弃'} / {r['out'] or '空'}](wake/{r['id']}.md)"
    for record in d['rows']:
        src=record['source']
        edge=record['start']
        start=f"[{edge}](../work/{src}.md)" if src else edge+' 补造'
        seen=record['seen']
        lines.append(tr.tab([record['id'],start,seen['hit'],seen['code'],'是' if record['strict'] else '否']+
                     [cell(record['visits'][k]) for k in 'WENZ']))
    lines+=['','[逐项计数](blanks.json) · [此前每代的实际出口](COLD-12.md) · [全部 56 路的对照](SHOCK.md)。严格组包含的只是这一实验中较少留下相关记录的路径。固定红蓝线、任务目标及模型带来的偏好仍在。','']
    return '\n'.join(lines)
