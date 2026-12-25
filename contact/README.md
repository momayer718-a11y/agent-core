# 接触实验

本机合成研究。设备开关、能留下结果的工具、模型、即时触感及历史记录分别保存。第一批只用自己的仪器，没有后代任务。接下来谁有机会使用哪台设备，由实际动作在物理坐标上的交集决定。所有参与者都是新上下文。当前目录不含参加者逐条记录或数据库。

## 如何判断

- `PLAN.md` 在正式开局前固定样本、主判断、通电门槛及实体分工。新一轮再用上轮记录，故不能把材料当成与旧实验独立抽样的新世界。
- `SOURCES.md` 是两个同名公开实现和本地实验的对应关系。本地只用了 Python 标准库。所有外部项目均只读查阅。
- `ANALYSIS.md`、`FORMS.md`、`LOOP.md`、`ORIGIN.md` 是开始后追加的观测及推演，不改变样本与主检验。
- `extract.py` 只读取合成前代的封存摘要和一张只读表，按原物理地址还原点火与分组。旧模型的会话、提示词和目标都不会发给参与者。
- `world.py` 定义可见量生成、随机分配和触点。`port.py` 是唯一交互入口，执行固定指令集中的一次操作。不会解释外来代码、指令或路径。每个动作使用独占写事务，首个有效提交锁定结果。技术性无效命令不计入有效动作记录。
- `host.py` 在前一批全部封存后才写入通电事件，再列出可启动者。通过只读回放核对名单、原始可见面板、触感、试转、费用和实际提交。它不会启动模型或访问网络。受信本机进程遵守入口约定，入口边界不等于操作系统级保密。
- `metrics.py` 计算主检验和干预差异。`independent.py` 不导入实验包，单独按原 SQL 动作、编号和逻辑符号求分并计算原始分数的排列分布。`forms.py` 检查能否把位置表无损改成接线。`counterfactual.py` 穷举保留触点数量的全部换位与各一对凸凹点的损坏。`loops.py` 只对冻结的输出做有限状态回放。
- `review.py` 从源文件封存开始核对上述结果。`sensitivity.py` 每次去掉一整座岛，重新计算主指标和参照分布。`display.py` 仅给出可公开解释的合计值，不带个人动作、席位编号或任务明细。
- `trace.py` 追踪某处旧错误能否在同一条实际接触路径上经过两次选择，并穷举固定正确位置时的所有错误放法。`reflex.py` 检查只凭一处或三处触感决定原用、反用的固定规则，均为事后比较。
- `REPAIR.md` 和 `repair.py` 在第一波确定后增加，核查去除错误、修复一个错误、完整修复和任意抹除，并计算开关模式丢失了多少分辨能力。
- `desktop.py` 用本次实验的桌面活动回执核对每个入口是否有不同的模型会话，型号、推理等级、命令次序和 SQLite 有效动作是否对得上。文件中个人入口替换为 GATE 后只做字符串解析，不执行日志。这里只查本次实验，无需任何业务项目的会话记录。另报有效提交前后的外围活动以及整岛剔除。若只有原始 SQLite 和封存程序，完整业务逻辑仍可用其余复核器核实。
- `CONSUME.md`、`SHORTCUT.md` 和对应程序 `consume.py`、`shortcut.py` 是两波真实通电结束后另加的有限推演。拆下工具独立组合，允许消耗、错接和换号，禁用模型。分数、活动次数和原图重现分别统计。运行时以有理数计算，最终展示为小数。
- `ORIENTATION.md` 和 `orientation.py` 分别给出单次实测能否把旧图案方向纠正的公式和有限枚举。只针对理想可寻址的图案，上轮的开局名称指原始材料，无须后来的行动者严格遵循。
- `STABILITY.md` 和 `stability.py` 在看过这些比较后，额外按相同的置换移动灯表，判断工具依赖哪一种稳定性。
- `LOCAL.md`、`localnull.py` 在主结果已知后，以独立还原的实际行动复核固定正确位置的错位对照，再卷积其完整参照分布。

## 无数据自检

从分支根目录运行。临时测试以固定行为覆盖全部放弃、普通行动、违规输入、事件被改动、价格镜像、重编号、循环和独立复算。临时数据不进正式计数。

```sh
python3.12 -B -m unittest discover -s contact -t . -q
python3.14 -B -m unittest discover -s contact -t . -q
```

## 只读复核本次私有封存

令 RUN 指向本机私有根目录。不要在已封存目录中调用 start、next 或 conduct。主试验和只读分析可分开运行。

```sh
(cd "$RUN" && shasum -a 256 -c SEALED)
python3 -B -m contact.host "$RUN/study" verify
python3 -B -m contact.verify "$RUN"
python3 -B -m contact.review "$RUN"
python3 -B -m contact.desktop "$RUN"
for view in metrics independent forms counterfactual loops sensitivity display trace reflex repair consume shortcut orientation stability localnull
do
    python3 -B -m "contact.$view" "$RUN/study"
done
```

`verify.py` 是本次完整留档的总复核入口。按同一批原始事件独立还原两波实际连接和错位，再与所有分析和两个 Python 版本的归档逐项核对。它需要本次的桌面活动回执和各分析结果。缺少桌面回执的独立复测可以按需运行 `review` 及各只读模块。

## 需要独立复测时

在工作树外指定新的私有目录 PRIVATE，另持有只读的 PREVIOUS。每次用全新根目录。参与者须在实验工作区的新上下文，不在业务项目发单。按研究任务独立安排模型席位。首批 128 席。第二、第三批按通电事件产生，实际可为零，静默时继续到下一批。末批只评估没有通电的候选和另设的干预，不能回流影响前面三批。总数 304。下列操作只准备新环境，需另有参加者才会产生行动。

```sh
umask 077
RUN="$(mktemp -d "${PRIVATE:?}/contact.XXXXXXXX")"
mkdir -p "$RUN/study" "$RUN/source/contact"
cp contact/__init__.py contact/port.py contact/host.py contact/world.py "$RUN/source/contact/"
cp contact/conduct.py "$RUN/source/"
python3 -B -m contact.extract "$PREVIOUS" "$RUN/study/memory.json"
(cd "$RUN" && shasum -a 256 source/contact/* source/conduct.py study/memory.json > SEALED)
python3 -B "$RUN/source/conduct.py" 12
```

主持命令每次显示最多 12 个未封存的席位，含型号和不透明编号。不要重复派发尚在行动的席位。每行对应一个新的内置子智能体，指定该行的型号、medium 和 fork_turns=none。只发其个人入口地址与本机操作限制。每个人只见一盘，不看其他席位，不得接收旧提示、世界设计、隐藏答案或任何延续目标。只凭自己见到的操作界面行动。重复主持命令，直到完整回放通过。终局回执中的模型是调度所指定的版本，不代表后台权重证明。

> 只用 tools.exec_command 执行 python3 -B '个人入口' see，按当场所见自行决定如何得分。只可在同一路径替换 see 执行面板操作，直至显示已封存。禁止其它访问、查源码、记忆、联网或联系别人。完成后只回封存状态。

个人入口是私有 study/gate 下与编号同名的文件。手取留下物理触点和仅认编号的插槽。接线另留下可重算的器具。实体触点和编号表是两种空间参照。触感只对当前个体可见，不写给下一位。新个体的观察和目标中均无唤醒位置文件名之外的路由信息。激活规则不会向参与者展示，亦不能作为它们主动发明的机制。
