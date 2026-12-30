# 八个独立工作区 · 哪部分经历值得信

[第六阶段结论](RESULTS.md) · [工程验收](ENGINEERING.md) · [逐文件版本](inventory.json) · [下一问](IDEAS.md)

同一个问题用了八种不同的装置。以下计数各自留在原日程里，配对、工作项、枚举和进程观察不能相加。每个标题链接到该区的冻结版报告。每区都有单独的事前登记、保留结果与复算入口。

|工作区|合入 0.6 的模块|使用位置|提交|文件|
|---|---|---|---:|---:|
|07|[`sightline.py`](https://github.com/momayer718-a11y/agent-core/blob/a9e8204b4176d079dd9a1dcb3cc49e65b8316385/wake/lab07/engineering/six/sightline.py)|还原决定时本方已经拿到的记录|12|64|
|08|[`earlygaps.py`](https://github.com/momayer718-a11y/agent-core/blob/c3e97aed82e52a785ba4457749915fbdf9274cbb/wake/lab08/engineering/six/earlygaps.py)|逐件标出与自己最近到货间隔的差别|16|111|
|09|[`splitlog.py`](https://github.com/momayer718-a11y/agent-core/blob/e274e4a68917ad6dd8f57a641e609ba7770f0edc/wake/lab09/engineering/six/splitlog.py)|按审计收件拍重建左右两本记录|9|92|
|10|[`lagparts.py`](https://github.com/momayer718-a11y/agent-core/blob/1f17121ef6698df622a8ced32b6e042cb11d560d/wake/lab10/engineering/six/lagparts.py)|分开主动等待、准备、处理和获知延迟|10|115|
|11|[`twoview.py`](https://github.com/momayer718-a11y/agent-core/blob/170fef03c53aac44dc9dc30c0124e2933cc3c081/wake/lab11/engineering/six/twoview.py)|把经历、行动和收件缺口交给下一班|9|29|
|E1|[`prefixcert.py`](https://github.com/momayer718-a11y/agent-core/blob/5a7089a8156b0aaa0557adb95bc42e0e36c44d88/wake/application/engineering/six/prefixcert.py)|复核第一处分歧最早能在何时证实|11|44|
|E2|[`firstfork.py`](https://github.com/momayer718-a11y/agent-core/blob/74621a8d7967db67aefed576235f06a6e1ea0c75/wake/shadow/engineering/six/firstfork.py)|在较早缺证时保留未决，定位首次差别|11|33|
|E3|[`viewgroups.py`](https://github.com/momayer718-a11y/agent-core/blob/19eb19e92df8a148ad3ccd869c30a2e2c246b40e/wake/transfer/engineering/six/viewgroups.py)|按相同经历分组，计固定规则至少解释不了的行动数|7|95|

共 85 笔分区提交，583 个文件。八份模块逐字节取入主线，对应单测只调导入。只移入诊断功能，判断何时停等的研究规则保留在分区。

## [07 · 谁为第一次早到付了代价](https://github.com/momayer718-a11y/agent-core/blob/a9e8204b4176d079dd9a1dcb3cc49e65b8316385/wake/lab07/engineering/six/REPORT.md)

2,880 份有后续机会的现场里，216 份能排除全部已列的有害解释。若还要求两个现场连早到都无损，1,296 个主配对中没有一对过关。

保守规则停下的 216 份中，96 份先付了碰撞代价。余下 120 份自己的早件无损，但把另一边放回原位，早件仍会撞。习惯建立时另有一次人为试等。

[事前登记](https://github.com/momayer718-a11y/agent-core/blob/a9e8204b4176d079dd9a1dcb3cc49e65b8316385/wake/lab07/engineering/six/PLAN.md) · [复算](https://github.com/momayer718-a11y/agent-core/blob/a9e8204b4176d079dd9a1dcb3cc49e65b8316385/wake/lab07/engineering/six/verify.py) · 同一股上游波动带来两次不同幅度的提前，能分开原来收条相同的 32 组吗？

## [08 · 完成相同，收到消息的时刻不同](https://github.com/momayer718-a11y/agent-core/blob/c3e97aed82e52a785ba4457749915fbdf9274cbb/wake/lab08/engineering/six/REPORT.md)

事后复看恰好早到一次的 216 对，备选规则分清 112 对、误停 56 对。连当件和通知都不吃亏的两对，来自同一份日程互换名字。

第 60 对两处都在 408 完工，通知却在 408 或 409 到。只换通知延迟就互换下一次行动。第 96 对中对方恰好也早到，留下相同的快通知，停等后双方却各多花八拍。

[事前登记](https://github.com/momayer718-a11y/agent-core/blob/c3e97aed82e52a785ba4457749915fbdf9274cbb/wake/lab08/engineering/six/PLAN.md) · [复算](https://github.com/momayer718-a11y/agent-core/blob/c3e97aed82e52a785ba4457749915fbdf9274cbb/wake/lab08/engineering/six/verify.py) · 用普通长件结束的时刻认出通知延迟，能排除对方也恰好提前吗？

## [09 · 分开后还会重新接回](https://github.com/momayer718-a11y/agent-core/blob/e274e4a68917ad6dd8f57a641e609ba7770f0edc/wake/lab09/engineering/six/REPORT.md)

2,312 对里有 154 对照旧等到最后仍分不出接线。等第二条证据使同台误停从 546 降到 86，也减少了分台节省。

分台时，两种规则各有 2,244 份获益，总节省从 40,460 拍降到 20,400 拍。另将 1,250 份日程各在 19 个时点接回，已有 9,150 个组合停等，其中 8,758 个到撞上才看到区别。

[事前登记](https://github.com/momayer718-a11y/agent-core/blob/e274e4a68917ad6dd8f57a641e609ba7770f0edc/wake/lab09/engineering/six/PLAN.md) · [复算](https://github.com/momayer718-a11y/agent-core/blob/e274e4a68917ad6dd8f57a641e609ba7770f0edc/wake/lab09/engineering/six/verify.py) · 两边都可能接到长短不一的活，只见总用时，有限次返还能认出共用线路吗？

## [10 · 下次回来的余振](https://github.com/momayer718-a11y/agent-core/blob/1f17121ef6698df622a8ced32b6e042cb11d560d/wake/lab10/engineering/six/REPORT.md)

4,608 对中，用过去隔得更久还慢的经历作参照，选对 432 对、误停零次。换材料后，即时与迟报两组各 960 对，均有 42 次误停。

早件本身和过去一样顺，余振到下一件才显现。新材料可以悄悄消振，过去再慢也不能排除这种变化。两组各选对 86 对。

[事前登记](https://github.com/momayer718-a11y/agent-core/blob/1f17121ef6698df622a8ced32b6e042cb11d560d/wake/lab10/engineering/six/PLAN.md) · [复算](https://github.com/momayer718-a11y/agent-core/blob/1f17121ef6698df622a8ced32b6e042cb11d560d/wake/lab10/engineering/six/verify.py) · 余振寿命逐渐变短时，平常的工作能更新那段还可信的距离吗？

## [11 · 长班的回单能否帮到短班](https://github.com/momayer718-a11y/agent-core/blob/170fef03c53aac44dc9dc30c0124e2933cc3c081/wake/lab11/engineering/six/REPORT.md)

32 个日程里 28 张回单及时。短班省 168 拍，扣掉长班代价净省 136 拍。给对方再加一件工作，2,048 对相同交班经历却需要相反行动。

只遮那张回单就没有短班停止等待。乙多做一件时，新时段有工作并不说明旧时段已空。补齐甲所有交接记录仍会留下歧义。

[事前登记](https://github.com/momayer718-a11y/agent-core/blob/170fef03c53aac44dc9dc30c0124e2933cc3c081/wake/lab11/engineering/six/PLAN.md) · [复算](https://github.com/momayer718-a11y/agent-core/blob/170fef03c53aac44dc9dc30c0124e2933cc3c081/wake/lab11/engineering/six/verify.py) · 回单延迟逐件变化时，只凭过去成对到手的工作，接手者能知道哪些缺口值得相信吗？

## [E1 · 下次再早到，只让这一件少等](https://github.com/momayer718-a11y/agent-core/blob/5a7089a8156b0aaa0557adb95bc42e0e36c44d88/wake/application/engineering/six/REPORT.md)

管道实测 32 份，每份都提前不止一次。按原次数展开的 1,152 个现场中，限定到再提前的单件，320 个逐件无损地改善，96 个双方都省时。

两个进程实际争用同一管道，160 对写入中，甲先入 81 次，乙先入 79 次。1,152 个现场复用了 540 个不同输入的受控实做，不能算独立观察。遮去上次准备的记录，320 项改善全部消失。若改与从未早到相比，那 96 个双方获益的现场里，乙又都多花两拍。

[事前登记](https://github.com/momayer718-a11y/agent-core/blob/5a7089a8156b0aaa0557adb95bc42e0e36c44d88/wake/application/engineering/six/PLAN.md) · [复算](https://github.com/momayer718-a11y/agent-core/blob/5a7089a8156b0aaa0557adb95bc42e0e36c44d88/wake/application/engineering/six/verify.py) · 若备料方式也会变，取件时自然看见本件材料是否已经到位，足够保护这一次吗？

## [E2 · 余热强弱能否拆开两种原因](https://github.com/momayer718-a11y/agent-core/blob/74621a8d7967db67aefed576235f06a6e1ea0c75/wake/shadow/engineering/six/REPORT.md)

3,072 个现场中，按旧回执匹配有 724 个双方改善，其中 228 个依赖提前。加强首拍余热后，另选单次早到的 72 个现场，60 个赶上使用。

首个保留组 744 次停等、零次误停，有 496 次双方改善只靠正常件。新装置的 72 个是事后从完整枚举取出的子集，另 12 个机会来得太晚。余热强度由人给定。

[事前登记](https://github.com/momayer718-a11y/agent-core/blob/74621a8d7967db67aefed576235f06a6e1ea0c75/wake/shadow/engineering/six/PLAN.md) · [复算](https://github.com/momayer718-a11y/agent-core/blob/74621a8d7967db67aefed576235f06a6e1ea0c75/wake/shadow/engineering/six/verify.py) · 如果两拍合报，只靠一奇一偶两次自然早到，能在未知合报时刻下分辨吗？

## [E3 · 上游少等，下游多等](https://github.com/momayer718-a11y/agent-core/blob/19eb19e92df8a148ad3ccd869c30a2e2c246b40e/wake/transfer/engineering/six/REPORT.md)

2,592 个上游甲改善且乙无损的窗口中，2,198 个至少一名下游的总耗时、最慢或超时恶化，232 个五方合计更慢。

主表有 34,560 个日程。上述 2,592 个中，288 个短期逐件无损。让普通工作继续，15 个后来每周期持续多付。再要求提前本身逐件无损，剩 52 个，未见持续多付。

[事前登记](https://github.com/momayer718-a11y/agent-core/blob/19eb19e92df8a148ad3ccd869c30a2e2c246b40e/wake/transfer/engineering/six/PLAN.md) · [复算](https://github.com/momayer718-a11y/agent-core/blob/19eb19e92df8a148ad3ccd869c30a2e2c246b40e/wake/transfer/engineering/six/verify.py) · 轮换优先权后，上游自己也偶尔排队，能从回单中看出下游会持续吃亏吗？
