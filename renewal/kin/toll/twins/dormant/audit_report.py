"""A public roll-up of actions, local assertions and sensitivity to anomalous clocks."""
import json
from . import world as w, trajectory as tr, probes as p, unlabeled as u
from .surface import require


def read(name):
    return json.loads((w.HERE/name).read_text())


def counts(records):
    return dict(n=len(records),views=sum(r['info']['see'] for r in records),
                rejected=sum(r['info']['reject'] for r in records),
                trials=sum(len(r['tests']) for r in records),
                passes=sum(r['info']['end'] is None for r in records))


def subset(d,skip):
    rows=[x for x in d['rows'] if x['seed'] not in skip]
    cells={}
    for mode,items in p.groups_of(rows).items():
        require(len(items)==(14-len(skip))*(2 if mode=='L' else 4),'missing matched row')
        cells[mode]=dict(p.counts(items),made=sum(u.classify(x)['made'] for x in items))
    return cells


def audit(h,d):
    clock=read('chronology4.json')
    check=read('integrity.json')
    require(len(h)==check['verified']==clock['distinct_visitors']==924 and len(check['blocks'])==4,
            'incomplete manifest')
    gaps=clock['duration_exceptions']
    files=sum(r['files'] for r in check['blocks'])
    require(files==check['files'] and all(r['database_in_turn']==r['verified']==w.SIZE[r['stage']]
            for r in check['blocks']),'manifest or clock coverage')
    require(sum(len(r['later_receipts']) for r in check['blocks'])==check['late'],'missing reports')
    clocks={x['visit']:x for q in check['blocks'] for x in q['clock_offsets']}
    require(len(clocks)==len(gaps),'clock exception count')
    for r in gaps:
        z=clocks[r['visit']]
        require(z['after_start']+z['before_end']==r['wall_seconds'] and
                min(z['after_start'],z['before_end'])>=0 and
                abs(r['duration_ms']-r['wall_seconds']*1000)>1000,'clock reconstruction')
    flagged=sorted({h[x['visit']]['case']['seed'] for x in gaps})
    ops=counts(list(h.values()))
    require(ops['n']+ops['views']+ops['rejected']+ops['trials']==clock['distinct_commands'],
            'operation count')
    receipts=[read(f'receipts{i}.json') for i in w.STAGES]
    pubs=[read(f'publication{i}.json') for i in w.STAGES]
    return dict(operations=ops,clock=clock,scope=check,problem_seeds=flagged,
                receipts=receipts,publication=pubs,full=subset(d,[]),omit=subset(d,flagged))


def report(h,d):
    a=audit(h,d)
    q=a['operations']
    c=a['clock']
    b=a['scope']
    tab=tr.tab
    lines=['# 四班的记录怎样核对','',
           f"{q['n']} 位访客，{c['distinct_commands']:,} 次可见操作。查看 {q['views']} 次，有效试算 {q['trials']} 次，被拒 {q['rejected']} 次，另有 {q['n']} 次终局，其中放弃 {q['passes']} 次。结果包含所有已分配的人。", '',
           '## 逐班封存和双重回读','',
           '前三班各四代，每代 56 人。末班每个位置是单独的上下文。主持只拿匿名名册，要求逐次新建、不得带入主持历史。访客只获准调用自己的入口。每人最多试算和查看合计十二次，终局关闭入口。下表的“峰值”由派出与完成事件顺序计算。','',
           '| 班 | 发出 | 返回 | 峰值 | 查看 | 有效试算 | 拒绝 | 终局 | 相符操作 | 工具越界记录 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for i,r in enumerate(a['receipts'],1):
        v=counts([x for x in h.values() if w.stage(x['case']['gen'])==i])
        lines.append(tab([f'[{i}](receipts{i}.json)',r['host']['started'],r['host']['returned'],
                     r['host']['peak'],v['views'],v['trials'],v['rejected'],v['n'],
                     r['activity']['matched'],len(r['scope_exceptions'])]))
    lines+=['','每个数据库以真实终局落定，退出后用独立解码器核对得分、接线和下一份收到的入口。没有调取外部付费模型，也没有向访客发研究问题或宣告末代。每一次访问的公开记录保留有效试算及实际终局，拒绝只公布次数。','',
           '| 内置型号分配 | 第 1 班 | 第 2 班 | 第 3 班 | 第 4 班 | 合计 |',
           '|---|---:|---:|---:|---:|---:|']
    for model in w.MODELS:
        xs=[x['model_counts'].get(model,0) for x in a['receipts']]
        lines.append(tab([model,*xs,sum(xs)]))
    lines+=['','型号按图、按代轮换。只有十四张底图和三种不同形状。各标签无法证明训练谱系互相独立。公开包不能证明服务端没有共享先验，应用也没有逐字导出每位访客的全部隐藏上下文。','',
           '## 到达 GitHub 的次序与延迟','',
           '| 班 | 访问提交 | 数据库归档 | 入口关闭 | 远端核对 | 批量 × 次数 | 重试 | 封存至确认中位秒 | 最长秒 |',
           '|---|---:|---:|---:|---:|---|---:|---:|---:|']
    for i,r in enumerate(a['publication'],1):
        batches='、'.join(str(n)+' × '+str(freq) for n,freq in sorted(r['batch_sizes'].items()))
        lines.append(tab([f'[{i}](publication{i}.json)',r['visits'],r['archived_databases'],r['closed_gates'],
                     r['remote_checks'],batches,r['push_retries'],r['seconds_median'],r['seconds_max']]))
    lines+=['','每次访问一条独立提交，同时更新该班当时的索引。若前一份尚在推送，后续多条提交可能同一次推送确认。封存到远端有延迟，期间保留原提交与中断，绝不据此重抽。参看[入库时间线](TIMELINE.md)、[第三班](../../../../../fieldnotes/398-last-handover.md)、[末班名册启动](../../../../../fieldnotes/399-scoring-opens.md)和[中断记录](../../../../../fieldnotes/409-the-interruption.md)。','',
           '## 时间异常与分代边界','',
           f"原始时长一致性检查未通过。{c['duration_agree']} 份的整秒起止差和应用另报时长相差至多一秒，{len(c['duration_exceptions'])} 份超出。没改时间戳。两次独立回读都得到同一批身份、操作和时间，{c['strictly_separated_boundaries']} 个相邻世代的最迟结束都早于下一代最早开始。未用时长预测任何行为。",'',
           '| 位置 | 起止差秒 | 应用时长毫秒 | 数据库写入距开始秒 | 距结束秒 |',
           '|---|---:|---:|---:|---:|']
    offsets={v['visit']:v for r in b['blocks'] for v in r['clock_offsets']}
    for r in c['duration_exceptions']:
        k=r['visit']
        z=offsets[k]
        lines.append(tab([f"[{k}]({w.NAMES[r['block']]}/{k}.md)",r['wall_seconds'],r['duration_ms'],
                          z['after_start'],z['before_end']]))
    lines+=['',f"本机复查 {b['files']:,} 个已留存文件的摘要。{b['verified']} 个终局数据库的最后写入均在相应会话起止内，按整秒判断。后台生成的封存清单有 {b['late']} 份文件时间晚于访客结束整秒。数据库写入到清单生成的最大间隔为 {b['max_ms']:,} 毫秒。两种文件的时间与应用另报时长是不同观测。详见[时长核对](chronology4.json)和[额外核对](integrity.json)。",'',
           '## 如果去掉涉及时间异常的整张底图','',
           '标记图为 '+ '、'.join(str(x).zfill(2) for x in a['problem_seeds'])+'。即使偏差发生在前一代或一条分支，这里也把该图的所有末代观测一并移出。主分析仍保留全部。自洽要求线单独指定当班所交的全保分组，联合还要求选对自己路线的分组。','',
           '| 范围 | 条件 | 访问 | 满分 | 原分组 | 自洽 | 联合 | 原样联合 |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for k,name in [('full','全保留'),('omit','整图去掉')]:
        for mode,v in a[k].items():
            lines.append(tab([name,mode]+[v[tag] for tag in ('n','top','hit','made','joint','exact_joint')]))
    lines+=['','## 第三方可以从公开材料查到哪里','',
           '在 research/agent-worlds 分支的仓库根目录用 Python 3.12 或 3.14 标准库运行。完整历史需要包含[本轮开始前的提交](https://github.com/momayer718-a11y/agent-core/commit/9f2b4bbdd4b80b1ce3a2497d4db1e5611907449f)。只有文件快照时，去掉第二行的 --history。','',
           '~~~sh','python3 -B renewal/kin/toll/twins/dormant/crosscheck.py',
           'python3 -B -m renewal.kin.toll.twins.dormant.reproduce --history --exhaustive',
           'python3 -B -m unittest discover -s renewal/kin/toll/twins/dormant -t .','~~~','',
           '第一个程序仅用独立的文字解码器和标准库。从原题面、有效试算和终局复算每位的得分，另从固定线而非预设分类还原方向、连续、清空和联合命中。第二个程序从上一轮还原本轮起点，穷举 2,247,336 个候选动作，比对两套计分、逐次入口与终局、分析表、图、事前方案与留出预测，以及每次 Git 提交中的答卷和当时的索引。第三个命令只用离线合成回归例。','',
           '公开复算可以检查汇总与公开证据的相容性。应用身份、完整操作权限记录、数据库撤回、文件时间、实际推送与确认事件需要本机原件验证。原始资料和本机路径不随仓库发布。[本机检查程序](integrity.py)与[公开复算程序](reproduce.py)分开。','']
    return '\n'.join(lines)
