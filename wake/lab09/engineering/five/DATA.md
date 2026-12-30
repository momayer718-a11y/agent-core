# 读表与复核

只复制本目录的 77 份文件，保留 UTF-8 文本、换行和文件名。使用 Python 标准库，无须安装其他包。进入副本后可执行以下命令。

```sh
python3.14 -B -m unittest test_twostream
python3.14 -B inspect_run.py test latch 4 local
python3.14 -B inspect_run.py test latch 4 patchA
python3.14 -B verify.py
```

第二、三条逐件展开[图中](boundary.svg)现场 4 的原过程与只换甲上一次经历的副本。把 4 改为 6，可对比同一段个人经历遇到的另一种到达。[查看程序](inspect_run.py)只读八件系列。记录按甲乙件次交错展示，决断的 `memory` 是这一次交给规则的经历。个人在到达拍看到已完成的工作，外部核对在截止拍只收此前收到的凭据。

## 复算做了哪些事

[verify.py](verify.py) 检查[摘要](SHA256SUMS.txt)中列明的 76 份材料、文件集合、说明链接、Python 语法和静态图。摘要表自身不递归计入。完整运行不使用优化模式，以保留研究核对断言。工程模块用 ValueError 做输入校验，启用优化仍有效。

|对象|生成与复读|独立检查|
|---|---|---|
|工程|[模块](twostream.py)和[单元测试](test_twostream.py)|[逐对判定收件顺序和版本内唯一性](check_twostream.py)，另开独立进程重读相同输入|
|八件系列|[排队过程](field.py)、[场外评分](arena.py)|[逐拍日历](audit.py)独立列到货表、按本方历史验动作、还原占用和得失、互换甲乙与优先序，并复核三件反例|
|同拍条件|[到达表](test_arrivals.csv)和[原轨迹](test_latch.csv)|[逻辑判据](law.py)只从到达与优先顺序预测首次换向者、件次、改善和逐件损失|
|切分|[在已发生的前段上分叉](cut.py)|[独立重放](check_cut.py)复用核对侧逐拍日历，另核位置、清空、强制不扳、分组和代价|
|五件和六件系列|[次序判断](ordinal.py)、[变换接入损失](ranked.py)|[独立公式](check_rank.py)按两个递交的先后直接算完成时间，枚举严格大小关系验动作，另算各方结果和换名对照|
|图例|[从同键表与两个现场取数](figures.py)|校验历史、到达、时间和合计，重建静态图|

开发用 `dev`，留出用 `test`。复算会在内存重新生成 50 份 CSV、JSON 与 SVG，逐字节与原件比较。部分生成器读取了前一步的冻结表，前表在同一次复核中已先与重建结果核对。复核末尾重查摘要。任何不一致都停止。没有重新挑选样本或联网取材。不同算法核对同一个人造装置，不能增加独立观测次数。

## 工程记录

[receipts.csv](receipts.csv) 以串长和截止分组。每行 `cases = valid + order + duplicate`。收件倒退优先计入 order。其余列给出把截止包含在内、把完成当收到、跨版本去重、忽略错误后缀的差异数，彼此可重叠。[reopens.json](reopens.json) 含反例及重开记录。index 数组给出从 events 取行的顺序，保留逆序、重复与同拍交换。

## 逐件还原

每套装置一份逐例表。以 `case` 和同系列同组的 arrivals 表连接。编号与件次从 0 起，找不到的件次或时刻为 −1。到达表的 A、B、priority 都是等长字符串，保留前导零。第 i 位的原始到达是 `节拍 × i + gap × 该位`，八件系列节拍 12，另两种长度节拍 14。同口同拍递交时 priority 的 0 让甲先，1 让乙先。优先序是设备输入。

每个做法的字符串每件一个字符，顺序为 A0、B0、A1、B1，依此类推。把字符按三十六进制读为整数，再作十进制的商和余数。

```python
action, elapsed = divmod(int(symbol, 36), 10)
submitted = arrived + (0, fee, 1)[action]
done = arrived + elapsed
started = done - 2
```

- 0 是立即交，1 是扳一下，2 是原地等一拍。例字符 D 表示十进制 13，即扳一下、从原始到达起共三拍。
- 每方初始位置 0，依次按本方每个 1 翻转，当件就用新口。逐件复位装置在每次行动前先回到 0。单口装置无论位置都用口 0。切分表按下文另处理切点。服务占用从开工到完成，不含完成拍。递交至开工含同拍接入损失。
- `direct` 是立即交，`local` 是两倍规则。`erased` 每次给空历史，`stale` 少给最近一件。`wait` 与 `fixed` 从第二件起每件分别等一拍、扳一下。`same` 按实际换向日程仅花同样门外时间。即时换向时相应开销为零。`shift1` 到 `shift6` 将每方后七件的动作共同向后循环移相应件数。后两类均借用了完整日程。
- `patchA` 与 `patchB` 在原过程首次扳动的最早原始到达拍，分别只改正在扳动的一方最近一次记得的完成，改成原到达加二。只有该方在此拍扳动才有副本，空格表示不适用。该拍两方同时扳动则各有一个副本。
- `turn` 为首次扳动的件次，`moment` 为该次原始到达拍。`who` 为该拍扳动者，0 无，1 甲，2 乙，3 同时。`split` 是首次分用两口的件次。`changeA/B`、`fasterA/B`、`slowerA/B` 分别是本方最早变化、变快和变慢的件次。`joint` 和 `clean` 是原规则的双方改善及其中逐件无损标志。`shifts` 是六种移位中双方改善的做法数。

## 文件分组与计数单位

八件的装置名依次是保持位置 latch、免扳动费 instant、接入损失三拍 hot、无接入损失 free、逐件复位 reset、单口无接入损失 serial。除 instant 外换向费为一。latch、instant、reset 的接入损失为二。

- [scores](test_scores.csv) 每行一个装置与方法。runs 是该行现场或适用副本数。joint、joint_no_slower、any_slower、harmed、one_better 分别计双方改善、其中逐件无损、存在单件变慢、至少一方指标变坏、恰一方满足改善的现场。transfer 指一方总耗时升、一方降且两者相抵。net_up 是合计减少，net_only 还要求未双方改善。unchanged 要求每件耗时相同，neutral 要求两方均不满足改善且无指标变坏，only_faster 要求有变快且没有变慢。不同列可重叠。
- slower、faster 计件，turns、waits 计动作。outside、queue、service 按拍累加。total、worst、late 按方给出各现场总耗时、最慢单件耗时、超时件数的和。worst 是各现场最大值之和。better、hurt 计各方相应现场，base 是同批立即交的总耗时，net 是两方合计节省的带符号拍数。
- [forks](test_forks.csv) 记录首次行动、分开、当件或后来首次变快、配对比较和改经历的后果。first_both 按最早原始到达拍计，gain_now 和 gain_later 按件次比较。joint_only_hold 指只有同预算原地等达标。shift_wins 累加六个移位，earlier_shift 只算有更早动作且达标的移位。patches 及后续几列按单方副本计。[audit](test_audit.csv) 列核对量，traces 含各做法及适用副本，policy_calls 对应原判断。
- [examples](test_examples.json) 为按表中顺序事后取每类首例。主装置另把 trial 的 B7 收件拍延至两版全部完工后三拍，audit_cut 在末单未到、恰到、到达后一拍分别取证，前两次 joint 为空。[三件构造](opposite.json)单列。[law](law.csv)按错开与同拍的先后分组，shifted 为前移一件的双方改善数。
- [cut](test_cut.csv) 仅针对八件主装置。首次扳动那对完成后，stay 保持位置，home 接回同口，后缀 clear 同时清空个人经历，flip 同时翻转位置。diff 与 apart 记切点后首次耗时不同于原过程、首次分处两口的件次。forced 是只强制该次直接交的整条轨迹。[cut_scores](cut_scores.csv) 中 all 为全体，tail 仅收切点后还有工作的现场，两者的收益都按全程算。附加列才比较切点后的逐件变化。
- [keys](keys.csv) 在各组内按首次扳动者的 arrival 和 past 分组，past 用点隔开每次到达与完成的数对。turn_now、direct_now 比较本件谁快，joint_only_turn 等比较两条全程结果。first_case 以本件偏好挑首例。[ambiguity](ambiguity.csv) 把每键本件两种偏好的较小数相加得 min_wrong_now。min_lost_joint 单独最小化全程达标损失。两者同时取到的可能性另见[切分报告](CUT.md)。
- 五件和六件表另加 rank 前缀。h0 至 h4 是恒定接入损失，wave 为 1 与 3 交替。[到达表](rank_test_arrivals.csv)使用完整二进制串。[轨迹](rank_test_wave.csv)中 rank 是次序规则，double 是两倍规则，early 将后续动作循环前移一件。double_turn 指至少一次双方在同一件次扳动，simultaneous 还要求同拍。[评分](rank_test_scores.csv)和[分叉](rank_test_forks.csv)按固定与变化优先序分层。带 vs 的列计左侧达标而右侧不达标。copies 及其后各列按改记忆的副本计。
