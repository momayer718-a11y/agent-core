# 怎样复核

只取本目录全部文件，在本目录内执行

```sh
python3.14 -B verify.py
```

标准库、离线、单进程、只读。不要关闭断言。默认会重新枚举到六点四单，并用另一套程序独立核对关键计数，需要数分钟至十几分钟，取决于处理器。以退出码 0 和末行 PASS 为准。程序先按 [CONTENTS.txt](CONTENTS.txt) 核对其余 41 份文件的 CRC32 和字节数，结束再核一次。清单只帮助发现意外改动。要确定版本请另核对所取版本的文件。20 张数据表和 2 幅图均须从规则逐字节重建。

## 一个观测的单位

- 01 是点 0 与点 1 之间的一段。所有点对无向，按文本保留前导零。P、F、N 是三串订单。一个人只考虑当前订单，每次同单也可由不同的人走。不同人在动机上无关，压力测试特意重复订单，不能据此推断自然来单相互独立。
- n 是点数，L=m+1。开路者在 −2L 日后离开。接手者走 −L 日的 01。第 0 日只有对照走 01。第 1 至 m 日走 F。前三项 r=L，后两项 r=2L+1。两边第 r 日都走 01，随后重演 P，第 r+L 日都失约，之后 m 日订单两边一致。
- 首轮按未断、断后到期未恢复、清空旧印也足够、严格救回的次序划分。各段最少还能用到第 L 天走完，F 中走过的路在第一次裁决时都还在。若单看 F 的订单端点就能连 01，保留过去也一定能连。准时组有 01 到裁决时，森林中遮掉它必断。固定寿命用最近 L 天的实际路段决定当晚印路。
- experienced、control 分别为经历者、同时对照的 τ。缺席当晚到第 m 晚都在观察内。从末晚逆查连续可通的起点。0 是整窗免断，m+1 是窗末截尾。共同截尾归在相同，未知窗外结果。没有把缺席省下的费用算作收益。
- loss_days、gain_days 逐个非 01 点对逐晚统计单侧可通，两个方向不抵销。带 cases 的损益列只计有无。first、return、routine、second 指第一次 F、复访、重演 P 和第二次 F 或 N。more、less 是每张共同订单相对对照多花和少花的正值分别相加。第四、五项回访和重演 P 两组逐单同价，不再列恒零的差额。

## 逐项重建

|项|复算与数据|核对内容|
|---|---|---|
|一|[tracks.py](tracks.py) · [first](first.csv) · [effects](effects.csv) · [times](times.csv) · [examples](examples.csv)|按首次出现次序给外点命名，按该步可选标号数恢复重数。gate 是嵌套层，deepest 为通过的最深层。same_routes 只比较重演 P 走过的段。|
|二|[wide.py](wide.py) · [longer](longer.csv) · [long_times](long_times.csv) · [long_examples](long_examples.csv)|只合并 P。把全部有标号 F 的成功与否放在不同二进制位，全部严格首救逐份重演。|
|三|[fading.py](fading.py) · [fade](fade.csv) · [remove](remove.csv) · [bills](bills.csv) · [fade_examples](fade_examples.csv)|先剔除重演 P 走法或价格不同，再剔除逐晚通断不同。drop_old_e、drop_old_c 只从缺席时读数去掉 r 之前的沉积。drop_return_both 连 r 当天也去掉。changed 表示第一次删印后早晚类别改变。|
|四|[season.py](season.py) · [season](season.csv) · [season_times](season_times.csv) · [season_shifts](season_shifts.csv) · [season_examples](season_examples.csv)|按 P 在外点换名和两端互换下的等价类加权，所有 F 逐字保留。reset 是复市前清零后稳定的时点。shifts 只记至少一侧相对 reset 变化的区间。|
|五|[transfer.py](transfer.py) · [transfer](transfer.csv) · [transfer_times](transfer_times.csv) · [transfer_histories](transfer_histories.csv) · [transfer_examples](transfer_examples.csv)|另按从高到低的门槛顺序切区间。即使原来的 F 会抢先踩掉差别，也保留 N 仍能显露的差别。用各候选 N 在全集中的位置与允许订单集合做交集。|
|逐日|[exhibits.py](exhibits.py) · [diary](diary.csv) · [逐晚对照](nights.svg) · [分人计价](payers.svg)|fading 用 k=5 的五点删印例，其余四对都用 h=257/512。route 是当天走过的段集合，visible 是当晚印路，connected 是当晚 01 通否，watch 是观察段，读数为 numerator 除以 denominator。|

第三项中，距最后使用不到 L 天一定可见，超过 L 天一定不可见。恰好 L 天时，多留一晚取决于那次更新时已经减半的旧印余量是否达到 k/16。只须看更早四天的经过位，遗漏的项合计严格小于 1/16。等号归可见，k=16 复原固定寿命。这一简化只用于主程序，独立日历保留每次沉积。

## 后两项的整数如何读

每个门槛区间记作 (low/unit, high/unit]。unit 为 2 的 5L 次方。最早一次沉积在 −2L 日，第二次窗口末为 4L−1 日，折算到可见门槛只需至多 5L 个二进制小数位。逐段取当天的全精度读数即可确定区间，不用浮点数抽点。表内大整数可能超过通用电子表格的精确位数。

- 第四项 words 是标号次序数，any_strict、any_better、any_worse、both 分别计至少有一个区间严格首救、提前、变晚、两种方向都出现的次序。其余分类以及 times 表的每项和都按长度单位计。shifts 的 words 乘以 high−low 才是区间权重。报告的前后比较按 experienced 小于 reset 筛出，再数 control 与 experienced 相等的部分。
- 第五项 pairs 和 triples 是合法次序数，不乘 unit。若前 2m 单共用了 d 种订单，合法 N 有 (n(n−1)/2−1−d) 的 m 次方种。strict、no_new、sign_switch_history 按 P、F 的门槛长度计。no_new 是不能再配新订单的严格首救。eligible 是严格首救乘以能配的 N 数再加总。其余方向、费用和截尾按三元组门槛长度计。late_e、late_c、late_both 分别计窗末经历者断、对照断和同时断。
- histories 改回以 P、F 和区间为单位，去掉无合法 N 者。order 是不再行走时旧段逐晚的包含方向，same 表示完全一样，experienced 或 control 表示该侧包含对面。replay 是重复 F 的方向，available 是允许 N 后出现过的全部方向。times 表的 paid_more 和 paid_less 计有至少一张新单多花或少花的三元组长度。better_twice 同时要求原题和新题都比对照早。order_violation 检查占优方变晚或损失其他点对。
- examples 各表按类别保存首例。同一例可能出现在不同分类。第五项按 P、F、区间起点、终点、N 的顺序取首例。图示的公共门槛和以是否也比自己第一次更快拆分的比例是事后解释，未用于选择原分母或决定停止。

## 独立核对的范围

[calendar_check.py](calendar_check.py) 使用完整日历和全点对最短路，每条段的账本逐次加上 2 的 t+2L 次方，当晚除以相同尺度。它不导入主程序的选路、印龄或分层函数。418 次首例核对含连续区间首个有效刻度和右端。非平局再延长休市 1 天和 6 天核对缩放，保留本侧 01 而交换其余旧沉积，检查结果随之互换。还对较小格逐标号、不合并地运行 1210793 次日历。

- [fixed_check.py](fixed_check.py) 用实际所走路径后缀的并集重算九格首轮分类、逐单同价分母、同路线数，以及路线不同部分的全部时间格。
- [fade_check.py](fade_check.py) 从完整沉积重算全部 84 格分母、删印前后联表和费用。同一路径不跨越任何读数分界时，整段相邻 k 共用一次日历。
- [ruler.py](ruler.py) 从完整余额反查能分岔的全部门槛，逐个走首轮的订单树。每类可见变化用一份完整日历重演，对每一种新订单集合逐个枚举实际用到这些订单的有序字。据此核对第四项所有相对清零发生变化的区间，第五项提前、变晚、原题新题同时提前、改善且没有少通但有人多付以及方向翻转的总量。其他字段由主程序完整重建和交叉加总。这些是同一合成规则的独立算法核对，不能代替外部观测。
