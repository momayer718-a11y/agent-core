# 数据口径与只读复核

只需本目录的文件和 Python 3.14 标准库。在该目录中执行

```text
python3.14 -B verify.py
```

[入口](verify.py) 先检查 [摘要](SHA256SUMS.txt) 所列全部文件、本目录的文档链接和静态图结构。随后在内存里从头生成各表和图，与文件逐字节比对。最后运行 [独立核对](independent.py) 并重查摘要。成功以 PASS 结尾。需要启用断言。独立运行各个制表模块会尝试新建文件，复核入口只调用它们不落盘的函数。目录可设为只读。摘要用于核对文件一致性，自身不列入自身。

## 共同记法

- 坐标从零开始，点 i 右边的边为 i，连接 i 和 (i+1) 模 n。正向为坐标加一，负向为减一。字符串最左是点 0，十进制集合掩码最低位是点或边 0。含前导零的输入按文本读。
- H 是 s 相等边。第二项起，M 是 t 相等边。第二、三项的双层规则和第四项开关用同一套状态。第四项变的是后端写权限。第五项更换工作规则。两套程序的点字段和四元寄存器不同。
- 每个寄存器按从高到低的混合进制编码。第二项 (2,2,5,3) 对应方向、印记预期、阶段、选择值。第五项 (2,2,6,3) 对应方向、核对失败、阶段、选择值。方向 1 正、0 负。相邻两个寄存器逐项模加解读边上任务。点寄存器逐项用句点分隔。l 小写表示存活位，w 为预计下次重置，b 在第二项的表中表示印记。
- 采样表 group 依次为 0 分块输入全零控制、1 交替输入随机控制、2 分块输入反向的单 H 单 M、3 随机输入随机控制。run 或 rep 是组内从零开始的重复号。随机样本是固定伪随机流的合成运行，不与挑点路径、构造对照或解释器复算相加。各项起始条件、抽取次序和分母见登记。
- cut 是截尾标记或截尾总数。没有完成时不填完成时间。空白也用于未发生或不适用的事件，如从无逆步。0 拍表示初态已有。第一项到第五项的登记运行均完成，无截尾。统计检查不计算新的独立样本。

## 第一项

[程序](single.py) · [事前条件](PLAN.md)

|表|含义|
|---|---|
|[labels](labels.csv)|每个 n、是否包含纯色、方向表号的输入分母和两个方向的成功数。smaller 为较小者。|
|[optima](optima.csv)|score 标出优化目标或中心点基线。ties 是并列表数，first 取表号最小者。|
|[vectors](vectors.csv)|每个有效方向向量的闭类和静止状态数。通过位集 1 负、2 正、0 两侧都无全初态保证。|
|[graphs](graphs.csv)|全部向量汇总。clock_arcs 含选择到但不动的点，图搜索可略去自环。tests 为输入与表核对数。|

独立核对按方向相邻的汇入边计算静止状态数。对 232 表，全正标签等于所有负号在环上至少相隔三个位置。k 个负号的摆法数为 n 乘以组合数 C(n−2k−1,k−1) 再除以 k，k 从 1 到 n/3 的下取整。可从一个负号出发，把额外的空位分到 k 个间隔，再去掉起点重数。

## 第二、三项

[第二项登记](PIVOT.md) · [三点更新](seam.py) · [时钟登记](THIRD-PLAN.md)

|表|含义|
|---|---|
|[local](local.csv)|[局部核对](local.py) 按动作分类，前后端分别计数。|
|[paths](paths.csv)|[选点路径](paths.py) 的三段分开计。ticks 是点选总数，moves 是移动数，turns 只记决定时改变方向。|
|[path_example](path_example.csv)|七点挑选路径每拍后的完整图。H、M 为掩码，site 为本拍被选点，初态用 −1。|
|[lengths](lengths.csv)|[另算长度](lengths.py) 用消去距离、印记和初始阶段重数独立算出的路径合计。|
|[clocks](clocks.csv)|[均匀时钟实走](clocks.py) 和 [边上解释](dual.py) 核对。first_H、first_M 分别为首次唯一拍数，first_reset 是两者唯一后的首次可追溯重置，certified 是首次真决定。observed 含空拍，solo 是 H 唯一后的移动数，wrong 和 last_wrong 只在这些移动中算。|
|[clock_summary](clock_summary.csv)|按规模和初态分组。med_cert 是较小中位次序统计，ever_wrong 是曾逆行的条数。|
|[fair](fair.csv)|三份同步日程按每三拍观察，后端先行按每两拍观察。给出每点最少与最多入选次数、观察次数和 H 数范围。|

## 第四项

[登记](FOURTH-PLAN.md) · [程序](writers.py)

|表|含义|
|---|---|
|[stretch](stretch.csv)|prefix 和 L 为原环首次重复的前缀与周期，按实际位移计。N 是延长后长度。H、M 是延长后的条数。literal_moves 为逐点查验的步数，其余按局部周期完整检查。|
|[stretch_example](stretch_example.csv)|两条最小延长例的前端写前和写后字段。末图随读头平移复现。|
|[paired](paired.csv)|只在两端点选。shifts 是成功移动 M 次数，attempts 包含未成功的尝试。two_writers 为步前允许两个点写的次数，prep 与 gated_prep 是两条规则实际发生的准备写。|
|[paired_summary](paired_summary.csv)|按 n 和少数 m 汇总配对数据。|

## 第五项

[登记](FIFTH-PLAN.md) · [单点更新](solo.py)

|表|含义|
|---|---|
|[solo_local](solo_local.csv)|[直接约束](solo_local.py) 对前端、后端和其他点的检查数。|
|[sectors](sectors.csv)|[分段程序](sectors.py) 比较周期类型词与算术条件。pass 含纯色，mixed_pass 只计混合。|
|[prepared](prepared.csv)|每条指定三点段的起点、方向、输入及七条分界掩码。单段的分界与起步 H 重合。matched_moves 是每对核对的实际位移。|
|[prepared_summary](prepared_summary.csv)|构造对数、去重输入数、每个输入的构造重数范围和成块对照。|
|[intervene](intervene.csv)|一段或七段、是否改 w 的四条逐拍记录。H 为唯一边的下标，M 为掩码。D、F、P、Z 是该拍后的边上任务。reverse 在当前步末改向，下一次位移才沿新方向。|
|[solo_sample](solo_sample.csv)|[点选样本](solo_sample.py) 只计 H 邻点的选择，含静止后端。repairs 计报警时的前端动作，solo_repairs 只看单 H 后。start_cycle 以点选为单位，period 以位移为单位。end_H、end_M 为条数，at_edge 为停止时唯一 H 的位置。|
|[solo_summary](solo_summary.csv)|分组的证书数、截尾数、证书中多分界条数、曾逆走条数和点选量。|

独立程序重新从随机流构造输入和初态，随后丢掉 s、t 和点寄存器。只更新边的集合、边上方向与符号记录、点上的预期和存活位，核对全部 384 条的时间、动作计数、逆步、修复、周期和终态，以及四条干预轨迹。相同伪随机流只用于复核，不能增加分母。

[两图生成程序](figures.py) 从预置和干预表生成 [分段图](boundaries.svg)，从第三项的完整 65 点第 3 组生成 [时序图](timing.svg)。[共用表工具](tables.py) 只规定文本格式与新建模式。
