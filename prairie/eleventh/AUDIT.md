# 第十一阶段 · 证据、顺序与复核

[总报告](RESULTS.md) · [起点和转向](INDEX.md) · [固定版本与文件摘要](branches.json) · [跨分支核对](check.py) · [总调度复算](verify.py)

下面是八条分线的 54 笔提交、325 个文件。总调度五项另计。两个总版本包含相同的公开研究内容，不能当成两次发现。全部材料来自合成程序、穷举、确定性轨迹或数学推导，没有实访。不同分支的计数不相加。

|工作区|结案版本与报告|提交数|文件数|只读复核|
|---|---|---:|---:|---|
| 07 | [e0b23fd33](https://github.com/momayer718-a11y/agent-core/blob/e0b23fd33ef5fae50912c16a0e0a2025a7b6b5a8/wake/lab07/prairie/eleventh/REPORT.md) | 7 | 52 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/e0b23fd33ef5fae50912c16a0e0a2025a7b6b5a8/wake/lab07/prairie/eleventh/verify.py) |
| 08 | [9cf933615](https://github.com/momayer718-a11y/agent-core/blob/9cf93361517204b4ddece7442e0e357fa58a1467/wake/lab08/prairie/eleventh/REPORT.md) | 7 | 47 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/9cf93361517204b4ddece7442e0e357fa58a1467/wake/lab08/prairie/eleventh/verify.py) |
| 09 | [123515555](https://github.com/momayer718-a11y/agent-core/blob/123515555ffa5f9edd2f015727f3d807894005a2/wake/lab09/prairie/eleventh/REPORT.md) | 7 | 42 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/123515555ffa5f9edd2f015727f3d807894005a2/wake/lab09/prairie/eleventh/verify.py) |
| 10 | [14062716e](https://github.com/momayer718-a11y/agent-core/blob/14062716e7aaef48c944b52997850a58020fa5ff/wake/lab10/prairie/eleventh/REPORT.md) | 7 | 53 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/14062716e7aaef48c944b52997850a58020fa5ff/wake/lab10/prairie/eleventh/verify.py) |
| 11 | [fe746999b](https://github.com/momayer718-a11y/agent-core/blob/fe746999bdb0df8f322013ea598179cde6d78ae0/wake/lab11/prairie/eleventh/REPORT.md) | 9 | 33 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/fe746999bdb0df8f322013ea598179cde6d78ae0/wake/lab11/prairie/eleventh/verify.py) |
| E1 | [6b7642cac](https://github.com/momayer718-a11y/agent-core/blob/6b7642cac957b5611aff4891b561d5c4ede03373/wake/application/prairie/eleventh/REPORT.md) | 7 | 31 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/6b7642cac957b5611aff4891b561d5c4ede03373/wake/application/prairie/eleventh/verify.py) |
| E2 | [ca01c9898](https://github.com/momayer718-a11y/agent-core/blob/ca01c9898c90817bd8f10ff770d5105b88bb24d0/wake/shadow/prairie/eleventh/REPORT.md) | 5 | 34 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/ca01c9898c90817bd8f10ff770d5105b88bb24d0/wake/shadow/prairie/eleventh/verify.py) |
| E3 | [d614abe07](https://github.com/momayer718-a11y/agent-core/blob/d614abe07b16c655e52776f11a78b775e65dbab4/wake/transfer/prairie/eleventh/REPORT.md) | 5 | 33 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/d614abe07b16c655e52776f11a78b775e65dbab4/wake/transfer/prairie/eleventh/verify.py) |

## 怎么核对

1. 在含八条分支对象及完整历史的 Git 仓库，进入 `prairie/eleventh` 后运行 `python3.14 -B check.py`。检查原点、单父提交顺序、目录范围、当时的登记文件、后续记录、结案链接、清单与文件摘要。直接从固定版本取表，复核摘要数字和关键对照。这个入口不运行分线程序。离线缺少相应对象时会报错。
2. 分别只取各区结案版本的本阶段目录，运行 `python3.14 -B verify.py`。总调度在分开的目录逐份这样做，并核对运行前后的文件集合和字节。再为 [07](https://github.com/momayer718-a11y/agent-core/blob/e0b23fd33ef5fae50912c16a0e0a2025a7b6b5a8/wake/lab07/prairie/eleventh/DATA.md) 加 `--full`，重建基础复核之外的 25 张表和两幅图。为 [E2](https://github.com/momayer718-a11y/agent-core/blob/ca01c9898c90817bd8f10ff770d5105b88bb24d0/wake/shadow/prairie/eleventh/CHECKS.md) 加 `--both`，用原算法和另写的算法复核 15 张表。
3. 另取本目录，运行 `python3.14 -B verify.py`。核对 61 项锁定文件、表内纵横合计、局部模型、抽取的拨杆现场、救路见证、交换、逐拍轨迹及图。加 `--full` 需有支持 C++17 的 `c++`，可重算五项。总调度做了全量复算。初版目录 63 件，后续仅扩展索引并增加总报告、复核说明、分支清单和跨分支核对程序。
4. 对副本分别删除数据、改写一次车辆交换、错开一次接触时间、篡改一项总数或关掉断言，复算入口都应拒绝。合订时另在副本中删去一条分支、一个登记链接、一项文件摘要，或改动一次交换、一个转向，逐项检查对应错误。所有人工改动只在核验副本上做。

两套实现用于查代码、分组和解读间的矛盾。它们共享题设，跨分支重读也使用相同的公开记录。不能据此宣称有独立实访或者实际部署。

## 总调度的五项

- [第一项](PLAN.md)的 22,892 行与[上一阶段原表](../tenth/route.csv)相同，事先限定了失约、恢复和不同循环。[逐段核对](PIVOT.md)只能说明这批事后选定的记录里存在哪些机制。
- [第二项](TRIAL.md)另取 131,072 对板、5,242,880 个开局。按接通前的过程选救路，保留未能复湿的事故、没有回拨机会的段、接通后干得更早的段。同场比较的分数只供外部统计，车不读分。旧、新两份候选分别用另写的[重放程序](replay.py)核过 35,677 段和 169,750 段。
- [第三项](RETURN.md)从远处拨杆换成每格只读脚下。四乘四的 3,933 段救路中有 46 段能持续互养，旧圈从未经过的新路为零。[第四项](TEST.md)扩大到五、六两种边长，预判落空。单次漏涂的先后次序给出一个限定在本规则中的不可能性。342 个开局在 8,192 拍内未确认初圈，单列未决。
- [第五项](CROSS.md)复用第四项起点，只延长故障持续的接触次数。先登记首选长度、层次和选例顺序，再作计算。没有把其余长度当成独立复现。[另一套实现](independent.cpp)重算 1,024 组后段结果和 3,598 条落空末圈仍有差异的定位。分组表的全体行包含固定 0 号的行，总计行包含四档，均只取一次。[112 次交换](switch.csv)全保留，[轨迹表](trace.csv)给出首例六种干预各 144 拍。末圈里甲始终湿而乙始终干的 32 段是事后切分。
- 总调度没有给车接通提示。人为设定的是镜板、涂膜和转向规则、故障与实验干预。只把持续运行时实际发生的转向、返回、续膜计为回流。

## 反例和修订

- [07](https://github.com/momayer718-a11y/agent-core/blob/e0b23fd33ef5fae50912c16a0e0a2025a7b6b5a8/wake/lab07/prairie/eleventh/PIVOT.md)首项曾因旧表分组引用和孤立节点求解中止，修正后按原范围重做。旧样本没有严格通过者，后来另设物料和起点。新装置的 236 对来自 102 个材料块，改位 80 对是其中能作那一项比较的部分。
- [08](https://github.com/momayer718-a11y/agent-core/blob/9cf93361517204b4ddece7442e0e357fa58a1467/wake/lab08/prairie/eleventh/PIVOT.md)首项有 9 份救回路段，要求再次调运并依赖这段时为零。第二笔推送曾短暂断连，在第二项实际计算前已按原文推送并回读。第三项补齐汇总所需导入后重跑。[第五项](https://github.com/momayer718-a11y/agent-core/blob/9cf93361517204b4ddece7442e0e357fa58a1467/wake/lab08/prairie/eleventh/NATURAL.md)对 153 类求平稳量，另按每档 3,124 个带站名的状态核算。按天、按重接、再给定同向请求的概率不可混用。
- [11 的修正](https://github.com/momayer718-a11y/agent-core/blob/fe746999bdb0df8f322013ea598179cde6d78ae0/wake/lab11/prairie/eleventh/CORRECTION.md)保留了第三项首遍误用下界的中止点，改正后从头算。[E1](https://github.com/momayer718-a11y/agent-core/blob/6b7642cac957b5611aff4891b561d5c4ede03373/wake/application/prairie/eleventh/OUTCOME.md)的 140 对来自已经选中的 326 对。接通时刻、产品去留与空盘回来的时刻分别检验。
- [09](https://github.com/momayer718-a11y/agent-core/blob/123515555ffa5f9edd2f015727f3d807894005a2/wake/lab09/prairie/eleventh/FIFTH.md)分别比较动作过程与请求结束后的状态。[10](https://github.com/momayer718-a11y/agent-core/blob/14062716e7aaef48c944b52997850a58020fa5ff/wake/lab10/prairie/eleventh/REPLAY.md)的时差界来自看过结果后的推导，固定动作与共用扰动分开。[E2](https://github.com/momayer718-a11y/agent-core/blob/ca01c9898c90817bd8f10ff770d5105b88bb24d0/wake/shadow/prairie/eleventh/REPORT.md)明确给对错反馈。[E3](https://github.com/momayer718-a11y/agent-core/blob/d614abe07b16c655e52776f11a78b775e65dbab4/wake/transfer/prairie/eleventh/REPORT.md)预设同拍，内部对齐与拆开后是否答对分开检验。这四条线保留各自的问题，未计作主问题的四次重复验证。
