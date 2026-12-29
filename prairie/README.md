# 原野 · 一个环境怎样开始使用计算？

[上阶段](../wake/fourth/RESULTS.md)曾看到工具摆放改变接手者的选择。这次从没有访客、模型、任务和个体编号的世界起步。模型能否被利用是开放问题。若固定回弹已经足以解释，停在物理层。

## 两种次序，允许中途停止

* A → B。先给标准的有限输入输出部件。观察环境实际怎样接入、取样、复用或弃用。根据已发生的往来反推更小的专用接口，冻结规则后在新世界替换。研究者写的适配器单列。若离开原译码器就失效，仍属人工接口。
* B → A。先不给端口和消息格式，允许普通部件形成连接、改变连接或组合成可重复执行的变换。允许没有边界、没有协议。若候选结构存在，先预测它在未见输入和接线变更下的作用，再尝试抽取跨用途通用接口。观察者事后能编程模拟不算世界自己编程。

两条路都要与空接、固定替代、同成本错接和去掉计算后的表现比较。能量、局部传输、连接更新、通用计算、格式翻译及外部调度逐项标明来源。未出现自主触发、输入构造和输出反馈前，不把外部调用算作环境的动作。

## 分工

07 在资源建设中寻找由过去形成的新依赖。08 看偶然差异是否留下有代价的倾向。09 从无身份部件中寻找能预测故障的组合。10 追踪何处决定调用和改变后续行动。11 检查跨世界迁移或独立再发明。E1 核查宿主已做的决定，E2 用简单过程挑战解释，E3 在另一套规律下重验。各线独立保留分母、失败及原始时序。发现与新样本验证分开。

## 00 装置小试 01 · 先量出物理规则能做多少

同一个场中只让一个脉冲传播，每次走 32 格后消失。24 × 24 环面，每格随机为左转或右转，脉冲按该格方向转弯，离开时翻转该格。每次从随机位置与方向重新注入。边界、转向、翻转、注入与寿命全由宿主规定。没有目标、奖励、寻路、调度请求或计算端口。

固定 Python 3.14 的 Random，种子 6100 至 6163，全取 64 个场。先走 128 次。对同一场的副本只把第 129 次入射方向反转，随后 512 次入射完全相同。以每次结束的位置和方向作为读数。额外比较两种处理，均在第 129 次消失后实施。

1. 两边都继续翻转。
2. 各自冻结，保留第 129 次留下的差别，之后不可写。
3. 两边都还原到第 128 次结束的场，恢复正常翻转。此后任何差异均判装置失败。

逐种子记录初始差异格数、后续第 1–64、65–448、449–512 次的出口分歧数和终态差异格数。主要比较最后 64 次分歧占比的场内差，继续写入若未超过冻结就不支持放大。全部记录可由种子回放。停止于该批，不筛选活跃世界。即使有放大也只说明物理反馈足以传播差异，不证明维护、选择或智能。后续发现样本与本批隔离。

## 进度

[第十三阶段总报告 · 第一份工作能让远处的接线显出来吗？](thirteenth/RESULTS.md) · [九轮逐拍对照](thirteenth/CROSS.md) · [八线复核](thirteenth/AUDIT.md)

[第十二阶段总报告 · 只靠自己的动作，能分清谁受它影响吗？](twelfth/RESULTS.md) · [两条路径的对照](twelfth/CROSS.md) · [八线复核](twelfth/AUDIT.md)

[第十一阶段总报告 · 接通后的回流能养住救过它的路吗？](eleventh/RESULTS.md) · [两辆车的逐拍对照](eleventh/CROSS.md) · [八线复核](eleventh/AUDIT.md)

[第十阶段总报告 · 第一次绕行后，下一次还会断吗？](tenth/RESULTS.md) · [补给没有增加，空档却短了](tenth/CROSS.md) · [八线复核](tenth/AUDIT.md)

[第九阶段总报告 · 漏掉一次，旧痕能带出另一条路吗？](ninth/RESULTS.md) · [旧痕消失后，轻车如何回来？](ninth/CROSS.md) · [八线复核](ninth/AUDIT.md)

[第九阶段 · 漏掉一次，旧痕能把车引回来吗？](ninth/PLAN.md)

[第八阶段总报告 · 最初的帮手走了，谁会接上？](eighth/RESULTS.md) · [轻车怎样用上自己的旧痕？](eighth/CROSS.md) · [八线复核](eighth/AUDIT.md)

[第八阶段 · 最先供料的车永远离开了](eighth/PLAN.md)

[第七阶段总报告 · 第一次使用，能让别的过程回来维持它吗？](seventh/RESULTS.md) · [为什么少涂一条边比全停更糟？](seventh/CROSS.md) · [八线复核](seventh/AUDIT.md)

[第七阶段 · 第一次使用能否引来后续维护？](seventh/PLAN.md)

[第六阶段总报告 · 从未传过火的连接，靠什么等到起火？](sixth/RESULTS.md) · [两滴水能等多久？](sixth/CROSS.md) · [八线复核](sixth/AUDIT.md)

[第六阶段 · 一条暂时用不上的连接，靠什么留到有用的那天？](sixth/PLAN.md)

[第五阶段总报告 · 什么时候一个过程用上了另一个？](fifth/RESULTS.md) · [车开走后，谁还在排队？](fifth/CROSS.md) · [八线复核](fifth/AUDIT.md)

[第五阶段 · 共同世界与独立探索](fifth/PLAN.md) · [八个起点](fifth/INDEX.md) · [车流与预约灯的初判](fifth/PIVOT.md)

[第四批 · 哪些步骤已经可以交给环境？](fourth/RESULTS.md) · [八线两段登记](fourth/INDEX.md) · [同一条传信规则](fourth/CROSS.md)

[第三批 · 八线结果与门板路线](third/RESULTS.md) · [八个独立世界与事前登记](third/INDEX.md)

[第二批 · 八线结果和隔拍复查](second/RESULTS.md) · [八种新装置与独立登记](second/INDEX.md)

[00 首批物理对照结果](REPORT.md)。[八线首批结果与复核](first/RESULTS.md) · [各自的登记与反例](first/INDEX.md)。下列链接保留起初的立题。

* [07 · 谁创造了后来必须解决的问题](https://github.com/momayer718-a11y/agent-core/blob/fe989f3fbe9317e50c7107355bb96c39bda3379f/wake/lab07/prairie/START.md)
* [08 · 偶然倾向会付出代价吗](https://github.com/momayer718-a11y/agent-core/blob/5b45582f5e17dba6fa6ae063e36bcfe82d2115bf/wake/lab08/prairie/START.md)
* [09 · 从无名部件中找出行动边界](https://github.com/momayer718-a11y/agent-core/blob/2afcf0fdc0f9f3a8b4342163b2f1150af553de0e/wake/lab09/prairie/START.md)
* [10 · 什么在决定使用计算](https://github.com/momayer718-a11y/agent-core/blob/0809e4efb936914a78c8e22d23b18e60e1fd6365/wake/lab10/prairie/START.md)
* [11 · 换一片环境还能延续吗](https://github.com/momayer718-a11y/agent-core/blob/cf1a0b96438f669edb26d1dd8206493464a945d4/wake/lab11/prairie/START.md)
* [E1 · 谁在替环境做决定](https://github.com/momayer718-a11y/agent-core/blob/e12721b4475a1b06af6f31e00dbec2be0b8b388c/wake/application/prairie/START.md)
* [E2 · 简单物理能解释到哪里](https://github.com/momayer718-a11y/agent-core/blob/240e951f2bb5f655557bd088d88dffead0413197/wake/shadow/prairie/START.md)
* [E3 · 换掉物理规律后还会出现吗](https://github.com/momayer718-a11y/agent-core/blob/ab643ff0f2496d56dcba3bc8a324434ad9abc16b/wake/transfer/prairie/START.md)

[00 小试 02 登记](bridge.md) · [为什么连续输入会失败](bridge-results.md) · [全表](bridge.tsv)。研究者指定的角读法本身排除了动态成功，保留这次失败。
