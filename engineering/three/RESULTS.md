# 第一次犯错之前，环境能先看出哪部分经验有问题吗？

**有时能。它需要事先可见的变化，还得知道这处变化会影响哪件事。** 在一次补给试验里，平常做甲（q0），甲的表动。第 9 次做甲时，乙（q2）的表动了。此后连续多次工作都做对了。到第 15 次，做乙却让甲的表掉到正常范围以下。沿用旧对应会暂停甲。根据刚才的运动，实验方案把同一个警报移给乙。第 27 次乙第一次没发够货，警报已经在那里等了十多次工作。

只换一件事，让同步运转的另一条线负责交货。看得见的请求、读数和警报完全相同，第一次缺货却变成第 25 次的甲。这个例子给出了能提前发现的条件，也给出了仅凭这些记录做不到的事。[逐项回放和配对反例](LINKS.md)

[两个目标](PLAN.md) · [使用本机 0.3](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/WARNING.md) · [复算入口](README.md) · [独立问题](IDEAS.md) · [上一阶段](../two/RESULTS.md)

## 工程已经能做什么

- **按请求暂缓。** 先用过去的工作拟合旧表和常态。每次先登记整张表的风险范围，才给下一项请求，再收结果。旧建议、当时的理由和其余仍可用的选择分开保存。已知反例不能被一次正常读数冲掉。检查点用于识别旧副本和重复提交。建议从不授予执行权限。
- **核实一次真实离线接手。** 一位未接触现场前史的内置智能体操作本机命令。第 2 项曾提前暂停，但第 1 项的回执迟到。补完才知道真正的首错在第 1 项，系统漏报。12 条旧事件原样保留，只增加反馈和下一次准备。另做的掉线、重放和并发检查不算第二位接手者。[现场和程序回放](HANDOFF.md)
- **把提醒放在现有工具旁边。** 在 1,344 次新的本机 `compare` 调用中，64 次因编号重复而拒收。旧表会错误预测为通过，其中 40 次事前被标出。另误停 40 条正确建议，仅缩进变化就贡献 24 条。完整文件到手后仍应直接核对编号。[七组试验](PILOT.md)
- **检查对应是否可疑。** 另交付一个[只读查看器](drift.py)，能从建议记录里指出哪次工作之后动了另一组表。实验中的自动重排没有接入正式建议。若仪表来自另一条线，重排会让结果更差。

0.3.0 在受信本机安装并核对了 45 个模块文件。Python 3.11、3.12、3.13、3.14 各自通过 450 个包内测试和 7 个原账本测试。两份旧版工作区副本都保留了 9 / 9 项核验，原文件不变。尚未接入业务或生产环境。

## 研究结果分三步看

**第一步，先定义首错。** 固定过去的经验表，即使某次选择了暂停，也由评分方检查它本来会不会答错。整局第一次会答错记为首错。只有在那次请求揭晓前就已指明这类请求，才算提前。缺资料、看到请求才警觉、收到反馈才停用，都分开记。这里两套装置的旧表对四类请求都预测能完成。新运行的结果不交给预警器。

**第二步，发现撤得太早。** 首轮补给仓只提前标出 84 / 128 局，输给同类请求等量随机暂停的 89.92 局期望。44 个漏报都曾经报警，随后因为余量回到正常范围而解除。余量 8 向下走很常见，向上走却低于以往最小回升点 14。保留失败，重新登记后在全新的 128 局上同时比较。下表按装置分别计算，均为 10,240 项工作。[原始失败、第二次留出和推导](REPORT.md)

|渐变工况|只看当前，首错提前命中|等恢复到正常回升或回落位置|该方法误停正确建议|该方法剩余错误|
|---|---:|---:|---:|---:|
|补给仓|86 / 128|128 / 128|517 / 8,851|0 / 1,389|
|压合台|128 / 128|128 / 128|561 / 8,576|0 / 1,664|

只多暂停下一次同类请求也能全部标出，代价分别为 522、811 次误停。压合台只看当前就够了，误停更少。为此确认回归保留为可选项。暗换对应时，上表中等回归的方法只标出 0、2 次首错。

**第三步，只挪动已有警报。** 另取 32 条工作序列，与 24 种接法逐一配对。每台有 576 局把退化工位改给另一个请求，其余 192 局保留单列。每拍暂停的候选总数完全相同。按刚做完的工作与唯一移动的仪表组调整对应，目标改接的两台各提前标出 576 次。改由没有仪表的并行线交货，同样的判断只标出 0、18 次。这个结果和上一步不共用分母。[新方案、费用和逐项证据](LINKS.md)

## 八个独立工作区

各区各自先登记、再推演、保留失败。不汇总成一个成功率。以下每行可打开固定版本的报告和实际进入工程包的模块。

|方向和报告|模块|有用的观察与反例|
|---|---|---|
|[07 多种替代路径](https://github.com/momayer718-a11y/agent-core/blob/98a90762d66597391d926f24cf870c93c7226ea5/wake/lab07/engineering/three/REPORT.md)|[exposure](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/corework/exposure.py)|六点运输装置换了背景，看似提前命中 428 次，同拍正常副本也会暂停其中 427 次。|
|[08 仪表和相互关系](https://github.com/momayer718-a11y/agent-core/blob/b23963266d7af7a347b4b2a46a08e166939bf7ba/wake/lab08/engineering/three/REPORT.md)|[envelope](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/corework/envelope.py)|联动可靠但接线未知时，零误停下最多提前标出 1,080 / 3,990 次首错。若仪表可能卡住，上限降为零。|
|[09 只取已经到达的读数](https://github.com/momayer718-a11y/agent-core/blob/432c32703b0ab546b3d7b2ab1252231ab31095cc/wake/lab09/engineering/three/REPORT.md)|[asof](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/corework/asof.py)|平衡槽 2,272 次首错中 684 次提前，106 次当场才发现。用采集时间代替到达时间会多报 392 次提前。|
|[10 积压、过期和空闲](https://github.com/momayer718-a11y/agent-core/blob/84545590ae2425615e818c92fa52a2404fd0b5f2/wake/lab10/engineering/three/REPORT.md)|[cadence](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/corework/cadence.py)|缺少应有的回送，标出重度变慢的全部 2,680 次首错，同时误停 16,444 个正确判断。悄悄换颜色时 6,048 次全漏。|
|[11 带依据的交班提示](https://github.com/momayer718-a11y/agent-core/blob/dc9a8cb25b218eac43b2316f82674b3aa086d605/wake/lab11/engineering/three/REPORT.md)|[notices](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/corework/notices.py)|一位消息配合延续的凭据，误停从 8,640 降到 2,880。另一种三记号写法遇到错配凭据，漏掉全部 7,200 次首错。|
|[E1 判断与回执的先后](https://github.com/momayer718-a11y/agent-core/blob/8393122110b3abff71935508179f2feda56ad751/wake/application/engineering/three/REPORT.md)|[decisionlog](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/corework/decisionlog.py)|同样两行记录相容于五种先后顺序，三种在提交判断前结果已经可见。日志要配合真正隔离的信息入口。|
|[E2 缺回执时的首错范围](https://github.com/momayer718-a11y/agent-core/blob/859aeaa7a536e426b076f0badbb1a82eccb258e5/wake/shadow/engineering/three/REPORT.md)|[firstloss](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/corework/firstloss.py)|逐条回执全失，有时靠汇总数仍能证实少错，却无法定位首错。也有相同证据能支持相反结论。|
|[E3 多久以后会分歧](https://github.com/momayer718-a11y/agent-core/blob/dbdf4e7c3886cab27f8b59178275c300cd53aa9e/wake/transfer/engineering/three/REPORT.md)|[lookahead](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/corework/lookahead.py)|移位线提前标出 24,576 次首错。蓄量器为 12,184 / 16,632，漏过的 4,448 次均与正常运行同史。|

[清单](inventory.json)覆盖 69 笔独立提交和 375 个文件。八个工作区都在单独的空白副本复算。模块原样进入主线，配套测试只调整导入。主线和研究分支同文保存本阶段证据。实际程序只在主线维护。

## 结论到哪里为止

人指定了装置、可读传感器、采样时点、归组和暂停办法。程序从普通工作中得到哪些读数跟随哪些请求、正常范围和回升位置，并能在特定条件下把已有提醒移向另一个对象。这里证明的是几种合成环境中的提前辨别能力。没有证明主观意识、因果关系自动成立或对任意变化的预知能力。

**下一问。** 仍有两条线同时在动，只有一条真的交货。不告诉环境哪条交货，不让它特意试错，只看平时发生的一次排队、延迟或返还，它能在首错前辨别哪一条的变化值得相信吗？[保留对照和推翻条件](IDEAS.md)
