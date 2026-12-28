"""Commit order relative to visit publications. This is not an observation timestamp."""
from pathlib import Path
import re
from . import history as h
from .surface import require

URL='https://github.com/momayer718-a11y/agent-core/commit/'
PATH=re.compile(r'A\tafterlight/(first|second|prism/visits|relay/visits)/\d\d-\d\d-[A-Z]\.md')
NOTE=re.compile(r'A\tfieldnotes/([0-9]{3})-[a-z-]+\.md')


def sequence(full=True):
    records=[]
    n=0
    added={}
    forecast={}
    for sha,items in h.log(h.git('rev-parse','HEAD').strip()).items():
        if n==792:
            break
        if any(PATH.fullmatch(item) for item in items):
            n+=1
            continue
        for item in items:
            if item.split('\t')[-1] in ('afterlight/reference.py','afterlight/reference.json'):
                require(item.startswith('A\t'),'edited comparator')
                added[item[2:]]=sha
            if item.split('\t')[-1] in ('afterlight/forecast.py','afterlight/forecast.json'):
                require(item.startswith('A\t'),'forecast amended')
                forecast[item[2:]]=sha
            match=NOTE.fullmatch(item)
            if match:
                path=Path(item[2:])
                title=(h.BASE/path).read_text().splitlines()[0].removeprefix('# ')
                require(title.startswith(match[1]+' · '),'bad fieldnote')
                records.append((int(match[1]),n,sha,title,path))
    observed={i:count for i,count,*_ in records}
    require(len(observed)==len(records) and sorted(observed)==list(range(415,max(observed)+1)),'note coverage')
    baseline=next(commit for i,_,commit,*_ in records if i==419)
    require(len(added)==2 and set(added.values())=={baseline},'missing published baseline')
    require(observed[417]==0 and observed[419]<18 and observed[423]<288 and observed[440]<288 and
            observed[443]<288 and observed[445]==288,'early question misplaced')
    require(observed[429]<576 and observed[438]<630 and observed[439]<630 and
            observed[446]<630 and observed[449]<630,'follow up already started')
    stamp=next(commit for i,_,commit,*_ in records if i==477)
    require(len(forecast)==2 and set(forecast.values())=={stamp} and 576<=observed[477]<630,
            'forecast not committed at stated time')
    if full:
        require(n==792,'not complete')
    return records


def report():
    records=sequence()
    lines=['# 提问题的时候，已经公开了多少结果','',
           '沿研究分支逐次提交读到第 792 份为止。下表的数字是**本条提交之前已有的实访记录数**。'
           '不把代码测试、重算、重复读回、推送重试或本页算作访问。'
           '实际行动、观察者第一次看到结果和 GitHub 收到提交之间会有时差。'
           '此处的先后只检验公开次序，不能证明想法最早何时产生。','',
           '## 先找到分界','',
           '| 累计范围 | 本次新增 |','|---|---|',
           '| 1–288 | 探索组。18 位初生者、72 位第二代、72 位第三代、126 位独立探针 |',
           '| 289–576 | 留出验证。四批人数与顺序同上 |',
           '| 577–630 | 换序追查，54 位独立来访，不传给下一班 |',
           '| 631–792 | 固定时钟接力，18、72、72 位，开头已给定条件 1 |','',
           '主要判据随 417 一起提交。三种简化选择在 419 具体化，当时已见过一部分初生者。'
           '440 点名留出组第 20 号。448 在部分预测失败后提交核对程序。'
           '后两组分别由 423 和 438 提出，后续程序与名册见 429、439。'
           '441 的预演数有误，按 442 勘正。446 是接力时序复核器修正。477 在接力实访前写入逐位预测，允许在这一点前看到部分换序结果。','',
           '| 此前累计 | 记录 | 在研究分支核对 |','|---:|---|---|']
    for _,n,sha,title,path in records:
        lines.append(f'| {n} | [{title}](../{path}) | [{sha[:8]}]({URL}{sha}) |')
    lines+=['','收尾核对见[完整记录](AUDIT.md)。[生成程序](timeline.py)从研究分支读取 Git 历史。'
           '主分支保留同一份可复算快照，历史提交留在研究分支。']
    return '\n'.join(lines)+'\n'
