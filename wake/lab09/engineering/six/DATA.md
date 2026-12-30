# 从一条决断查回全部工作

只复制这一目录，保留原名和换行。进入副本后运行以下命令，无需安装依赖。完整复核使用标准库，保留断言，不启动实验之外的服务。

```sh
python3.14 -B -m unittest test_splitlog
python3.14 -B inspect_case.py test 2 shared one
python3.14 -B inspect_case.py test 2 shared swap1
python3.14 -B inspect_case.py test 70 split one
python3.14 -B verify.py
```

[查看程序](inspect_case.py)针对八件、二十三件后段，用 dev 或 test 选组，接着是现场编号、shared 或 split、做法。past 是个人之前各件的原始到达相对本次到达的差、选择的等待、递交后至完成的耗时。shown 是此次提供给以后决断的耗时，遮去时为空。物理完成时刻仍在。图中现场来自留出，均为事后取图。

## 复核顺序

[verify.py](verify.py) 先核对[摘要清单](SHA256SUMS.txt)列出的 91 份文件，检查本地链接、语法和图。清单自身未递归计入。复核重新生成全体 CSV、JSON、SVG 共 58 份，内存中逐字节比较，最后重查摘要。复核侧读取的冻结表在前一步已与重建值核对。以下每行独立核验的是算法，样本同源。

|对象|产生材料|复核依据|
|---|---|---|
|工程|[五种凭据](splitlog.py)、[单测](test_splitlog.py)|[逐对检查顺序和唯一性](check_splitlog.py)，另起进程重读相同事件、坏顺序、迟到和重复|
|最初线路|[原始到货与服务](world.py)、[实验](study.py)、[计分](ledger.py)|[逐拍日历](audit.py)用递推规则验决断和每一段服务，另算得失与换名|
|持续等待的经历|[实际历次耗时分组](shadow.py)|[到货二进制前缀与碰撞位置](check_signals.py)独立还原可见经历及同键计数|
|接回|[决断](restore.py)、[接回时点](rejoin.py)|[按两次顺利的位置和各类慢返还次数重建](check_rejoin.py)，并[核对连续两次机会](opportunities.py)|
|经验方向|[定向更新](cross.py)、[完整到货表](transfer.py)|[按上一次同类信号预测动作](check_transfer.py)，另[推算各件代价](costs.py)|
|图|[提取留出两对记录](figures.py)|完成拍、等待、后果与[静态图](crossing.svg)逐值和逐字节核对|

## 工程材料

[projection.csv](projection.csv) 每行一个长度与截止。inputs 等于 valid、order、duplicate 之和。先归类收件次序，再判断同臂同件同字段重复。其余为替代算法的不同结果数，可重叠，解释见[模块说明](SPLITLOG.md)。[receipts.json](receipts.json) 还保存重开原件。stream 是完整证据表，order 为每次送入的行下标，result 为模块输出。view 是另算的动作和上次完成在本次到达时是否已获悉。前件证据缺字段则先报未决。

## 研究的共同读法

- 所有编号和件次从零开始，找不到的件次为 −1。A、B 为两方各自的提前表，按字符串读取以保留前导零。1 早一拍，0 正常。lead 为 0 表示甲同拍先服务，否则乙先。P 是这一方，W 是另一方。这个标签由核对侧使用。实际决断函数只能取得本方数据。
- 第 i 件原始到达 10i。第 0 件 W 晚两拍。第 5 件起按各自位串减一拍或不变。前五对均同台。经验方向试验另在第 5 至 8 件插入两方同为 1010 的分台工作，表内位串从第 9 件才开始。
- 一条轨迹每对一个字符，先 W 后 P。把字符按 32 进制读作整数，最高位是 W 主动等几拍，低四位分别记两边递交至完成耗时减一。P 一直直接交，首两件两方都直接交。

```python
n = int(symbol, 32)
wait_w, span_w, span_p = n // 16, n // 4 % 4 + 1, n % 4 + 1
send_w = arrival_w + wait_w
done_w, done_p = send_w + span_w, arrival_p + span_p
```

两边均在完成前一拍开始服务，完成即获悉。W 总耗时为 wait_w + span_w，P 为 span_p。超过两拍才算超时。排队为递交到完成减一，包含同拍接入损失。0 表示双方直接交且均顺利，E 表示直接交后相撞，G 表示 W 等一拍且顺利，U 表示 W 等过仍撞。对照和记忆副本保存实际用时，替换的观察由做法名与规则恢复。

### 总账

scores 文件中 runs 计现场或接回组合。all 作用于整个日程，body 只看前五件后的部分，warm 只看前五件，suffix 只看经验方向试验的末四或六件。against 是对照，经验方向表默认对照 type。每一方总耗时严格下降且最慢、超时均不增加计 better，三项任一上升计 hurt。

|列|计数方式|
|---|---|
|both、onlyW、onlyP、betterW_sameP|双方改善、仅某一方达标、W 改善且 P 逐件不变的现场数|
|cleanW、cleanBoth|W 改善或双方改善且没有一件变慢的现场数|
|harmed、slower、flat|至少一方指标恶化、有变慢单件、所有单件耗时相同的现场数|
|net_up、net_hurt、transfer|合计省时、省时却有一方受损、一方增加一方减少且相抵的现场数|
|saved、lost、net|各件节省和损失分别累计的拍数，及节省减损失|
|fastW、slowW 等|变快与变慢的工作件数|
|wait、queue、service|等待、排队及服务总拍数|
|totalW、baseW、worstW、lateW 等|试验与对照各方总耗时，试验各现场最慢单件之和、超时件数|

### 最初线路

以 case 连接 [days](test_days.csv) 与 [shared](test_shared.csv)、[split](test_split.csv)。pa、fa 为甲的提前周期和首次位置，乙类似。周期 0 不提前。no_advance 表示 W 不提前，solo 是只有 W 有提前，nonmultiple 表示 W 周期非 P 周期整数倍，covered 表示 W 的提前全被 P 同时提前覆盖，offset 表示周期成倍但错相。完整日程分类仅供评分，动作不看分组。

direct 始终直接交，keep 保留等待，drop 从后段直接交，loose 把普通顺利也当成证据，one、two 仅用早到顺利，hide 与 swap 后缀 1 或 2 指遮去或互换 W 第一次早到的耗时。plain 为无提前且保留等待。early、first_return、first_visible、first_choice、stop、resume、jam、hidden、swapped 是全程首次发生对应事件的件次。first_return 比同一方法两种接线下的返还，first_visible 是来得及看到它的下一次决定。opposite 标记首次停等时两处经历相同而当件偏好相反的记录。

[forks](test_forks.csv) 按接线和分组计现场或次数。exits、entries 分别是停等和恢复的动作次数。[signals](test_signals.csv) 与 [exposure](test_exposure.csv) 另用旧习惯取证。prior 是第一次停止之前或当次决断已看到旧习惯下的差别，若未停止则计到末次决定。induced 标记实际停等引出的差别先于旧习惯下的任何差别。earlier_joint_loss 计第一次同台误停前已出现过旧习惯下接线差别的现场。[keys](test_keys.csv) 的 runs 是不同完整经历数，moments 为决定点数。min_wrong 逐键累加两种当前偏好较少的次数。[shadow](test_shadow.csv) 按 W 整张到货表匹配一个 P 同步的同台对照。examples 为各标记首次原例，audit 计实际核验轨迹和件次。

### 接回

[接回日程](rejoin_test_days.csv)按 case 连接编号为 0 至 3 的四份表，文件号为 case 除四的余数。接回 cut 及事件件次都相对后段。cut 等于后段长度为 steady。rejoined 含全部实际接回。ready 表示首停严格早于 cut，余者 pending。peer_normal 与 sync 是 ready 内 P 从不提前和双方到货表相同两个子集。

bare 首停后不恢复，lock 遇慢后全恢复，global 慢一次就整体反转，type 按是否提前分开反转，parity 按奇偶分，mask 仅改首次停止后第一条慢返还记忆。release 是首停。return_index 和 visible 为 bare 相对永不接回的首次返还差别及下一次可用位置。opportunity1、opportunity2 为首停且接回后最先两次到货同拍。back 为首次从停等改回等，change 比较改记忆后何时首次改变行动。

[events](rejoin_test_events.csv)的 hint、visible、restored 计出现该事件的组合。cut_to_visible、cut_to_back、jam_to_back 仅累计存在相应事件时的件次间隔。jams 计首停且接回后的实际相撞次数。second、protected、extra_between、clean_protected 计出现第二次机会、第二次避免、两次中间另有碰撞、第二次避免且中间没撞的组合。never 指没有首停，no_restore 要求已经遇到首停后的冲突。[opportunities](opportunities.csv) 的 pair 是两个机会对应的 W 提前位。各明细另见[接回报告](REJOIN.md)。

### 经验方向

[rejoin](transfer_test_rejoin.csv) 与 [stay](transfer_test_stay.csv) 表内自带两张到货表。spaced 两方各自都无相邻提前，burst 至少一方有。first 是首停后第一次慢返还的新工作下标，source 是该次类型。forward 从早到带到正常，reverse 反向，both 双向，mask 只使另一类看到普通耗时，change 为相对 type 首次动作不同的位置。events 的 changed 计现场，moves 计改变的动作数。[law](transfer_test_law.csv) 中 good 和 bad 是受影响件次净省或净损的次数，wrong_list 与 wrong_sum 分别计预测位置不同的现场、预测代价不同的件次。pair 按固定程序找同段个人过去的首个相反例，展示例不增加分母。
