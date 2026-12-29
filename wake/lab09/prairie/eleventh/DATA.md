# 第十一阶段 · 数据与只读口径

单独复制本目录即可复核。只用标准库，命令为

```sh
python3.14 -B verify.py
```

正常退出的末行为 PASS。先核 [SHA256SUMS.txt](SHA256SUMS.txt) 中各文件，再在内存重生全部表和图，跑不同算法及有限见证检查。不会更新表、缓存或汇报文件。摘要用于识别文件的变化，版本来源以发布记录为准。有限检验不替代正文中的任意规模证明。

## 登记顺序

|阶段内顺序|事前记录|报告|主算|独立核对|
|---|---|---|---|---|
|1|[起点](PLAN.md)|[反转](PIVOT.md)|[原图闭包](ring.py)|[余票区间](check_words.py)|
|2|[第一表后登记](PIVOT.md)|[边界](SECOND.md)|[分段图与同步运动](arcs.py)|[公式、反例和共同循环](check_words.py)|
|3|[主动选择](THIRD-PLAN.md)|[不许卡死](THIRD.md)|[放行策略](live.py)|[反向求值与无解条件](check_live.py)|
|4|[拒绝](FOURTH-PLAN.md)|[拒绝下界](FOURTH.md)|[四套程序](refusal.py) · [最优值](minimax.py)|[计数公式与预算反推](check_refusal.py)|
|5|[实走与等长干预](FIFTH-PLAN.md)|[行动位置](FIFTH.md)|[标记和状态图](motion.py) · [逐边查找](physical.py)|[逆向到达和位串更新](check_motion.py)|

第三项检查后，无拒绝模型里少看一点仍有无解情形，才增加明确拒绝。第五项后停止。第二项的精确预判来自第一表之后。第三项关于所有原本有限行的主动精确长度，第四项删一步的错误公式，第五项每轮物理动作的精确计数，均在对应表出现后形成。图中的九点四票与五票轨迹是便于阅读的例子，按固定图重放。没有把挑出的例子当成总体统计。

## 如何读表

- [words.csv](words.csv) 和 [catalogues.csv](catalogues.csv) 对应第一项。点名从 0 编号，sensors、词、前缀和循环按文本读，保留前导零。K_only 与 L_only 是各自独有的字典序最先的最短词。短横线表示没有或空前段。inf 为可永远同词。可见点是固定的，其他动作一概抹去。joint_states 只计仍有共同解释的状态集合对。
- [arcs.csv](arcs.csv) 和 [boundary.csv](boundary.csv) 保留每个含 0 的非空位置集。旋转等价的计算可共享，行数不等于独立重复。pairs 为两边段分配数之积。min_K、max_K 为让真相 K 走到段内各极值后，仍相容的最小及最大总数，L 同理。guarantee 计首个保证分开的可见动作。
- [live.csv](live.csv)、[live_counts.csv](live_counts.csv) 和 [policy.csv](policy.csv) 先给定 K、L，控制者只需分清这两种。passive 全放行，active 在保证下一个动作能发生的前提下优化。策略从 0 状态起，open_and_successor 中的 2>5 表示放行点 2，若点 2 动就去状态 5。K、L 为最终判断。表只列最小反转和指定八点例的可达策略。
- [refusal.csv](refusal.csv) 以三段全部分配为分母。group 为整批请求，serial 为不计长度的单点程序，short 删第三步整理，sized 使用长度和计数器。wrong_low 为低票误判，wrong_high 为高票误判。命令总数、成功数、拒绝数分别取最大，未必来自同一起点。error_trace 的加减号表示成功和明确被拒。[minimax.csv](minimax.csv) 是另行枚举未判定集合、对全部接口动作求的最小最坏拒绝数。没有把 timeout 当作拒绝。
- [equality.csv](equality.csv) 以单次接点间移步为单位，列三位标记、第一处可选点、当地可能控制状态及回复的汇总。cases 会把普通请求的两种结果分开计，待走状态没有请求。唯一合格点与预期写入点不同时计入 other_active。
- [motion.csv](motion.csv) 按当前合格位置和所携方向归一化，每个三段分配对应 42 个阶段与待走状态。暂态和周期按接点间移步计。base 是原走法，turn 是干预。relative_votes 是顺着携带方向的票数，净位移也按该方向记。反向携带时换回固定坐标，票数换成 n−K，位移反号。
- [physical.csv](physical.csv) 每个原环起始图一行，以 0 号接点、正向、完整 Q 起步。word 的第 i 位是点 i 到 i+1 的朝向。next_relative 为本轮结束后以新接点为起点旋转的原图。all_fires 包括内部合法翻动和成功接点动作。probe_walk 是找票与找空位的往返边数，edge_reads 是查找中查过的边数，link_hops 为接点间移步数，一段长 d。rounds_to_cycle 是进入相对轮界循环所需轮数。另核旋转与镜像。两版每次完整移动后的全部可变状态相同，表中只保留一套共同数据及两种净位移。
- [returns.csv](returns.csv) 按 K 汇总每个相对周期与暂态。[trace.csv](trace.csv) 取九点四票、五票在相对轮界循环上字典序最先的图。at 和 land 使用三个接点的编号 0、1、2，physical_fires 列原环点号 0 到 8。base_hops 与 turn_hops 的符号表示逐步有向移动，position 是累计值，不按三取模。路程结束时处于同一位置，才共享 edges、tags。phase 记录本次发出请求的阶段。

## 图与边界

[三图生成](figures.py)只读数据和登记规则。[一次观察与测试](trial.svg)按原环点号记，[标记变化](selection.svg)按接点画，[有向路程](paths.svg)在一个稳定轮次内展开。不同取样窗口不算独立样本。图与表均为合成数据。独立核对指同一项研究内使用不同计算路径，未安排外部评审。
