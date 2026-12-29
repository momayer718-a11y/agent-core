# 离线复核与读表

单独复制本目录，使用 Python 3.14 标准库。无须知道仓库、上一阶段目录或任何连接信息。进入副本后运行

```sh
python3.14 -B verify.py
python3.14 -B verify.py --full
```

第一行是常用入口，第二行还会重新枚举全部取样组合并扩大独立核对。均单进程，结果在内存比对，只打印进度和结论。完整入口需数分钟。成功以 PASS 开头的一行结束。不要关闭断言。入口逐份核对另外 68 个文件的 SHA-256，检查本地链接、引用行号和图形格式。摘要能发现副本损坏，入口本身仍需以可信发布版本为准。

## 两档检查

- 默认逐字节复建 34 张表与 4 幅图，包括从固定条件群重建全部 48,555 条事故前史、双组库存循环、684,283 对同日后果、反复失约门槛及反例。两个未从头枚举的输入为 [18,432 格](grid.tsv)与[48,555 条入组历史](lineage.tsv)，逐格核对取样等式、入组数和去重键。[五条起点](seed.tsv)由入组参数重生。
- [独立路径程序](audit.py)从无向管道枚举简单路径，按端点连通判断是否仍通，另一种写法结算溢流。核对最初五条、逐槽缺口、同库存量、改选与到水表。P、S 另外闭合全部集合。R 只独立检查至第 13 天，因为九种最短见证都已找到。主程序另核实第 22 天仍完整且搜索达到上限。两套程序均不声称 R 集合闭合。
- [独立日历与门槛程序](audit_grid.py)逐个检验有限 g 下的所有可达后继，并沿证据走到 g−1 的反例。无穷证据需可插入任意整圈。默认独立复走 1,274 条，包括全部旧合取、严格配对、示例及全表数据行号除以 101 余 1 的行。[独立干预程序](audit_once.py)复核全部 718 条、4,032 次可配改位及 30 行闭合表。两套程序由同一研究者按同一规则编制，并非独立实验室。
- 完整入口另对全部 48,555 条执行上述独立日历和门槛检查。[重新取样](recover.py)与[枚举](census.py)在不依赖两个输入表内容的情况下，从完整参数范围重造 8,626,176 个组合，核对 17,735,395 个首次漏送时机的分类、入组行与旧合取和主判标签。最终逐字节复建全部 36 张表和 4 幅图。

## 登记和读取顺序

|顺序|事前边界|结果与计算|
|---|---|---|
|一|[原五条及同时对照](PLAN.md)|[预测被推翻](PIVOT.md) · [规则](bed.py) · [单次](single.py)|
|二|[配平与替代](PIVOT.md)|[物料与选择](MATERIAL.md) · [计算](controls.py)|
|三|[未来供水表](WORDS_PLAN.md)|[存在与反转](WORDS.md) · [全表搜索](words.py) · [见证](witness.py)|
|四|[扩大条件群](COHORT_PLAN.md)|[结果](COHORT.md) · [间隔推导](GAP_PROOF.md) · [计算](cohort.py) · [分层](summaries.py) · [精配对](focus.py)|
|五|[第一次使用之后](ONCE_PLAN.md)|[结果](ONCE.md) · [干预](once.py) · [闭合表](blocks.py)|
|封存|第五项后停|[报告](REPORT.md) · [绘图](figures.py) · [复核入口](verify.py)|

## 通用记号

表格均为制表符分隔的纯文本。不要自动把带前导零的库存、间隔表或供水表转成十进制数字。库存、逐槽沉积和缺量按 abcdxe 写六位十六进制，A 至 F 为 10 至 15。每单位三分之一层。乙的 L、R、P、Q、I 依次为 ac、bd、axd、bxc、e。左右之间的 X、U、D、V、W 为 x、ab、cd、aed、ceb。走法中竖线隔开过渡与循环，减号为没有走。用作组名的 W 和 U 是经历组和对照组，与通路记号分列。

日 0 为第一次失约。第一次或第二次漏送各自的后果从缺席次晨记为 1。循环相位从 0 起。H 始终通，D 首晨通而后来断，S 首晨断后最终稳，F 首晨断后回来但不稳，N 首晨断后从未回来。这个 S 是单次结果代码。供水表考验的 P、S、R 分别为到末次缺席次晨仍一直通、以后也从未断、允许断但最终稳。两个用处可按表头区分。

## 第四、五项的表

1. [lineage](lineage.tsv)的 id 为不含表头的数据行号，从 1 起。first 和 stable 为第一次再通与此后永久相通的日期。joint、main 是上阶段所用的两层条件。[circuits](circuits.tsv)中 device、initial、loops 为同装置、再加同事故晨、装置加相同两圈的首行号。每圈用最小库存串标识，因为同装置同完整库存的正常后继唯一。new 是不在同圈，shift 是同圈错相，equal 是同日同态。shift 列为 W 起点在当日 U 之后几天，异圈记 −1。dawn 是 W 入圈日期。x、e 指 W 圈上对应槽，x_before 指从第一次受损晨到完整走完 W 第一圈的全部状态。w、d、m 为全湿、全干、都有。fresh 为第一次再通前走过的新路，routes 为 W 圈用过的路线。
2. [calendar](calendar.tsv)按历史列同日数、胜平败与方向相反的 mixed。equal_delta 是漏送实际库存缺量完全相同的对数，dx 前缀限此条件。both_broke 两边首晨均真断，both_stable 还要求最终均稳。faster、same、slower 比较最终稳定日期。dx_both 包含上述稳定要求。[matches](matches.tsv)逐行列两种事后严格子集，speed 要求异圈、缺量相同、同时真断且都恢复，hold 要求旧合取、反复不断、缺量相同且 W 从未断而 U 断过。
3. [repeat](repeat.tsv)按相位写一次结果。hold、restore 分别为单次是否所有相位都一直通、都最终能稳定。sW、rW、rU 为最小正常天数，inf 为不存在有限保证。sU 总是 inf。[bounds](bounds.tsv)为下界反例，[special](special.tsv)单列事后 11 天表的终态。格式见[证明](GAP_PROOF.md)。
4. [strata](strata.tsv)按组及 id、initial、loops 计。后两列口径在各子集内只保留首次出现的代表，涉及日历的列因此取代表行，不能视为所有相位配对等权。分组互相包含。no_x 从首次漏后都干，x_d 只要求 W 圈上干。novel 是首次再通前走过新路，single 是圈里只走一条水路。hold、restore 为 W 的单次保证。protect 与 persist 分别为 W 可保反复 S、R，old_persist 为 U 可保反复 R。lower_gap 为 R 的门槛降低。[patterns](patterns.tsv)按结构分组，[gaps](gaps.tsv)按门槛组合分组，[examples](examples.tsv)列首例。
5. [opening](opening.tsv)的 old 是旧菜单，day 为首次新路使用日，before、absent、next、received 为该晨、若缺席次晨、实际次晨、两种次晨的逐槽差。ordinary 为之后普通轨迹的再次使用类型，another 和 loop 分别数过渡和一圈。idle 是普通轨迹没走水的晨数。alarm 指满足最小 g 的表是否能再次激活新路，counter 先写 W 相位，随后写实际间隔，morning 和 move 是末次漏后第几晨又走哪条新路。idle_again 表示是否可遇到无路可走的送水日。quiet_gap 为同时保证 S 和从第一个 0 次晨起不再走新路的最小间隔。点为不适用。retired 另要求普通状态下第一次以后也没再走过新路。
6. [closing](closing.tsv)中的日期从首次新路使用的次晨起数。first 为首次相通，stable 为永久相通，0 表示没有。orbit 为最终循环最小串，s 为反复不断的间隔，减号表示普通尾部都未稳。lock 为第一次用后只准走旧路，skip 为当日漏掉，之后动作不限。natural、locked、skipped 各记普通稳且 s 有限。[eligible](eligible.tsv)为每行可改位分母，[placed](placed.tsv)保留湿槽一致的实际库存对，action、price 比较下一次正常动作和所有可行乙路线价格。[retired](retired.tsv)与[swaps](swaps.tsv)有合并同态前后的计数。[blocks](blocks.tsv)逐行检查正常一天及漏后正常一天。
