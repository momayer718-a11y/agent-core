# 复核与读数说明

在只含本目录这批文件的独立副本里执行 `python3.14 -B verify.py`。只用标准库，无需安装、联网或向目录写入。保留断言。工程模块也能单独执行 `python3.11 -B -m unittest test_chronicle` 进行配套测试。完整核对由 [verify.py](verify.py) 顺序执行，包括单独的读数进程和重开进程。脚本先检查 [文件清单](SHA256SUMS.txt)中自身及其他文件的摘要，原样重建每个 CSV、JSON 和 SVG，在内存中逐字节比较。清单不含自身。若同时改动清单与材料，仍应与固定版本比对。

## 工程

[chronicle.py](chronicle.py) 是唯一目标模块，使用方式与边界见 [CHRONICLE.md](CHRONICLE.md)。[check_chronicle.py](check_chronicle.py) 对照[短串全表](chronicle.csv)与[重开原例](reopens.json)。短串字母不含坏形状与重复标识，另有[单测](test_chronicle.py)。inversion 优先于 barrier 归类。by_tick 和 inclusive 只在合法项计差异，prefix_only 只在全段非法项计错误接受。

## 研究程序各自看什么

- [plant.py](plant.py)按订单和常规工作生成实况，在评分副本逐线逐拍翻转末端值。两条独立同构机构也按日常工作另行更新。评分方才看得到接线、负载、完整工作过程和偏移。
- [reader.py](reader.py)在独立标准库进程内运行，只收每个槽新到的读数。它知道四通道含义、可选固定回路、偏移及延迟区间。首条消息只含槽数。之后消息有 before 和每个槽的读数列表。第 r 轮每行仅含通道编号、表记、位值，收件拍是 r−1。没有槽间合并、跨轮评分回传或等待真实查询后再改卷。槽的存放顺序固定，单槽决定只使用本槽记录。这里凭公开代码核对信息流，不主张操作系统隔离能抵御恶意程序。
- [experiment.py](experiment.py)保存判断后才推进真实工作。真时钟对照由宿主按已到记录另算，不回送给判断进程。最终按发生拍回填是事后对照。后到或尚未产生的消息从未进入现场判断。
- [score.py](score.py)在封存判断后生成派生表。列举时先按世界、偏移、投递，后按稠密、余数 0 至 3。判定与视图相互独立。例子按首次满足相应条件保留。
- [audit.py](audit.py)不导入上述实现。用空闲工位分配和集合判断推导真实工作与影响。每组偏移下，算出否定回路的读数最早何时全部到齐，同时考虑首次非法延迟。枚举偏移取最晚的反证时间，反证恰在 r 到达则第 r 拍交卷仍可保留。从原始工作逐拍重建记录链、交换、同构对照、首选与撤回、误停和失败分桶。

### 文件索引

dev 是开发，test 是冻结后才运行的留出。queue 是排队，cool 是冷却。以下省略前缀的文件均有两组订单的对应物。每组每机制按 448 个世界 × 3 套偏移 × 6 种投递，生成 8064 条运行。运行之间复用物理工作，不做独立抽样推断。

|文件例|每行或每项含义|
|---|---|
|[dev_old.json](dev_old.json)|正常工作中上一段订单位与取用位的配对、按订单位索引的旧表。两输入都有唯一答复，因此本期 unanswered 为零。|
|[dev_queue_work.csv](dev_queue_work.csv)|world 从 0 起算，left、right 的低四位按时间从早到晚表示占用。A、B、M、Y 和 effectA、effectB 每串 24 个字符，左起第 1 拍。F 为两线首次不同，U 为旧表稠密首错。0 代表不存在。|
|[dev_queue_marks.csv](dev_queue_marks.csv)|slot 从 0 起算。offset 和 profile 见下文。local、literal、known、backfill、last、most 逐拍各一字符。clocks 每拍四字符。|
|[dev_queue_log.csv](dev_queue_log.csv)|首项冻结，随后 24 对交卷与揭示。每行有载荷字节数和链摘要。|
|[dev_queue_onsets.csv](dev_queue_onsets.csv)|target 为评分影响范围。dense、p0 至 p3 为首错拍 T。每种方法依次给出首次单线选择拍、名称、首次错指拍、首次离开初选的拍，点号分隔，无则记 0 或短横线。|
|[dev_scores.csv](dev_scores.csv)|按机制、视图、真实回路与方法统计。四相合计的各运行项计四次，实际查询项各计一次。|
|[dev_clocks.csv](dev_clocks.csv)|主方法再按投递与偏移分层，同一套分母和列义。|
|[dev_reasons.csv](dev_reasons.csv)|仅在有首错且真实单线时，把主方法结果计入第一条适用原因。|
|[dev_examples.json](dev_examples.json)|首次符合各诊断的完整定位，含 T 拍各方法交卷。当场回路候选字符见下。|

原回路顺序为 A、B、and、or、M、twinA、twinB。偏移组 0、1、2 依次为 (0,0,0,0)、(−1,1,0,−1)、(1,−1,0,−1)，列序为甲、乙、订单、外部。投递依次为 now、one、three、jitter、holes、noY，确切投递函数见 [PLAN.md](PLAN.md)。边界空闲的 −2、−1、0 拍中仅保留收件拍至少为 1 的消息。主实验截止第 24 拍交卷，只能用到第 23 拍已收到的部分。backfill 事后把最终将收到的读数按真实发生拍重排，包含会晚于判断窗口才送达的行，永久丢失的行不补。

### 解码与计数

候选用 0 至 9、A 至 V 表示 0 至 31。按位相加，1 对应甲，2 乙，4 两线均有，8 任一有，16 直接跟随订单。候选字符 A 表示十进制 10，即乙或任一有，不能读成选甲。clocks 的四个十进制数字各自是偏移 −1、0、1 的权重 1、2、4 之和。只检查本通道收件时界。外部送达当拍排在本次交卷之后，不在此前缀。

候选决定中，A、B 表示单线，D 表示两线，N 表示零线，? 是影响范围混合，C 是无可行回路。这里的 C 是状态字符，文中时间 C 指当前连续正确选择的起拍。给定五回路的人工假设把 and 与 or 均视作两条影响线，现场恰有两条线都出现过 0 和 1，评分另由翻转结果决定。four 去掉 M，single 只留单线，open 把同构零影响解释加入。calibrated 等四个收件偏移域均为单值。literal 忽略时间界直接对局部表记，known 知真实偏移，backfill 还越过收件限制。last 和 most 按收件拍最后报 1、总共报 1 最多，编码 1、2、3 分别为甲、乙、平手。

- runs = clean + dirty。没有首错的视图为 clean。target 是 dirty 中真实单线的子数。dirty = hit + wrong + double + neither + mixed + conflict，依次是单线正确、单线错指、双线、零线、混合与冲突。matched2 除以 2 为同量对照的期望命中，即每次做单线选择时各猜甲乙一次取平均。
- 对 hit 统计 zero、lead、by_U、both_free，分别为没有一整拍余量的次数、整拍余量之和、开始正确选择不晚于 U 的次数、开始时两线各有多个收件偏移的次数。unsplit 为 dirty 中全程无分歧，split_late 为第一处分歧不早于 T。ever_pick、ever_wrong、retracted 是整个交卷序列中出现过单线选择、错指、从初选离开的运行数，含没有实际调用的拍。
- 查询级总数为 queries。held 是建议暂停的查询，cost 是其中原本正确，clean_cost 又限于全视图无错。kept 为未被暂停的正确答复。original_errors = saved + missed。只有指对真实单线且暂停才计 saved。错指后即使建议暂停也不算拦下，计入 missed。它是未被正确处置的旧错数，不能当作实际已经发出的错误数。
- 原因表优先计 hit，否则依次检查 no_divergence、not_yet、no_external、no_marker、clock、late、omitted、unresolved。clock 是已有收件经真校时即可命中，late 是还须回填，omitted 是还须补全缺行，unresolved 是完整读数仍未解。CSV 列序与诊断顺序无关。

### 交卷链

从 32 个零字节起，每行取 SHA-256（前一摘要字节拼接本行字节）。本行是 JSON 数组 [拍, 阶段, 内容]，ASCII、按键排序、分隔符后不留空格。freeze 包含旧表和槽数。before 包含整批新收件、独立进程输出的五项整数和按真时钟计算的候选。五项是主候选、直接对齐候选、四组各占三位的时钟域（甲为低位）、last、most。reveal 包含当前余数和各世界四个真实位。由程序顺序和独立重建核对，链本身不能证明墙钟先后或外部时间戳。

## 两个额外检验

[调用子集](DENSITY.md)中，[timelines.csv](timelines.csv)记录 24 位错误序列、决定起拍和复用条数。未决定在这里记 25。[density.csv](density.csv)列全体 k，[phases.csv](phases.csv)列指定余数。subsets 是运行与调用安排的总组合数。with_U 是安排中含 U 的次数，no_pick_dirty 是有首错但始终未决定。twin_wrong 为逐条替成同构反例后的错指。由 [density.py](density.py) 和 [check_density.py](check_density.py) 核对。

[首张迟到](PULSE.md)中，[pulse.py](pulse.py)对四个组分别重开判断进程，[pulse_score.py](pulse_score.py)只在揭示后评分，[check_pulse.py](check_pulse.py)用另一套表示重建。[pulse_dev_cool.csv](pulse_dev_cool.csv)等四张逐拍表，每个 world 和 offset 下按掩码 0 至 15 重复同样工作。掩码权重甲 1、乙 2、M 4、Y 8。at1、at2、at5 分别代表第 1 拍、2 至 4 拍、5 至 24 拍的四个偏移域。[链表](pulse_log.csv)沿用上面格式。

- [pulse_scores.csv](pulse_scores.csv)按组、回路和掩码统计。以相同原始工作的零掩码为基准。fewer_rounds、fewer_runs 计第 5 拍起候选缩小的拍数、运行数。before5_changes 计此前候选变化拍数。chosen、wrong_run、earlier、later、new_select 是运行级首次单线选择、错指、提早、变晚、从未选变为有选择。dense_dirty 与 dense_hit 单列每拍。dirty、hit、wrong、gain、loss、zero、lead 为四相首错量，其中 gain 和 loss 是正确新增与减少。整段查询计 held、cost、saved、missed。
- [pulse_minima.csv](pulse_minima.csv)只列四路全改比基准选得更早的真实单线记录，gained 按余数 0、1、2、3 的权重 1、2、4、8 记新增命中。min_earlier、min_equal、p0 至 p3 依次列能更早选、达到全改的选择时刻、在相应相位新增命中的最少改动掩码，点号分隔并列解，短横线表示无。举例见 [pulse_examples.json](pulse_examples.json)。
- [conditional.csv](conditional.csv)对原六种投递另算首次正确选择时的条件偏移。runs_chosen 为作出单线选择的真实单线运行。hit、both_free、both_still、relative_free 按四相命中计。最后两列检查加入已选回路关系后两线钟是否仍各有多解，以及被选线相对 Y 的偏移是否仍多解。首张迟到表也有这些列。
- [witnesses.json](witnesses.json)仅保留首次有新增的例子，逐项给出当时读数、两次相邻交卷的兼容时钟数和每个存活回路的首个示例。表中 observations 为通道、表记、值、收件拍。[figures.py](figures.py)从这些记录绘制[时间线](clocks.svg)。
