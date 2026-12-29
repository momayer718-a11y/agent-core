# 只读复核与口径

只需本目录，标准库，无外部资源。进入目录执行

```sh
python3.14 -B verify.py
```

正常结束输出 PASS。复核先比对 [SHA256SUMS.txt](SHA256SUMS.txt) 列出的全部文件摘要，再重生表格、反向核对状态、逐张走小盘、检查图和文档链接。只在内存里比对，不覆写材料。摘要用于检测文件缺失或变化，版本来源以发布记录为准。复核能查整数条件、登记数据和有限见证，文中的一般证明仍需阅读。

## 顺序与分母

|事前记录|运行与数据|结果与独立核对|
|---|---|---|
|[第一项](PLAN.md)|[一块以内](first.py) · [逐接法](one.csv) · [分组](one_counts.csv)|[预测反转](PIVOT.md) · [按响应细分](audit_routes.py)|
|[第二项](PIVOT.md)|[两块](two.py) · [逐接法](two.csv) · [分组](two_counts.csv)|[下界](SECOND.md) · [按响应细分](audit_routes.py)|
|[第三项](THIRD-PLAN.md)|[两树](grid.py) · [九组](grid.csv) · [整数条件](certificate.csv)|[上界](THIRD.md) · [三角形核对](audit_grid.py)|
|[第四项](FOURTH-PLAN.md)|[初始摆法](placement.py) · [十二组](placement.csv)|[干预结果](FOURTH.md) · [重建与见证](audit_placement.py)|
|[第五项](FIFTH-PLAN.md)|[来路规则](channels.py) · [校准](channels.csv) · [未校准](cycles.csv)|[行动与反转](FIFTH.md) · [区间与实体图](audit_channels.py) · [实体图计数](physical.csv)|

先登记第一项，第二笔记录实际第一项与第二项预判。发布第二项和第三项登记时连接中断，先在本地锁定各文件摘要，第三项运行后原样推送该登记。第三项与第四项登记、第四项与第五项登记随后依次发布。交错长度的精确式与交换一块后稳态多数的通式都是看表后提出。第五项后停止实验。这里没有抽取现实样本。不同接线、初态或同一循环的不同窗口均不代表独立来源。

## 表中数字怎么查

- n 是长线房间数，M=n+1。共同前缀越长，辨形越慢。保证长度包括首拍，等于最长同词长度加一。首两项的 known 与 unknown 分别固定控制初始朝向为零和容许任意朝向。inf 是有永远相同的记录，equal_forever 是这样的跨形状初态对数。分组表中的 blind 数接法，best 为该组最佳保证，example 给出其中一个。双挡板剔除顺序为不可达优先，其次无法回到房间。
- 第三、四项 prefixes 节点数包含空记录。line 和 short 是最长同词的一对初始票数。第三项 upper 是构造上限，beats_proved_zero_lower 只检验此上限是否严格小于已证固定管下界。False 无法判定两种最优解的胜负。第四项 flips 是两棵树合计初始翻面数。zero、block、mix 即原摆法、成段、交错。status 记录原搜索，resolved 是按登记规则补界后的状态，last 是最终共同长度，required 才是保证长度。本次没有动用截尾补界。
- 校准表 live 是保留通道，lane0 和 lane1 将两门接入同一通道。pairs 数全词相同的票数对，bad_states 数最后门号或末票数不符的单边状态，两种形状相加。physical_maps 连旁置位也枚举，短线旁置位两种取值对应相同的活跃挡板图。distinct_words 数完整门号词。
- 未校准表 swap_first 为对调接点的动作块数，P 是整圈长度。initial_pairs 是结构证明覆盖的全集。layout_trials 是每个规模与接法的逐跳通路核对数，等长的管道只算一次内部路径，随后各自检查出口位置。max_hops 只数一次回管访问的最多控制步。min、max 是完整定位开始时穷举余票得到的整圈 1 数范围。end 是圈末余票。action_ones 只数动作。steady_word 和 steady_ones 是重复圈全词与其中 1 数，前导零保留，按文本读取。
- 图由 [figures.py](figures.py) 在内存生成。[门号顺序](order.svg)用第五项已登记的 17 间长线作算术示例，[初始摆法](placement.svg)和[动作](actions.svg)直接取第四、五项封存表。

## 核对方法的独立性

第一、二项主算沿状态对找重复，核对从每个状态的后续门号逐层分组。第三、四项主算按实际共同前缀分裂票数矩形，核对按所有三角格的阈值排序，另重放见证。第五项主算逐个票数和实际通路，核对按整数区间再算一遍，并在小盘直接逐间翻板。核对代码与主算均属同一项研究，独立性来自不同计算路径。没有另设外部评审。
