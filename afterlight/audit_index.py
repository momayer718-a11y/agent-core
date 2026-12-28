"""Compile only the published aggregate checks. Private observations stay on their host."""
from collections import Counter
import json
from . import world as w
from .surface import require


def tables(upto=4):
    group=('探索','留出','换序','接力')
    names=['duration_exceptions','duration_exceptions','diagnostic_duration_exceptions',
           'relay_duration_exceptions']
    files=[json.loads((w.HERE/f'evidence{i}.json').read_text()) for i in range(1,upto+1)]
    data=['| 本机回读 | 封存 / 返回 | 并发峰值 | 已核动作 | 命令总数 | 预演 | 入口关闭 | 逐份提交 | 远端确认批次 | 重试次数 | 确认延迟中位 / 最长（秒） |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    total=Counter()
    models=Counter()
    gaps=[]
    technical=[]
    calls=0
    for i,f in enumerate(files,1):
        r=f['receipt']
        act,host=r['activity'],r['host']
        pub=f['publication']
        checks=f['cumulative']
        models.update(r['model_counts'])
        # 'closed' is accounted for by the frozen reader, outside the command errors.
        post=act.get('closed',0)
        require(post==int(i==2),'check any additional post-seal request')
        calls+=post
        tech=f['technical']
        technical.extend(tech)
        for item in tech:
            calls+=item['calls']
        for gap in checks[names[i-1]]:
            if gap.get('block',i)==i:
                gaps.append((group[i-1],gap))
        require(act['matched']==act['actions'] and act['visits']==host['returned']==pub['visits'],
                'unmatched activity')
        total.update(actions=act['actions'],commands=act['commands'],trials=act['trials'],n=act['visits'],
                     closed=pub['closed_gates'],remote=pub['remote_checks'],retry=pub['push_retries'])
        cells=[f"[{group[i-1]}](evidence{i}.json)",f"{act['visits']} / {host['returned']}",
               host['peak'],act['actions'],act['commands'],act['trials'],pub['closed_gates'],pub['visits'],
               pub['remote_checks'],pub['push_retries'],f"{pub['seconds_median']:g} / {pub['seconds_max']:g}"]
        data.append('| '+' | '.join(map(str,cells))+' |')
    require(total['n']==total['closed'] and total['commands']-total['actions']==calls and
            checks['distinct_commands']==total['commands'],'command or closure gap')
    require(models==Counter({k:total['n']//len(w.MODELS) for k in w.MODELS}),'model count')
    return dict(rows=data,total=total,models=models,gaps=gaps,technical=technical)

def render():
    v=tables()
    total=v['total']
    require(total['n']==792,'incomplete experiment')
    lines=['# 余光 · 复算与异议','',
           '[结果首页](README.md) · [作出判断以前的约定](PLAN.md) · [随实访累积的问题](TIMELINE.md)','',
           '## 什么可以自己核实','',
           '在仓库根目录，以 Python 3.12 或 3.14 运行。前两条可在主分支上执行。无需联网、模型、原机数据库或图形界面。'
           '第三条还要用保留了每次单独发布的研究分支完整历史。','',
           '~~~sh','python3 -B -m unittest discover -s afterlight -t .',
           'python3 -B -m afterlight.reproduce',
           'python3 -B -m afterlight.reproduce --history','~~~','',
           '1. [旧装置提取](extract.py)只读冻结的关系结构。重算 22 种响应，检查 720 个作用排列。'
           '逐个对照四种保留完整结构的解释。七次干预、当前读数和未来改变各自能说明多少，见[身份检验](RECOGNITION.md)。',
           '2. 从每份公开的动作与预演恢复落点、收益、题面和各代传递。'
           '主实验设计穷举了 476,280 个时钟落点情形，这个数字不计作模型访问。'
           '[另一套读法](crosscheck.py)单独核对主判据，[屏幕读法](screens.py)不读内部行号。'
           '程序比较两组汇总、追查报告、图片与离线页面。'
           '换序时核对每一个改动位置。接力时用真正接收者的记录核对上一步出口。',
           '3. 加入历史时，检查[主计划](history.py)、[换序](prism/history.py)、[接力](relay/history.py)的冻结文件，'
           '逐次验证 792 份单独提交及每次当时的索引。'
           '访问中作出的判断看[提交次序](TIMELINE.md)，其中注明了哪些已经看过一部分结果。'
           '远端推送偶有重试，按多条独立提交组成的批次重新读回，并不要求一次网络传输只含一人。','',
           '### 选做，在本机浏览器核对','',
           '在仓库根目录，变量 CHROMIUM 指向一份已安装且受信的本地 Chromium 可执行文件。'
           '只在临时目录放置测试副本和新浏览器配置，不需要登录。使用支持 360 与 1320 像素内容宽度的无头版本。','',
           '~~~sh','python3 -B -m afterlight.browser_check "$CHROMIUM"','~~~','',
           '[页面断言](lens_checks.js)逐份比对实际分数、原记录链接、预演和后人收到的条件。'
           '432 条前后关系包括截断后接到零影响的记录。另检验空白、隐藏地址交换、'
           '实际共测与单侧重算、全部 24 个见证问题。'
           '[程序](browser_check.py)对比两个宽度的结果。不执行此项也可以在本地打开 [lens.html](lens.html) 自己试。','',
           '## 只有原机能直接查的部分','',
           '下表来自本机核对，点击组名查看公开的合计。原始会话身份、入口、数据库、绝对时间与完整回执未发布。'
           '其他读者能检验汇总是否自洽、公开动作能否支持结果，无法仅凭仓库独立认证每个人的身份、权限和时间。','',
           *v['rows'],'',
           f"九种内置型号各 {v['models'][w.MODELS[0]]} 份。共 {total['actions']:,} 次仪器动作，"
           f"含 {total['trials']:,} 次有效预演。命令总数 {total['commands']:,}，"
           f"推送确认 {total['remote']} 批，重试 {total['retry']} 次。"
           '延迟取本机记录封存至收到远端分支确认的整秒时间差。推送尚未确认期间不放行下一个阶段。','',
           '四班共十二批，首轮四批、留出四批、换序一批、接力三批。回执与时间分两次读回，'
           '逐人核对不同会话、不同轮次、命令唯一，检查 11 个阶段边界前后严格分离。'
           '不同内置型号的标签与上下文隔离不能保证训练来源独立，或完全消除同一应用的公共说明与先验。','',
           '逐位派发时交叉核对了型号、上下文不继承、顺序、推理档。'
           '见[第一班](allocation1.json)、[第二班](allocation2.json)、[第三班](allocation3.json)、'
           '[第四班](allocation4.json)。未逐字审阅主持内部转发给每位访客的提示文字。'
           '能核对的是发给主持的要求、每次可读的派发字段、实际调用和装置回执。'
           '入口边界通过发放与审计检验，不能当成面向不受信代码的安全沙箱。','',
           '### 时长差异','']
    lines+=['按整秒起止时间之差换算毫秒，减回执所报时长。只列绝对值大于 1,000 毫秒者。'
           '保留原读数，不靠修正时间或删除样本换取通过。','']
    if v['gaps']:
        lines+=['| 组 | 记录 | 相差毫秒 | 同时段有推送重试的序号 |',
                '|---|---|---:|---|']
        for label,err in v['gaps']:
            retries='、'.join(map(str,err['overlapping_push_retries'])) or '无'
            lines.append(f"| {label} | {err['visit']} | {err['difference_ms']} | {retries} |")
        lines+=['','上列差异为预先采用的时长核对报告。重试与访客在时间上相交，不能单凭重合断定原因。']
    else:
        lines.append('本轮记录没有超过核对容差的时长差异。')
    lines+=['','### 保留的技术偏差和更正','',
         '- [02-09-S](first/02-09-S.md) 启动时把自己的入口文件名写了两次。'
         '操作系统在进入仪器前拒绝。原访客随后在同一入口完成。'
         '[原命令检查](audit.py)未通过这一例。另用[独立复核](review.py)核对该失败没有产生动作、'
         '重试没有改用其他入口。见[原始异议](../fieldnotes/427-one-extra-path-component.md)。',
         '- [07-20-S](second/07-20-S.md) 先提交 wiahve 得 32 粒，随后用同一个词请求预演。'
         '后一次只得到“已封存”，没有返回试算值。冻结的核验按一次已封存后的命令计算，没有增加有效预演。'
         '两份回执另按[原机检查](evidence.py)核对。见[结算顺序](../fieldnotes/472-too-late.md)。',
         '- 主持报告 [04-13-E](first/04-13-E.md) 的派发少一处空格。'
         '没有可读的逐字副本支持独立确认。实际命令核对通过。'
         '[探索组收尾](../fieldnotes/445-close-discovery.md)另列整钟排除的结果。',
         '- [441](../fieldnotes/441-who-closed-the-loop.md) 曾漏记一次预演。'
         '[442 更正](../fieldnotes/442-one-uninformative-preview.md)核过位置 468 在两种条件下得分相同。'
         '没有改写原笔记或来访记录。',
         '- 接力时序检查器中同名变量会遮蔽导入。'
         '[446 披露](../fieldnotes/446-before-the-clock-check.md)后保留原件，采用'
         '[仅改导入名的复核件](relay/time_review.py)及[对应测试](relay/test_timing.py)。'
         '装置、名册和原时序都没有动。','',
         '## 本轮没有验证的结论','',
         '关闭可操作入口，不等于抹除历史档案或模型训练中的一般知识。'
         '保留的是一张指定层次的干预关系表及重数，规律的延续有宿主提供的部分。'
         '即使三代真实相连，也不能证明任何一段经历拥有意图或在两个世界之间保持了个人身份。'
         '文中“访客”是独立模型会话。所有测量来自合成任务。没有训练模型，也没有接入外部业务。']
    return '\n'.join(lines)+'\n'
