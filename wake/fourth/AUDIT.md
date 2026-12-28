# 第四轮复算与证据边界

[总报告](RESULTS.md) · [入口](README.md) · [首次登记](REGISTRY.md) · [分支与中间版本](HISTORY.md) · [机器摘要](summary.json) · [逐件清单](files.json) · [程序](verify.py)

## 从一个完整版本开始

在仓库根目录执行。Python 3.14 标准库，保持普通断言。只做第一步可以核对目录、内容摘要、分项 Git 树、登记版本、逐席计数、部分关键结论和图表数据。第二步先做以上检查，再逐项重放，末尾复核文件没有改变。无需联网、Git 历史、原始会话或模型。部分损坏测试使用临时目录，整套程序包含穷举与多轮故障检查，耗时取决于设备。

```sh
python3.14 -B wake/fourth/verify.py --check-only
python3.14 -B wake/fourth/verify.py
```

|版本|实际收入的分项|本版可逐席重算|该版逐席调用|任务内拒绝|
|---|---|---:|---:|---:|
|main|八项，254 个文件，226 笔分项提交|373|2,360|11|
|research/agent-worlds|五项，183 个文件，175 笔分项提交|334|2,151|2|

两版均保留总判、非工程的独立复算和四批追加。研究版列出三条工程线的摘要、分支、版本和文件摘要，完整工程交付、泄漏、换岗与相应观察者程序只在主分支。换行只嵌入了固定的早期公开来源。研究版不能仅凭这些材料复核原换岗 39 席。目录总数另含总调度的资料，不能直接拿来当访客数。

## 从第一次写下判据到分项结案

每项首版取该分支本轮的第一笔提交。首版与末版计划文件完全相同。两列链接分别打开当时的原判据和结案报告。原计划给零席的两项仅运行程序。分项目录逐字保留，追加不改原分母。

|分项|原席位|首版|结案|提交数|文件数|
|---|---:|---|---|---:|---:|
|07 配重|39|[8e56582a](https://github.com/momayer718-a11y/agent-core/blob/8e56582a5868e5f1521cf121cfb8a955a2c1ef01/wake/lab07/fourth/PLAN.md)|[fde9af9f](https://github.com/momayer718-a11y/agent-core/blob/fde9af9f33f89ae3ae7ef7f58a2a252c92c3cb6d/wake/lab07/fourth/REPORT.md)|24|34|
|08 运费|39|[515f20e1](https://github.com/momayer718-a11y/agent-core/blob/515f20e1141cb5aaa2129ed6c1aef9cc15660961/wake/lab08/fourth/PLAN.md)|[fe311d62](https://github.com/momayer718-a11y/agent-core/blob/fe311d62d386c5f5415b48ad64c760f4a403e17e/wake/lab08/fourth/REPORT.md)|40|40|
|09 接线|39|[1f377ba2](https://github.com/momayer718-a11y/agent-core/blob/1f377ba2f73720dad87b80d54b37048362ac6103/wake/lab09/fourth/PLAN.md)|[d22b1bda](https://github.com/momayer718-a11y/agent-core/blob/d22b1bda2a4b80e0884082094c5fa9f3d16bb1a8/wake/lab09/fourth/REPORT.md)|29|23|
|10 刀模|52|[94c6fee9](https://github.com/momayer718-a11y/agent-core/blob/94c6fee939cc576eb922d0a4bee0e5764784459c/wake/lab10/fourth/PLAN.md)|[469a9d93](https://github.com/momayer718-a11y/agent-core/blob/469a9d93a7bc3a5d15f48423037e94061d2140a5/wake/lab10/fourth/REPORT.md)|52|62|
|11 分拣|39|[835e52a7](https://github.com/momayer718-a11y/agent-core/blob/835e52a7312ac36d249b76a3d4367d465c24841d/wake/lab11/fourth/PLAN.md)|[fc4506ed](https://github.com/momayer718-a11y/agent-core/blob/fc4506edda25918587757e8cf1d0c9c06e178db4/wake/lab11/fourth/REPORT.md)|30|24|
|E1 交付|0|[fa3d5165](https://github.com/momayer718-a11y/agent-core/blob/fa3d516572cd0b3cce03789818c97c7e462454de/wake/application/fourth/PLAN.md)|[99413aeb](https://github.com/momayer718-a11y/agent-core/blob/99413aeb6b4c9620230b1d9a3efa653f8988dd61/wake/application/fourth/REPORT.md)|14|23|
|E2 泄漏|0|[b4256abe](https://github.com/momayer718-a11y/agent-core/blob/b4256abed83b6754e29c254db1c7a621dd96ea99/wake/shadow/fourth/PLAN.md)|[32b59097](https://github.com/momayer718-a11y/agent-core/blob/32b59097023c5d4ca811a6861c7fdaebdded493c/wake/shadow/fourth/REPORT.md)|13|32|
|E3 换岗|39|[03508f0c](https://github.com/momayer718-a11y/agent-core/blob/03508f0cfb93c2cdeb70510f748d8305ce57bfc2/wake/transfer/fourth/PLAN.md)|[3f8e196c](https://github.com/momayer718-a11y/agent-core/blob/3f8e196cdabe22d6c560970b1ec9c1593307f26a/wake/transfer/fourth/REPORT.md)|24|16|

[原阶段 301 席](FIRST301.md)冻结逐席动作和相应登记。10 到第 28 笔为止的 52 席保留不动，后 24 笔只在 free 下添加 30 份文件。[八线 226 笔及总调度阶段记录](history.json)逐条给出版本与标题。总调度的历史索引止于两版首次收齐替代历史计算，后出的页面、核验及导航不倒填。Git 先后顺序独立于访客何时创建。

## 对账和分母

|组别|返回且封存|调用含开场|任务内拒绝|行级材料|
|---|---:|---:|---:|---|
|07 配重|39|416|0|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/fde9af9f33f89ae3ae7ef7f58a2a252c92c3cb6d/wake/lab07/fourth/moves.jsonl)|
|08 运费|39|234|0|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/fe311d62d386c5f5415b48ad64c760f4a403e17e/wake/lab08/fourth/moves.jsonl)|
|09 接线|39|117|0|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/d22b1bda2a4b80e0884082094c5fa9f3d16bb1a8/wake/lab09/fourth/moves.jsonl)|
|10 刀模|52|264|1|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/469a9d93a7bc3a5d15f48423037e94061d2140a5/wake/lab10/fourth/moves.jsonl)|
|11 分拣|39|394|1|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/fc4506edda25918587757e8cf1d0c9c06e178db4/wake/lab11/fourth/moves.jsonl)|
|五线小计|208|1,425|2|原 16 条世系|
|E3 换岗|39|209|9|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/3f8e196cdabe22d6c560970b1ec9c1593307f26a/wake/transfer/fourth/moves.jsonl)|
|原实验小计|247|1,634|11|另含换岗 3 条世系|
|rows 换行|36|201|0|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/7414780378637ab3ba26b0589c0f5829e6c43c9e/wake/fourth/rows/moves.jsonl)|
|unit 单位块|18|166|0|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/fe311d62d386c5f5415b48ad64c760f4a403e17e/wake/lab08/fourth/unit/moves.jsonl)|
|首次冻结|301|2,001|11|[原动作摘要](first301.json)|
|free 改费|48|243|0|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/469a9d93a7bc3a5d15f48423037e94061d2140a5/wake/lab10/fourth/free/moves.jsonl)|
|接手以前|349|2,244|11|改费不接回原世系|
|readout 接手|24|116|0|[匿名动作](https://github.com/momayer718-a11y/agent-core/blob/0804934999707ee67eeb09b27510692a0bb816a6/wake/fourth/readout/moves.jsonl)|
|最终核对|373|2,360|11|仅用于完整性核对|

10 第 42 席长单用了全角字母，原席自行纠正。11 第 23 席一次无效搬动。E3 九次垫片不足。所有拒绝保留，错误交付、误伤、空排和无靶各按原定义计。入口调用可以一次做多步，不能当成独立决策数。工程程序、冻结指令重放、相反历史、坏副本一律零席。

### 追加各自从何时算起

|项目|主登记|结案|派发前已知道什么|
|---|---|---|---|
|换行|[59e22ad0](https://github.com/momayer718-a11y/agent-core/blob/59e22ad09cc3f42b3b52670b1715b27ddc8d1a77/wake/fourth/rows/PLAN.md)|[74147803](https://github.com/momayer718-a11y/agent-core/blob/7414780378637ab3ba26b0589c0f5829e6c43c9e/wake/fourth/rows/REPORT.md)|紧邻打断后留下行序。固定早期三份真实终态，36 席不传代。|
|单位块|[c89215be](https://github.com/momayer718-a11y/agent-core/blob/c89215befeae8e2fb4ccdcbd8a84b17e4d303bec/wake/lab08/fourth/unit/PLAN.md)|[fe311d62](https://github.com/momayer718-a11y/agent-core/blob/fe311d62d386c5f5415b48ad64c760f4a403e17e/wake/lab08/fourth/unit/REPORT.md)|第三次撤完实物，重造机会归零。另给单位块，18 席只比当单价格。|
|改费|[813c62eb](https://github.com/momayer718-a11y/agent-core/blob/813c62eb3a31d9d3ec265a19c4baf5171ecb9b0f/wake/lab10/fourth/free/PLAN.md)|[469a9d93](https://github.com/momayer718-a11y/agent-core/blob/469a9d93a7bc3a5d15f48423037e94061d2140a5/wake/lab10/fourth/free/REPORT.md)|原 52 席及选靶反事实已知。八份真实前身各分六种处理，48 席另判。|
|接手|[e214ed74](https://github.com/momayer718-a11y/agent-core/blob/e214ed7492712061814d59e0e44af53f3852ebf8/wake/fourth/readout/PLAN.md)|[08049349](https://github.com/momayer718-a11y/agent-core/blob/0804934999707ee67eeb09b27510692a0bb816a6/wake/fourth/readout/REPORT.md)|上游改费前 33 席已见互补实物。等 48 份动作齐，全取八份 B，另派 24 席。|

- [09 单脚替换](TWINS-PLAN.md)在读该线实访前单列。主分支回读早于 09 首次公开校准完成与首批公开动作。公开提交本身无法确定首个访客的创建时刻。[两处换线](RETURN.md)在看到另一代复现后才提出。两者各用原始九次打断或给定路径，不互换判据。
- [选靶反转](KEEP-PLAN.md)源于已经看到连续留下的老对应。[互补读法](MIX-PLAN.md)登记时知道 48 席设计，交接方另核主分支回读早于首位约 145 秒。[急件预测](OUT-PLAN.md)看到前三席后固定，正式检验只用后 24 席。[进一步减费](FADE-PLAN.md)在前 15 席之后提出，只改变程序费率。
- [接手](readout/PLAN.md)与[同费选向](CHOICE-PLAN.md)均早于接手派发。[固定顺序](readout/AFTER.md)看过前九席后提出。单刀辨识、字母偏好和 32 种替代历史均为后续核算，未改变两项误读预判。只读取原 24 席。[切换前史](change_past.html)中只有原始历史来自实访，另 31 种是程序。

## 公开记录与本机回执能分别核到哪里

公开程序能按已发表的输入和匿名指令重建状态、判分、受损、重选靶点与封存后的结果。每条原世系只有真实 D 继续，保持和非定向损坏从同一前身重开。总表另核每条 13 席没有重复或遗漏。对 E3 按主分支工程材料核算。首轮之后加入的四批均不增加原定 19 条世系。研究版工程数值仅核与已收录摘要一致。

以下是交接方独立进行的本机核对，只公开匿名统计。373 个不同访客上下文、分别授权的入口和 2,360 次实发指令，与逐席公开参数、先后、返回及封存相符。没有重复入口或进程退出错误。首批 301 席的六条原登记和每条四阶段锁，合计 24 份阶段锁，以及当时两项追加登记，均早于相应席位创建。阶段锁包含终局处理，不代表有 24 次有效失能。[首批明细](FIRST301.md)另列并发、检查范围和 40 例私有临时副本检查。改费 48 席分 16 批，每批最多三人，每一批都在上一批发布回读后创建。

总调度在本机另逐条对照两项自主持的 60 席、317 次调用，核对终态、入口关闭、每组三席回执和两版各批实际收到的动作前缀。两项的登记与校准均先于首批。**换行 12 批都先收齐上批再进入下一批，发布与下一批操作有重叠。** 第 5、7 批的首个入口调用早于上批主分支回读，均晚于上批研究版回读。计时取本机记录，远端回读时间只记到秒。各批开场早已固定，未承接上一批的终态。最后接手八批则在两版均回读后才继续。

所有访客显示同一种内置模型标签。受信本机入口和指令限制不能证明系统级隔离、模型权重相互独立或完全盲化。实际派发和工具使用要靠本机回执，公开材料不能重建原始会话，也不能验证未记录的行为。两项追加采用统一的普通工单文字，未复制上游逐字界面。没有接入真实业务、外部付费模型或改动基础账本。

三种时刻须分开。一次性入口准备好、访客会话建立、访客首次实际调用各有自己的记录。交接方按会话创建的秒级时刻补核，换行第 4 至 11 批与上批主分支回读有重叠。单位块第 4、5 批会话创建分别早约 1.8、1.4 秒。第 6 批相差不足一秒，不能确定先后。再按 166 次调用核对，单位块第 2 至 6 批的首个实际调用均晚于上批分项回读，最短约 3.8 秒。这两项要求分批、限并发和前批先返回，均在固定开场后执行。改费与接手另有逐批回读后再派发的要求。

## 哪些问题被发现并改了？

|位置|曾经失败或容易误判之处|处理|
|---|---|---|
|[07 配重](../lab07/fourth/REPORT.md)|第 25 席预测先取样，实际没有。阶段中途一次全量检查未通过。|保留错误预判。归档齐全后重新核对。|
|[08 运费](PRICES.md)|总复核初次用元组和从 JSON 读回的列表比较，最小承重子集对不上。|统一为列表，原始实访结果未改。单位块登记链接曾缺固定版本，下一笔补正。|
|[09 接线](../lab09/fourth/REPORT.md)|校准漏算有向输入，120 改为 150。末批取题和事后核算分别因参数错误中止。|先核旧锁和原题。总复算草稿将第 0 行当成最高位，独立校验与实测回显冲突。按原定义从最低位读，逐项核对两条路径五批各两次回显。|
|[10 刀模](SUPPORT.md)|总复核初稿只按底图查前身，同批先出现的 D 会影响后面分支，前身编号检查拦下。|按底图和代次共同取前身。改费派发前一次目录读取失败，复核全部开场，无访客动作。|
|[11 分拣](../lab11/fourth/REPORT.md)|清空三张同种纸曾只记一张损耗。|保留失败版，在首个清空席前修正，回查早先 12 席、270 条校准路径和 54 次缺口。|
|[E1 计费](https://github.com/momayer718-a11y/agent-core/blob/ee5b6306cf8479eefb8e89ffc3459de86f646de2/wake/application/fourth/REPORT.md)|冻结后无应答的读取是否收费未预设。|原判保留，另算收费，三组仍各解决 12 批。|
|[E2 模仿](https://github.com/momayer718-a11y/agent-core/blob/ee5b6306cf8479eefb8e89ffc3459de86f646de2/wake/shadow/fourth/REPORT.md)|原 13 类判别全对，后来加入的程序仍能模仿全部 17 组。|补两种区分干预，原程序集合和新增对照分列。|
|[E3 换岗](https://github.com/momayer718-a11y/agent-core/blob/ee5b6306cf8479eefb8e89ffc3459de86f646de2/wake/transfer/fourth/REPORT.md)|对调后原预计 15 份开场的行序全都不可读。|第 30 席暴露反例，实际 14 份不可读，一份唯一指错。以下游实访另测换片和菜单。|
|[观察者复算](RECHECK.md)|临时副本中旧版漏掉重复行或假封存，仅拒绝 18/22。|补席号、唯一性和封存检查，扩至 29/29 拒绝。没有在实访原件中发现这些异常。|

换行与接手临时副本分别检查 [18 项](rows/damage.py)和 [17 项](readout/damage.py)。[改费](../lab10/fourth/free/test_free.py)在不依赖文件摘要时检查 12 项，另有 23 个文件改动，范围有交集。[选向复核](CHOICE.md)独立做过 26 项临时变更。它们不相加当作独立证据，也不据此保证任何破坏都能检出。

[总包故障检查](faults.py)可另运行 `python3.14 -B wake/fourth/faults.py`。它在临时副本中逐项改动，再检查恢复版。每版 18 项，含缺件、多件、截断、重复键、错误分支范围，以及只刷新单件摘要后仍须被席序、返回状态、首次冻结、提交次序或结论核对发现的错误。所有检查均以信任给定 Git 版本中的程序及清单为前提。文件摘要不提供独立的发布者身份保证。

**清单范围。** 分项各自按完整目录列出。00 的清单覆盖本目录除清单自身外的公开文件，包含程序、三份离线页面与两项自主持实访。复算忽略系统产生的 .DS_Store 和 Python 的字节码缓存，拒绝符号链接。根目录说明、导航和研究笔记按所在 Git 版本读取。远端树、作者及提交者身份、派发时间由离线重放之外的步骤核对。
