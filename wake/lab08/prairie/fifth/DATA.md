# 离线复算说明

依次登记 [PLAN](PLAN.md)、[PIVOT](PIVOT.md)、[STRESS](STRESS.md)、[BOUNDARY](BOUNDARY.md)。运行 `python3.14 -B verify.py`。文件都在本目录。正常返回 0，最后打印 `OK 480 + 320 maps, 19683 boards, 1451001 single and 429268 double exposures`。复算入口没有写文件的分支。

## 大图

[traffic.py](traffic.py) 用两个整数的位集合表示东、南车。低位起按行优先编号，左上格 0。每个方向先一次求出所有空目的格，再同时移出和移入。开放后首次完整轮零移动为全停，余下轮数补零。混合环出现后不再消失，所以可在逐轮保存的盘面上二分找首轮。程序另对样例逐轮顺扫核对。

- [cuts.csv](cuts.csv) 的 480 张图里，未入组一图一行，入组一图三行。`n,seed,before,status` 是边长、种子、准备期撤牌后首次零移动轮（0 为到期未停）、资格。in 入组，moving 仍动，multiple 多环，pure 单向环。空白是未入组。length 为原环长，start 从环上最小格号顺指针零起计。arm 分 arc 连续、stride 等距、draw 乱序，removed_e 为删去的东车数。
- stop 为干预后首次零移动轮，0 为到期未停。moves 为末 96 轮总移动数。recovered 按登记阈值取 0 或 1。hit 为首次混合环出现轮，−1 为未出现。steps 为成环轮的移动数，size 为首次环长，shared 为与原环相同的格数。无环时后三项记 0。
- [designs.csv](designs.csv) 一图一行。前四列同上，a、b 是各道最大存量，cars 为总车数，lost 为最小删除数，u、v 是所选上限。full 指首 n 轮全速，slow 是首次失速轮，0 为未失速。stop 和 moves 同上。mirror 前缀为沿各自车道反射相位的对照。
- [phases.py](phases.py) 构造重排并执行独立逐格规则。[small.csv](small.csv) 记录 3×3 全盘枚举统计。vector 是逐行东车数接逐列南车数的向量。用每个实测全速向量逐项不超过当前向量作可达条件。pure_witness 按行读，0 空、1 东、2 南。

## 重复盘面与逐车诊断

[stress.py](stress.py) 在撤牌后记录完整东、南位集合。两次出现相同盘面之间，若没有损失步数，记 full，空盘也归此类。若非空且零移动记 stop，其余周期记 slow。有限窗未重复记 unknown。本次没有 unknown。位置周期不要求每车编号也已回到原位。

- [exhaustive.csv](exhaustive.csv) 按边长、原本会进入格 0 的方向、车数和一轮禁令结局分组。none 代表无人要进。count 为盘面数，max_pre、max_period 为组内撤牌后最长暂态与最长周期，两个最大值可以来自不同图。witness 为非全速结局的组内字典序首例。
- [probes.csv](probes.csv) 每布局每臂一行。max 满载，tight 紧排，even 均排。k 是每行东车数，也是每列南车数。E、S、none 只禁首轮的格 2、1、0。mirror 仅反射，无禁令。initial_loss 为首轮少走步数。其后从首轮结束算起，pre、period 为暂态和周期轮数，pre_loss、cycle_loss 分别为两段损失。镜像的首轮也单独计。
- [boundary.csv](boundary.csv) 仅含原本会进入格 0 的图。**分组 result、max_pre、max_period、witness 属于连续两轮禁令**，见证盘面编码同上。其余诊断量对应同组图在**一轮禁令**下的结果。predicted_loss、actual_loss 分别为预测和逐车实测合计损失。set_errors、repeat_errors、total_errors 依次为可达集不符、有车重复迟到、与位集合损失不符的图数。
- [boundary.py](boundary.py) 从初始格号追踪每辆车，逐半轮先收集再同时更新，跟到全速周期结束。[example.py](example.py) 用格规则生成同一反例的两条轨迹图。[verify.py](verify.py) 除重放外，还独立按相位子集计数。对每个东车候选相位集合，先计算各行任取无相邻子集的组合数，逐层扣除只用了真子集的情况，再乘剩余可用南车相位的逐列组合数，最后求和。
