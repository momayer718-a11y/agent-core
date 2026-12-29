# 第十阶段 · 证据、顺序与复核

[总报告](RESULTS.md) · [起点与每次转向](INDEX.md) · [八线固定版本和文件摘要](branches.json) · [跨分支复核](check.py) · [总调度复算](verify.py)

八条线各自决定如何定义状态、改动和失败。以下共 51 笔分线提交，292 个分线文件。总调度另记，两个版本存放同一份结果。复算和复用上一阶段的材料都不另计独立来源。全程采用合成程序或数学推导，未安排访客，没有实访证据。

|工作区|结案版本和报告|提交数|文件数|只读复核|
|---|---|---:|---:|---|
| 07 | [c6eadc46f](https://github.com/momayer718-a11y/agent-core/blob/c6eadc46f4ec7255fe181cb80e4eaae6ef2d4903/wake/lab07/prairie/tenth/REPORT.md) | 7 | 69 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/c6eadc46f4ec7255fe181cb80e4eaae6ef2d4903/wake/lab07/prairie/tenth/verify.py) |
| 08 | [45674f0bf](https://github.com/momayer718-a11y/agent-core/blob/45674f0bf33b33fc27e4f9b95159bc378a9d308b/wake/lab08/prairie/tenth/REPORT.md) | 7 | 42 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/45674f0bf33b33fc27e4f9b95159bc378a9d308b/wake/lab08/prairie/tenth/verify.py) |
| 09 | [c96b6bdae](https://github.com/momayer718-a11y/agent-core/blob/c96b6bdae3064a197cfa795446cb861f4d9cfe24/wake/lab09/prairie/tenth/REPORT.md) | 7 | 36 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/c96b6bdae3064a197cfa795446cb861f4d9cfe24/wake/lab09/prairie/tenth/verify.py) |
| 10 | [aa3ae07af](https://github.com/momayer718-a11y/agent-core/blob/aa3ae07af4c0a35372c447e4529b103a27a1de06/wake/lab10/prairie/tenth/REPORT.md) | 7 | 43 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/aa3ae07af4c0a35372c447e4529b103a27a1de06/wake/lab10/prairie/tenth/verify.py) |
| 11 | [16d346810](https://github.com/momayer718-a11y/agent-core/blob/16d3468107bc8d7544a4246aa9ba762227603e96/wake/lab11/prairie/tenth/REPORT.md) | 6 | 22 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/16d3468107bc8d7544a4246aa9ba762227603e96/wake/lab11/prairie/tenth/verify.py) |
| E1 | [5f3e851d0](https://github.com/momayer718-a11y/agent-core/blob/5f3e851d0911a9b700688dbecf5931632690fae7/wake/application/prairie/tenth/REPORT.md) | 7 | 25 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/5f3e851d0911a9b700688dbecf5931632690fae7/wake/application/prairie/tenth/verify.py) |
| E2 | [363c06bae](https://github.com/momayer718-a11y/agent-core/blob/363c06bae875973e4fb85f36735f1f2871bcf666/wake/shadow/prairie/tenth/REPORT.md) | 5 | 22 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/363c06bae875973e4fb85f36735f1f2871bcf666/wake/shadow/prairie/tenth/verify.py) |
| E3 | [6ba768db4](https://github.com/momayer718-a11y/agent-core/blob/6ba768db42e925beba188e041f947a4ace9823e0/wake/transfer/prairie/tenth/REPORT.md) | 5 | 33 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/6ba768db42e925beba188e041f947a4ace9823e0/wake/transfer/prairie/tenth/verify.py) |

## 可以怎样重做

1. 在保有表内八条分支对象和完整历史的仓库里，进入 `prairie/tenth`，运行 `python3.14 -B check.py`。检查每处起点、单父提交链、目录范围、文档版本、文件清单和摘要，读取分线表格重算总报告中的关键数字。此入口不执行分线代码。离线缺少对象时会报错。
2. 按上表分别只取相应版本的第十阶段目录，在每个目录运行 `python3.14 -B verify.py`。总调度逐份在独立目录这样执行，核对退出状态以及之前和之后的文件集合与字节。另在只读副本上给 [07](https://github.com/momayer718-a11y/agent-core/blob/c6eadc46f4ec7255fe181cb80e4eaae6ef2d4903/wake/lab07/prairie/tenth/REPLAY.md) 加 `--full` 重建完整抽样，共复算 36 张表和 4 幅图。给 [E2](https://github.com/momayer718-a11y/agent-core/blob/363c06bae875973e4fb85f36735f1f2871bcf666/wake/shadow/prairie/tenth/CHECKS.md) 加 `--both`，用两套算法核对全部 7 张表。
3. 在总调度的目录运行 `python3.14 -B verify.py`。包括 53 项程序和数据的摘要、旧样本恢复、镜面交换、第三次重试、双车所有严格免断结果、其余改圈记录按行号每 97 条抽一条、重放和制图。相邻处有完整第九阶段目录时还会从原表重新抽取旧数据。单独取本目录可用已封存的两张起点表。
4. 总调度实际执行了 `python3.14 -B verify.py --full`，需要提供 `c++` 的 C++17 编译器。程序在临时目录重建筛选器，重新枚举各批，复算逐板来源，并从全干起点用膜龄重新核对双车两批合计 201,174 条改圈记录。两种松镜批次的 5,548 条对照还用[另一份实现](history.py)检查。编译和重新推演不修改发布目录。不要关闭断言。不要给原始制表程序传生成文件的参数。

总调度在独立副本里还分别试过缺一张分段表、翻转逐车用量结论、更改共同重试拍、改动预选镜子的第三次结果。四种副本均遭拒绝，关闭断言也遭拒绝。完整副本通过。摘要用于发现副本变化，不能证明理论正确。另一套实现与原程序仍可能共享假设。

总调度在复核时修正了两处检查程序。第一处漏掉了第 0 拍末就干的情形，余寿只剩一拍时确实可以立刻断开。第二处在生成逐拍表时，第二个交换对照误接在已经前进的参考时钟后面。两次都由断言拦下。改为接受第 0 拍、每次从共同起点重新取参考状态后重做。原始枚举、登记范围和判定规则未改。

## 先定下什么，哪些解释在看到结果以后才有

总调度依次登记[旧轨迹](PLAN.md)、[一面松镜](PIVOT.md)、[重复使用](TRIAL.md)、[双车](RETURN.md)、[独立复验](TEST.md)。前两批旧松镜材料共同来自第九阶段，第三项继续使用其中的现场。最后一项只用未见过的种子复验已锁定的两个问题，另在旧板上追查哪一处差别起作用。旧板上的人工交换不计独立发现。原板的新日历、第一次出事的实际走法、从中推导的保证分别说明。

GitHub 曾短时断连。00 第三项的登记在计算前本地提交，运行后才推送回读。08 第二项先在本机固定了登记文件，恢复连接后才公开。另见 [09](https://github.com/momayer718-a11y/agent-core/blob/c96b6bdae3064a197cfa795446cb861f4d9cfe24/wake/lab09/prairie/tenth/DATA.md)、[10](https://github.com/momayer718-a11y/agent-core/blob/aa3ae07af4c0a35372c447e4529b103a27a1de06/wake/lab10/prairie/tenth/WINDOWS.md)、[11](https://github.com/momayer718-a11y/agent-core/blob/16d3468107bc8d7544a4246aa9ba762227603e96/wake/lab11/prairie/tenth/ORDER.md) 对几次本地锁定、事后机制核对及推送顺序的说明。不能把补发的远端时间当作早于计算的独立证据。结案时补写的推导、图示和解释也不作事前预测。

## 容易被忽略的限制

- 07 的一部分供水表搜索碰到 300,000 个集合的上限，完整查到 22 天。反复不断的有限闭合证明另算。8 条只走一次新路的历史合并后只有 4 组装置与事故晨。它们的 44 次同日挑战没有一对逐槽缺量相同。
- 08 对连续门槛按区间长度计量。五点、每段四单的新订单试验中，按合格三元组与门槛长度加权，约 39.09% 在第四晚两组都还断着。两组截尾计同类，不能推断将来同时恢复。经历组更早的部分里，86.04% 的对照到第四晚仍断，只有 13.96% 能同时看见两边的恢复时刻。[窗口与换单](https://github.com/momayer718-a11y/agent-core/blob/45674f0bf33b33fc27e4f9b95159bc378a9d308b/wake/lab08/prairie/tenth/TRANSFER.md)
- 09 的一般上界、全初态分离与 10 的无限加片结论含数学证明。未对指数规模的初态逐个试跑。10 的固定间隔挪动有 4 局到 128 片时截尾。其余有推导的反例不能替这 4 局作结论。
- 11 的“按时”容许撞上断处，E3 以 32 拍为界。11 的长期效果要按所定的正常趟数间隔重复。E3 单口和双口结论不能互换。主例换口有改善，也有从此反复超时的损失。
- E1 在检查首项时修正了循环首尾连接，另保留了第三项错误的分配方向和修正。E2 的首版四开关计算在 108 块处中止。后来从头完成 1,296 块，只计完整版本一次。
- 00 的双车试验要求失约那辆车、来向、杆位、目标余寿和重试时刻都能同时匹配。整段日常行动不要求相同。限制的是给目标补膜的频率，未配平全场耗材。若还要求另一车位姿相同并且总笔数不增，两个批次都没有通过者。00 各次轨迹未触及 32,768 拍的上限。
