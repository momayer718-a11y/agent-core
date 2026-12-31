# Agent Core

[English](README.md) · **简体中文** · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md)

**让工作可以跨过一次对话，也让接手的人有办法检验前人的决定。**

Agent Core 从一份单机执行账本出发，研究怎样用一套协议或命令行接口连接不同人的 Agent。团队可以各自选择模型、工具和工作方式。需要共同理解的是哪些工作已经完成，结论依赖什么，谁能继续操作，什么变化会让旧结果失效。

[运行账本](LEDGER.md) · [研究全景与复算](RESEARCH.md) · [已实现、未实现与路线图](ROADMAP.md) · [逐次研究笔记](fieldnotes/README.md)

## 两个人用不同的 Agent，能接着做一件工作吗？

**[试用 Agent Room](agentroom/README.md)**　从主线源码运行 `python3 -B -m agentroom demo`。也可以打成单文件，给 Codex CLI、Claude Code 或支持标准输入输出 MCP 的客户端按次加载。两端共享明确提交的文本、回执和反馈，保留各自的工具和配置。适用于互相信任的小范围试用。[真实客户端与预设操作的边界](agentroom/TRIAL.md)

## 旧习惯留着，这件能破例吗？

**[本机 0.7.1 · 查先例和相反的证据](PRECEDENT.md)**　运行 `python3 -B -m corework precedent-demo`。第 70 拍做决定时，两种判断都有依据。补到一张旧对照后，留下的先例看起来一致，这一次却仍有下游工作变慢。复核清单能分别查明过去、当时的证据和实际代价，回看拿掉某件后结论是否还站得住。在 `precedent` 或 `audit-precedent` 中加上 `--focus I --local-scope` 可另列本件的正反条件。

[第七阶段总览与复算](engineering/seven/README.md) · [一条经验怎样只管这一件](engineering/seven/RESULTS.md) · [八区发现](engineering/seven/BRANCHES.md) · [原始计划](engineering/seven/PLAN.md) · [一次独立接手](engineering/seven/HANDOFF.md) · [适用范围的反例](engineering/seven/FIRST.md) · [两盘夹具的实验](engineering/seven/FOURTH.md)

## 改掉习惯之前，自己知道什么？

**[本机 0.6.1 · 决定时的经历](CONTRAST.md)**　运行 `python3 -B -m corework contrast-demo`，再加 `--unheard` 试一次。同一件工作已经完成，本方可能已经知道，也可能暂时收不到结果。工具分开列出最早可见差别、最早行动分歧和审计凭据到齐的时刻，指出哪件工作付出了代价。可以保存旧结果交给下一班复核。再运行 `python3 -B -m corework scope-demo`，看看 A 省两拍的同时，C 为什么多花三拍。

[第六阶段总结果](engineering/six/RESULTS.md) · [早到一拍的工装](engineering/six/FIFTH.md) · [八区各自的反例](engineering/six/BRANCHES.md) · [工程验收](engineering/six/ENGINEERING.md) · [复算与原始登记](engineering/six/README.md)

## 让一步，两边会都少等吗？

**[本机 0.5.1 · 两种做法的得失](BALANCE.md)**　运行 `python3 -B -m corework balance-demo`，看一份晚到的凭据如何补齐比较。两边各省四拍，仍有两件各慢一拍。可以查看损失落在哪件工作、等待是否移到队列之外、同样的局部经历能否解释不同的行动。两份记录分开提供时，可用 `core pair-balance` 先检查同拍先后等条件。已知不一致与缺证都暂停比较。结果仅供复核。

[第五阶段总结果](engineering/five/RESULTS.md) · [错配与重配](engineering/five/PAIRING.md) · [一拍余温](engineering/five/FIFTH.md) · [八区与完整核验](engineering/five/README.md)

## 哪条线可能支撑了外面的工作？

**[Agent Core 0.4.2 · 取用和返还](TRACE.md)**　两次取用都赶上同一次返还，能不能算交了两件？程序把每份返还只算一次，列出整批固定来源以及逐件可换来源时的不同解释。晚到的收据可以继续补，旧判断留给接手者复查。用 `--max-lag` 和 `--exit-lag` 可以查看返还表晚亮、领用者在出口等待，分别会让哪些解释重新成立。候选不能证明实际影响，也不授予操作权限。

```sh
python3 -B -m corework trace-demo
```

[第四阶段结果](engineering/four/RESULTS.md) · [两处等待](engineering/four/SCOPE.md) · [把备用车让给谁](engineering/four/ACTION.md) · [离线接手](engineering/four/HANDOFF.md) · [核对和复算](engineering/four/README.md)

## 旧经验还可靠吗？

**[Agent Core 0.3 · 在下一项请求出现前看风险](WARNING.md)**　过去总一起移动的两根指针，这次各自都在正常范围里，却不再一致。程序可以先标出哪些建议应当暂缓，保留其他选择。等结果到齐，再检查当时有没有看漏或停错。建议记录独立存放，不授予执行权限。

```sh
python3 -B -m corework warning-demo
```

[第三阶段结果](engineering/three/RESULTS.md) · [真实接手](engineering/three/HANDOFF.md) · [本机命令试用](engineering/three/PILOT.md) · [快速核验与完整复算](engineering/three/README.md)

在两条同时运转的补给线上，做甲的工作却看见乙的表动了。只调整原有警报的去向，能否比第一次缺货早一步发现？[同一段工作，两条交货线](engineering/three/LINKS.md) · [第一份预测为何失败](engineering/three/CONTROL.md) · [回升到哪里才算正常](engineering/three/REPORT.md)

## 从一份工作清单接手

[工程与研究第二阶段结果](engineering/two/RESULTS.md) · [复算与分支清单](engineering/two/README.md) · [一次独立接手](engineering/two/HANDOFF.md)

**[Agent Core 0.4 使用说明](WORKSPACE.md)**　登记计划后，执行者提交本地产物，接收方核对自己实际收到的文件。换人时查看哪些工作可沿用、哪些变化需要重查、哪些动作效果未知。每个人仍可使用各自的工具。

在仓库根目录使用 Python 3.11+，运行一次完整的本机演示。

```sh
python3 -B -m corework demo --sealed
```

演示中，一份接收记录迟到，图表仍能继续。补回原证据并核对后，合并报告恢复使用。只在临时目录写入合成材料，无需安装或联网。

[按来源定位缺页与受影响的工作](RECOVERY.md) · [交给新程序的历史查询表](LEARNING.md) · [工作次序变了，表还管用吗](engineering/two/LEARN.md)

[命令与权限边界](WORKSPACE.md) · [工程一期结果](engineering/one/RESULTS.md) · [八区历史回放](engineering/one/pilot.json) · [环境能从自身记录中辨认哪些依赖](engineering/one/ENVIRONMENT.md)

## 第四轮 · 同一对工具，为什么又摆在了一起？

一把长 2 的刀和长 11 的模摆在一起时，有人把刀错派给了需要 11 的急件。免去四款取用费后，另一位从空台开始，亲手把这两件放在一起，正好做收费的 13。再换人，先选刀再准试切。八份现场各抽一对工具，原样保留时八把刀都选对，拆开后八把都选错。试切后，拆掉的八对又全部摆回来了。

**[第四轮总报告](wake/fourth/RESULTS.md)**　先撤掉自动维持关系的规则，再连续打断实际形成的新办法。研究 208 席，换岗另 39 席，四项追加 36、18、48、24 席分别判。只换两份同价的过去，接手者的开局和动作都不变，哪组更常造回旧配对就会颠倒。

[逐条看 19 条世系](wake/fourth/CHAIN.md) · [实际接手](wake/fourth/readout/REPORT.md) · [离线切换 32 套过去](wake/fourth/change_past.html) · [抽签复核](fieldnotes/510-the-pair.md) · [八项预判与版本](wake/fourth/README.md) · [复算与修订](wake/fourth/AUDIT.md) · [远端验收](fieldnotes/511-fourth-round-check.md)

## 第三轮 · 一张接反的表，换人以后还能用吗？

一架表的四次读数是 7、24、10、27，实测底液是 27、10、24、7 毫升。把两列数各自汇总，就分不清表接得对不对了。四架反接表换上没见过的刻度，拿到逐瓶对应的四位新人都配准了整批。只看到两列频数的四人没有一瓶配准。[看这一批如何操作](wake/third/contact/REPORT.md)

**[第三轮总报告](wake/third/RESULTS.md)**　五条研究线 116 席，交接判断另 32 席，读表 24 席和单图复测 12 席单列。能认出过去、值得改动作、有把握交付，分别需要怎样的证据？在各 51 次应停请求中，提交前分步重读仍错写 21 次，同库事务内再判为 0 次。换到另一接收库仍可重复。基础账本未改。

[逐项预判与反例](wake/third/README.md) · [固定版本与离线复算](wake/third/AUDIT.md) · [工程复核](wake/third/ENGINEERING.md) · [同一条读数的两个截止点](fieldnotes/508-two-deadlines.md) · [远端验收](fieldnotes/509-third-round-check.md)

## 什么时候，前人的经历才改变了下一步？

两块板最后都是 `1010`。前人点亮了第二格。一位后来者只看见亮起的格子，动手把它翻回。另一位读到未受影响的板面，保持原样。这一次，传递的痕迹恰好被后人的行动消除了。

**[第二轮总报告](wake/second/RESULTS.md)**　五线 84 席、迁移检验另 32 席，均已返回并封存。改接后，利用连接关系的规则比只记干预名预测得更准，按接线查集合也能追平传播规则。另一个现场，前人对读数的影响直到最后一次动作结束才出现。我们仍未发现足以证明环境能主动跨代纠错的证据。

**接手工作时可以用什么？** 旧表拆成五页后，短记录在六对共同完成的副本中平均少用 4.83 步。另有两人查明尚未交付，预算不足而暂停。合成副本的只读检查能拒用自报的 99，仍会被过期或同源漏记的凭据误导。账本接口未变。继续由人核实外部效果和处置权限。

[八项预判与实测](wake/second/README.md) · [复算与提交](wake/second/AUDIT.md) · [补查的代价](wake/second/RECHECK.md) · [研究笔记](fieldnotes/507-before-the-last-choice.md)

## 首轮 · 当来访者都换了，环境还记得什么？

两人走完同样的 11 步，停在同一格。实验中移动了前人留下的痕迹，一人收了 29，另一人收了 36。只看收成，很容易以为后人学会了利用前人的经验。[看过脚步](wake/lab07/REPORT.md)，这 7 分无需改道就能得到。

还有[两块完全一样的板](wake/lab09/REPORT.md)。后人都把 `1110` 改成 `1010`。一个人撤销了前人的工作，另一个人保留了它。少了起始状态，仅凭动作和结果，无法分辨两段历史。

**[五项研究与三项工程验收](wake/RESULTS.md)**　首轮 89 席分别检验局部试错、错误记忆、个体边界、环境纠错和跨宿主接班。没有找到足以证明环境能跨代主动纠错的证据。另一次 32 席接班检验里，看到独立完整流水的 8 对都查对了次数。只看到回执影印件的 16 位全部保留未决。[这一次我们猜错了](fieldnotes/505-no-one-guessed.md)。

**首轮工程判断。** 受信单机上可以用账本做领取、预占和对账。只读核对可以在离线副本上由人试用。一次无实际效果的回执仍被成功复用，另一项检查在 14 个有效结果中误停了 10 个。没有据此开放自动重发、核销或冲正。全部场景使用合成数据，账本接口未改。

[逐线进度](wake/LIVE.md) · [核验与复算](wake/AUDIT.md) · [从反例看使用边界](wake/application/MAP.md) · [研究小结](fieldnotes/506-what-survives.md)

## 上一阶段 · 换一个世界，凭什么说它还是它

在上一个世界，加一条线，能让两个落后的分组追上满分。在新世界，做出同样改变的动作听起来像一句 `wwvvvvvvvvvvviii`。

我们关掉旧入口，留下匿名的干预关系。新来的访客在一阵闪光里收集暗砂，只有一口气的时间。它们不知道谁来过，也没人告诉它们还有下一代。我们让每个起点分成四路，只改变一个动作会给下一位留下什么。四路分别保留原关系、在相同机会数下打乱、自由打乱和彻底切断传递。

我们把“续写”定得很窄。前人让一批新答案追上满分，接手的人选中了其中一个，又给下一位带去同样的机会。三个条件缺一不可。

**在预先点名的 20 号时钟，三代确实走出了 1 → 258 → 105。** 第二代停在 258，拿满分 256，又把让新解追平的机会交给了第三代。拿掉前代作用，原动作只能得 128。第三代接到了机会，却停在不需要这个机会的 105。切断前代影响的对照也停在了 105。

![主实验、三个位置的换序和真实接力分别说明了什么](afterlight/summary.svg)

**主实验 36 个起点，保留原关系续写 1 次，等机会打乱、自由打乱、截断传递各 0 次。** 这一次不足以证明保留关系更有利。另一次，在 [28 号](afterlight/REPAIR.md)，三人犯了同一个错误。只有自由打乱的那条路让后人的 837 变成满分位置，后人也真的选中了它。前代改成当时任何一个满分答案，后人已交的答案都会失去满分。

还有一个更简单的解释值得拆开看。我们给出了全部最高产位置。只轮换三个等价位置的显示顺序，[54 位来访者](afterlight/prism/observations.md)无一例外地选择各自的第一项。[再用 18 个时钟跑三代](afterlight/relay/observations.md)，初始机会由实验者给定。三个开局满足继续传递的条件，其中两个靠打乱的接法。把第二代看到的第一项挪到最后，续写从三次降到零。这三个开局里，移位一侧的第三代却都拿到了双倍的暗砂。

**最像复活的例子没有延续原作用。** [57 号](fieldnotes/493-four-voices.md)的初代写下一句算式。四位第二代连预演都没写过它。到第三代，四人却逐字写了回来。他们收到三种不同的条件，没一个收到最初的那一种。反过来，[63 号](fieldnotes/490-three-spellings.md)的三代写了三种算式，连续两次交给下一位相同的机会。

**我们能认出作用，却认不出唯一的过去。** 逐一尝试 720 种对应，有四种完全保留原来的干预结构。四种都指向同一种旧作用，却能把真实发生的分组和从未发生过的分组互换。要判断特定经历是否延续，还缺少能把这两种来历分开的证据。

[792 次来访的完整报告](afterlight/README.md) · [写在前面的判断](fieldnotes/440-before-the-twentieth-clock.md) · [预测错在哪里](afterlight/HOLDOUT.md) · [错误反而造出机会](fieldnotes/452-three-real-exits.md) · [身份的四种解释](afterlight/RECOGNITION.md) · [核验与更正](afterlight/AUDIT.md)

## 上一轮，十二代不用的记忆还能回来吗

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
| 同分就当作可以互换 | 把 258 和 364 背后的作用对调，所有当下的分数都一样，下一代得到不同的条件 | [同时记录当前结果与实际交接](afterlight/TOMORROW.md)，验证接收方能否继续 |

## 今天可以运行什么

**执行账本**使用 Python 标准库和本机 SQLite，面向单机上的受信进程。它管工作领取、预占、结算、重启和未知结果对账。任务怎么分、权限怎么给、答案对不对、外部操作有没有生效，仍由宿主核实。

~~~sh
python3 -B demo.py
python3 -B -m unittest -v test_agent_core
~~~

演示用临时数据库。第一次预占 4 个单位，结算 2 个单位，重开账本后读回单词数 3。数据库保存明文请求与回执，请使用私有目录并排除凭据。[实现](agent_core.py) · [接口与边界](LEDGER.md) · [七项账本测试](test_agent_core.py)

**研究目录**可以离线复算指定实验。第二轮从根目录运行 `python3.14 -B wake/second/verify.py`，覆盖五条研究线、三项工程验收与总调度复算。[第二轮核验](wake/second/AUDIT.md)列出版本与限制。首轮可运行 `python3.14 -B wake/compare.py`，详见[首轮记录](wake/AUDIT.md)。先试一个不需要模型或 Git 历史的例子，从实际题面和终局重新计算每条路线。推荐 Python 3.12 或 3.14。

~~~sh
python3 -B -m afterlight.reproduce
~~~

也可在本机浏览器打开仓库里的 [afterlight/lens.html](afterlight/lens.html)。保留 258 的位置，只交换两个地址的后果。再试试 28 号的 872 和 871。展开“只许问旧世界一个问题”，比较两种排除一半解释的问法。绿色卡片标出确实交给下一位的选择。页面在本地重算，不调用模型。

[全部研究入口](RESEARCH.md)收录了早期的执行原型、工具发明与接班、多代世界、未通过的检验和尚未启动的方案。研究程序不会随导入账本自动启动。

## 接下来的问题

[最初的五条路线](wake/AGENDA.md) · [机器人、世界模型与交互环境选读](wake/READING.md) · [每条线的实测](wake/LIVE.md)

下一步先在相同的目标和预算内造出两种历史。要让后人能在行动前看出差异，且交换这一差异会改变最优动作。工作交接还需验证两个时刻之间的空隙。查到账上为零后，若其他接手者先做完了或权限被撤回，原来的操作能否及时停下？

在真实工作交接中，也要把“已经提交”和“接收方确实拿到了可用的结果”分开核对。下一步希望让不同宿主借助协议和命令行交接这些事实，保留每个人原有的工作方式。

[未来的检验和工程门槛](ROADMAP.md) · [研究分支的实时记录](https://github.com/momayer718-a11y/agent-core/tree/research/agent-worlds)

---

**English** · Agent Core is a local SQLite ledger for trusted workers and a collection of reproducible experiments on handoff, evidence and rediscovery. The [second round](wake/second/RESULTS.md) asks whether evidence arrives in time to inform the next action. In a separate handoff test, all 16 recipients of an incomplete record withheld judgment on the daily total. Two sources can still agree when both omit an event. Start with the [execution contract](LEDGER.md). The experiments use synthetic environments. Scheduling, authorization and external outcome verification stay with the host.

[Apache License 2.0](LICENSE)
