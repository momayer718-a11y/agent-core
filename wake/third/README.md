# 第三轮 · 信号何时值得改变行动？

**[总报告](RESULTS.md)** · [原预判](PLAN.md) · [核验与修订](AUDIT.md) · [实访回读](RECEIPTS.md) · [机器摘要](summary.json) · [上轮](../second/RESULTS.md)

八项已结案。五项研究 116 席，E3 另 32 席。追加读表 24 席和单图预算复测 12 席各自结算。E1、E2 是程序。所有实访均返回且封存。

**从一张反接的表读起。** 四架表换上没见过的新刻度，把旧表显和实测量逐瓶对齐交给新人，反接时 4/4 批全中。拆成两列频数，0/4 批全中。换一条固定的量程外规律，旧观测可以不变，新答案却有一半要改。[看一架具体的仪表](contact/REPORT.md) · [登记与逐批修订](contact/README.md)

## 八项各自回答什么

|分项报告|观察|不能从中推出什么|
|---|---|---|
|[07 擦掉最初的脚印](../lab07/third/REPORT.md)|四图两图读差，一图随后反向移动。|分开时未必需要不同动作。|
|[08 错报消失后的路费](../lab08/third/REPORT.md)|一图省 20，另外三图持平。|没有首代多付的样本，不能估计回本率。|
|[09 只切回程](../lab09/third/REPORT.md)|三组末位所见变化，两组能追到首访。|换了指令也可能有共同最优解。|
|[10 读数到得及吗](../lab10/third/REPORT.md)|及时、迟到、接反各选对 8、3、0 份，每组 8 份。|高低分档也能解释选择。|
|[11 另一人先交付](../lab11/third/REPORT.md)|并发组 8 人都复查到一笔，没有重复请求。|没有人在实访中遇到提交拒绝。|
|[E1 真正写入时](https://github.com/momayer718-a11y/agent-core/blob/002073076a96ceed5f3f1abe494dd7238e693d8f/wake/application/third/REPORT.md)|分步重读仍错写 21 次，事务内复核同库 0 次。|覆盖不到独立接收库。|
|[E2 两份材料相矛盾](https://github.com/momayer718-a11y/agent-core/blob/79cdefe3fd715e5818b56d998c9248600fdc48a3/wake/shadow/third/REPORT.md)|预先指定的 18 个开发例两法均未核定。|减少可能性也未必足以裁决。|
|[E3 缺尾与隐藏漏记](https://github.com/momayer718-a11y/agent-core/blob/4f53723fdb39d3fdc2d3ac8520e47a99290b1d6e/wake/transfer/third/REPORT.md)|32 人读对主表，实际断言有 5 错、12 未决。|表内答对不能当成真实效果核实。|

**[07 单图预算复测](../lab07/third/holdout/REPORT.md)** 在主实验后选图并冻结了规则。新访客 12/12 条路线符合预留返程的预测。另一个规则只对 2 条，却也能预测所有终点与收成。

## 如何跟踪推演顺序

[八线首版与口径差异](REGISTRY.md) · [首批阶段记录](CHECKPOINT.md) · [结案前的逐项发布索引](https://github.com/momayer718-a11y/agent-core/blob/722e11171d0ca5cc2eb795f89954d29f4176f05d/wake/third/README.md)

1. [A · 上轮轨迹](HISTORY.md)重算改变动作的必要性。两人都选对时，终态反而可能相同。
2. [B · 4,096 张表](CHANNELS.md)拆开时间、内容和可靠性。[路况旁证](ROADS.md)另用固定路线作比较，和中性实访分开。
3. [C · 增大量程](SCALE.md)检验何时应该选一个两种历史各自都不占优的动作。[追加读表](contact/PLAN.md)检验接法事先未知时的交接。
4. [D · 逐图复核](DECISIONS.md)区分共同最优的一步和整路。[延迟](DELAY.md)比较复现实走、保住最高收益的两个截止点。[工程交叉核算](https://github.com/momayer718-a11y/agent-core/blob/e886556b6884bbd87f548a93ce8f60025608cb07/wake/third/ENGINEERING.md)重建写入时点和同观测异真值的历史。

在仓库根运行 `python3.14 -B wake/third/verify.py --finite`。主分支包含八项，研究版包含五条研究线。两版均有两项追加。[逐项固定版本及校验范围](AUDIT.md) · [文件清单](files.json) · [核验脚本](verify.py)
