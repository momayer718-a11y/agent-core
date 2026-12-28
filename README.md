# Agent Core

**让工作可以跨过一次对话，也让接手的人有办法检验前人的决定。**

Agent Core 从一份单机执行账本出发，研究怎样用一套协议或命令行接口连接不同人的 Agent。团队可以各自选择模型、工具和工作方式。需要共同理解的是哪些工作已经完成，结论依赖什么，谁能继续操作，什么变化会让旧结果失效。

[运行账本](LEDGER.md) · [研究全景与复算](RESEARCH.md) · [已实现、未实现与路线图](ROADMAP.md) · [逐次研究笔记](fieldnotes/README.md)

## 最新一轮，十二代不用的记忆还能回来吗

我们让一条线失去价值十二代。在一半世界里保留它还要少得一分。每代换一个全新上下文，访客只能把一条线或一份空白留给下一位。第十三代突然让它有用，另设保持无用、擦掉线、主动装回原线的对照。

**到第二代结束，56 条路线都断过。** 收费组有 24 条路线连续交空十二代。重新计分后，4 条重建了自己的功能，另 4 条重建了相反的功能。24 条里没有一条同时恢复原分组和原端点。继续无收益时，24 条里没有一条让分组和新线共同指向某一种旧解。每路每个收益条件给了两次独立机会，这个分组在实验中途提出。

最像恢复记忆的例子来自第 15 图。两段相反的历史都沉寂了十二代，四位新人面对六种满分方案，交出了同一份答案。只看其中一边，会以为旧记忆稳定回来了。另一边同样稳定地重建了错误的过去。

![第十三代重建的结构分别符合自己的过去、相反的过去或无法单独确定过去](renewal/kin/toll/twins/dormant/outcomes.svg)

**我们看见了功能重建，也看见新出现的结构传到下一代。** 固定关系、解题习惯和当下收益仍在。仅凭一个熟悉的答案，无法判定具体历史连续存活。

[924 份访问总报告](renewal/kin/toll/twins/dormant/README.md) · [四份相同答卷](fieldnotes/414-four-identical.md) · [一次可以定位到具体世代的交接](fieldnotes/410-split-once.md) · [异常和审计](renewal/kin/toll/twins/dormant/AUDIT.md)

## 这和做一个 Agent 有什么关系

| 接手工作时容易犯的错 | 实验里发生过什么 | 工程上该检查什么 |
|---|---|---|
| 看到已有结果就继续执行 | 外部写入者可能仍在工作，数据库副本相同也能走向不同结果 | [先核对未决操作](rehearsal/README.md)，再决定是否重试 |
| 有旧工具就相信它 | 后一代拿到了检查代码，却写出了能放过残缺输入的合并程序 | 用[完整和残缺的输入](generations/README.md)一起复查 |
| 能找到工具就以为能接班 | 目录里有替代品，撤掉父能力后，旧引用仍会失效 | [记录依赖和撤回](capability_discovery/REGISTRY.md)，重新绑定后再测 |
| 答案一样就认定发生了继承 | 同一算式在切断反馈后也可能独立出现 | 对比[保留、移除和打乱](fieldnotes/080-stage.md)，把来源与功能分开 |

## 今天可以运行什么

**执行账本**使用 Python 标准库和本机 SQLite，面向单机上的受信进程。它管工作领取、预占、结算、重启和未知结果对账。任务怎么分、权限怎么给、答案对不对、外部操作有没有生效，仍由宿主核实。

~~~sh
python3 -B demo.py
python3 -B -m unittest -v test_agent_core
~~~

演示用临时数据库。第一次预占 4 个单位，结算 2 个单位，重开账本后读回单词数 3。数据库保存明文请求与回执，请使用私有目录并排除凭据。[实现](agent_core.py) · [接口与边界](LEDGER.md) · [七项账本测试](test_agent_core.py)

**研究目录**可以离线复算指定实验。先试一个不需要模型或 Git 历史的例子，从实际题面和终局重新计算每条路线。推荐 Python 3.12 或 3.14。

~~~sh
python3 -B renewal/kin/toll/twins/dormant/crosscheck.py
~~~

[全部研究入口](RESEARCH.md)收录了早期的执行原型、工具发明与接班、多代世界、未通过的检验和尚未启动的方案。研究程序不会随导入账本自动启动。

## 接下来的问题

把设备、身体、语言、工具和目标都换掉。原世界停止运转后，只在另一个世界里保留行动与后果之间的关系。再造一个外观完全相同、关系被打乱的世界。即使有人做出了熟悉的事，我们能否在不知道来历时，用事先约定的干预辨认它？

[未来的检验和工程门槛](ROADMAP.md) · [研究分支的实时记录](https://github.com/momayer718-a11y/agent-core/tree/research/agent-worlds)

---

**English** · Agent Core is a local SQLite ledger for trusted workers and a collection of reproducible experiments on handoff, evidence and rediscovery. Start with the [execution contract](LEDGER.md). The experiments use synthetic environments. Scheduling, authorization and external outcome verification stay with the host.

[Apache License 2.0](LICENSE)
