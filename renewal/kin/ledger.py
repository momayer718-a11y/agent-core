"""Build the human-readable public cross-check table from the two redacted reports."""
import json
import sys
from . import counts, readout as rr
from .surface import require


def load(edition):
    root=edition.LIVE.parent
    report=counts.checks(edition)
    public=json.loads((root/'publication.json').read_text())
    receipts=json.loads((root/'receipts.json').read_text())
    return report,public,receipts


def report():
    first,second=studies=[load(k) for k in (counts.first,counts.second)]
    out=['# 可核对到哪一步','',
         '[主实验](README.md) · [配对实验](pulse/README.md) · [首场逐次](live/README.md) · [第二场逐次](pulse/live/README.md)','',
         '这里把当事人选择、宿主计价和观察者推演分开。两份事前方案分别固定了输入及主要判据。[主实验方案](PLAN.md)锁定在 6486120。[配货方案](pulse/PLAN.md)锁定在 b175aba，启动前的访问程序固定在 f00ad32。后续添加的分析程序不参与入口计分。','',
         '## 操作核对','',
         '| 任务 | 会话 | 查看 | 有效试算 | 拒绝 | 落定 | 放弃 | 合计动作 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|']
    labels=dict(N='排线',DE='两项工作任选一项',UV='同酬补线',PM='反转补线计价',F='不限容量配货',C='每口限一类')
    totals={}
    def line(title,row):
        return f"| {title} | {row['visits']} | {row['reads']} | {row['trials']} | {row['rejected']} | {row['visits']-row['passes']} | {row['passes']} | {row['actions']} |"
    for status,_,_ in studies:
        for k,row in status['stages'].items():
            out.append(line(labels[k],row))
            for col,v in row.items():
                totals[col]=totals.get(col,0)+v
    out.append(line('合计',totals))
    out+=['','每次看到的是一个单独的合成任务。两场共 416 个互不相同的访问会话标识，两次读取分别比对，两场之间也查过交集。标识不出本机。第一次查看计入动作，终局也是单独一步。拒绝的输入不计成零分。每页都有可脱离私有服务复算的面板、被接受的试算及最后决定。拒绝的输入另见[首场](../../fieldnotes/181-refused.md)和[配货](../../fieldnotes/192-three-items.md)。','',
          '## 分配与复核','',
          '| 分配标签 | 主实验 | 配货 |',
          '|---|---:|---:|']
    for name in sorted(set(first[2]['model_counts'])|set(second[2]['model_counts'])):
        out.append(f"| {name} | {first[2]['model_counts'][name]} | {second[2]['model_counts'][name]} |")
    out+=['','型号表示应用分配设置。各组的题目、难度、编号和展示次序共同变化，不能据此作型号排名或推断训练数据彼此独立。','',
          '| 本机核查的汇总 | 主实验 | 配货 |','|---|---:|---:|']
    def two(label,fn):
        out.append('| '+label+' | '+' | '.join(str(fn(p,r)) for _,p,r in studies)+' |')
    two('新发 / 返回',lambda p,r:f"{r['host']['started']} / {r['host']['returned']}")
    two('活动人数峰值',lambda p,r:r['host']['peak'])
    two('主持人名册读取',lambda p,r:r['host']['lists'])
    two('相对固定顺序的错位数',lambda p,r:r['host']['order_mismatches'])
    two('技术恢复',lambda p,r:r['host']['resumes'])
    two('工具权限例外人数',lambda p,r:len(r['scope_exceptions']))
    two('动作匹配 / 记录动作',lambda p,r:f"{r['activity']['matched']} / {r['activity']['actions']}")
    two('封存库 / 关闭入口',lambda p,r:f"{p['archived_databases']} / {p['closed_gates']}")
    two('访问独立提交数',lambda p,r:p['visits'])
    two('远端确认批数',lambda p,r:p['remote_checks'])
    two('远端重试',lambda p,r:p['push_retries'])
    two('远端确认秒数，中位 / 最长',lambda p,r:f"{p['seconds_median']:g} / {p['seconds_max']:g}")
    require(totals['visits']==416,'unexpected number of visits')
    out+=['','原始会话和数据库都只留本机。两场各有单独的 Lab 主持，只读取相应名册。新会话不继承主持人历史。每位的可见任务和权限单独发放，交件撤去入口。应用侧两轮独立读回访问活动，再与本机每步操作和终局逐一交叉核验。发布确认按本机封存到观察到远端已含该提交计，以秒为单位。','',
          '首场计划和初始空目录同步。第二场先登记计划，随后在 e81072b 新建空目录。首次检查多算这一个空目录，已改为逐场比对最初的空目录内容和提交，随后复原每一条访问提交当时的页面和总索引。校正只涉及核对方法。两场合计 416 条访问提交，407 批远端确认。另有一条研究问题提交标题误填，已在[第 191 条](../../fieldnotes/191-families.md)补记。未更改已发布历史。','',
          '[主场汇总](receipts.json) · [主场远端核对](publication.json) · [配货汇总](pulse/receipts.json) · [配货远端核对](pulse/publication.json)','',
          '## 在仓库根目录离线复算','',
          '使用 CPython 3.12 或 3.14。以下不新建模型会话，不访问业务服务，不推送。全量扫描还需支持 C++17 的本机编译器，临时二进制在运行完成后删除。完整重查提交顺序需要保留分支的提交历史。','',
          '~~~sh','python3 -B -m unittest discover -q',
          'python3 -B -m renewal.kin.reproduce',
          'python3 -B -m renewal.kin.reproduce --all --scan --history','~~~','',
          '默认核对两场公开访问、试算与选择、主要对照、计数。只想复算一部分，可以按下表给出 --group。未加 --scan 时，三个大规模搜索按保存的候选表和计数复核，不能据此声称重新遍历了全部图。','',
          '| 参数 | 复核范围 |','|---|---|',
          '| --group origins | 旧动作取材、规则全集、图的对称性与合法替代历史 |',
          '| --group first | 336 个合成面板及动作、去名安装上限、左右配对、补线 |',
          '| --group moments | 得分分布、交换、独立重排、最优指派、连续混合 |',
          '| --group traces | 实物相遇、匿名经历、未知价比、相同线数与逐步删除 |',
          '| --group second | 80 个配货面板、最优边界、带包和去包分组、50 项逆查、同距离反例及汇总 |','',
          '## 边界','',
          '公开复算能检查合成任务、行动记录、结论依赖的计算与内部一致性。它不含私人会话原件，不能独立证明模型身份或重现一次自由选择。文中所有反事实、枚举和额外抽样都没有充作新增访问。试验单元有同源、重复和左右换位，416 是独立新上下文的计数，不能当作独立历史数量。','']
    return '\n'.join(out)


if __name__=='__main__':
    rr.write_files({'AUDIT.md':report()},'--write' in sys.argv)
