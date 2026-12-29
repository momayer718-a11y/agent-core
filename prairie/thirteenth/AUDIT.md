# 第十三阶段 · 怎样复核一次承载造成的影响

[总报告](RESULTS.md) · [按时间查看原始登记与转向](INDEX.md) · [八个终点的文件清单](branches.json) · [总调度五项程序](README.md)

下表固定八个工作区的独立版本，合计 52 笔提交，结案目录共 353 个文件。总调度的研究和两份内容相同的总报告另列。所有现场都是合成程序，无实访。模型没有给装置选路。各项中反复使用同一个初态的情形很多，复核次数也不计入实验分母。

|工作区|结案报告|提交数|终点文件数|分线复核|
|---|---|---:|---:|---|
| 07 | [fc516d465](https://github.com/momayer718-a11y/agent-core/blob/fc516d465549078b2090a06032b4d8aff8239667/wake/lab07/prairie/thirteenth/REPORT.md) | 7 | 61 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/fc516d465549078b2090a06032b4d8aff8239667/wake/lab07/prairie/thirteenth/verify.py) |
| 08 | [832125fd2](https://github.com/momayer718-a11y/agent-core/blob/832125fd25e2e5c98e109dacc6971c97ec1d93ef/wake/lab08/prairie/thirteenth/REPORT.md) | 7 | 52 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/832125fd25e2e5c98e109dacc6971c97ec1d93ef/wake/lab08/prairie/thirteenth/verify.py) |
| 09 | [b140331f1](https://github.com/momayer718-a11y/agent-core/blob/b140331f19f502865dc6bbb710a8a860f909352c/wake/lab09/prairie/thirteenth/REPORT.md) | 7 | 52 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/b140331f19f502865dc6bbb710a8a860f909352c/wake/lab09/prairie/thirteenth/verify.py) |
| 10 | [19d1a9227](https://github.com/momayer718-a11y/agent-core/blob/19d1a9227551de7e3bebec68aa14d739b4ab6f11/wake/lab10/prairie/thirteenth/REPORT.md) | 7 | 65 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/19d1a9227551de7e3bebec68aa14d739b4ab6f11/wake/lab10/prairie/thirteenth/verify.py) |
| 11 | [b983cfddd](https://github.com/momayer718-a11y/agent-core/blob/b983cfddd5a318fefcf486aea80227d5e90974ed/wake/lab11/prairie/thirteenth/REPORT.md) | 7 | 23 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/b983cfddd5a318fefcf486aea80227d5e90974ed/wake/lab11/prairie/thirteenth/verify.py) |
| E1 | [2649d7d75](https://github.com/momayer718-a11y/agent-core/blob/2649d7d7546dcf3de53f04ea9eeec66ba16690a6/wake/application/prairie/thirteenth/REPORT.md) | 7 | 25 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/2649d7d7546dcf3de53f04ea9eeec66ba16690a6/wake/application/prairie/thirteenth/verify.py) |
| E2 | [5d4db9afc](https://github.com/momayer718-a11y/agent-core/blob/5d4db9afc43ef90eaf240c4a5753f6aacacdbd8e/wake/shadow/prairie/thirteenth/REPORT.md) | 5 | 40 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/5d4db9afc43ef90eaf240c4a5753f6aacacdbd8e/wake/shadow/prairie/thirteenth/verify.py) |
| E3 | [c9bb18c73](https://github.com/momayer718-a11y/agent-core/blob/c9bb18c73ad6daa6f5f5e373427100d8a4bbbd0f/wake/transfer/prairie/thirteenth/REPORT.md) | 5 | 35 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/c9bb18c73ad6daa6f5f5e373427100d8a4bbbd0f/wake/transfer/prairie/thirteenth/verify.py) |

## 三个入口

1. **从报告查到原表。** 在能读取八条分支历史的完整克隆中，进入 `prairie/thirteenth`，运行 `python3.14 -B check.py`。它核对各区起点、父链、变更范围、最初登记、转向记录、报告链接、文件摘要和目录内的引用，再从固定版本直接读表重算正文的关键数字。包括重放 09 的四点例，用导板位图数 E1 的剩余接头，从 E3 五支去向表查提前量，核对九轮入列顺序、全部六对轨迹与两个空表，按逐拍表生成[六轮图](contact.svg)。这一步不运行分线程序。
2. **分别复算八区。** 按表中所列提交，从 [branches.json](branches.json) 的 dir 字段取得对应目录。只把该目录的文件复制到空目录，在副本内运行 `python3.14 -B verify.py`。每区单独运行。00 在运行前后比较全部文件的 SHA-256，逐区核对首笔和第二笔登记。各区的完整重建方法与证明以各自报告为准。
3. **复算总调度。** 只复制本目录。运行 `python3.14 -B verify.py`，核对 60 份研究文件、主要分母、两套逐拍经过、[九轮图](wheels.svg)、入列后的反算和公差区间。加 `--full` 会重建五项研究的全部表格与图目录数据，需要可调用的 C++17 编译器 `c++`。编译和中间表都在临时目录里。请保留 Python 断言。入口自身和合订后增加的文件以发布版本为准。

实际复核还在干净副本中运行了 07、08、E1 的 `--full`，E2 的 `--both`，E3 的 `--original`，以及 11 的 `crossing`、`shelves`、`pressure`、`twins` 四个单项。10 和 09 的默认入口包含全表重建。08 以含默认核验的完整入口一次完成，另核对全部 24 张表和 3 幅图。

## 为什么六次送对仍有两张空表

1. [前段](TEST.md)出现满足更严格条件的八轮例子，是看过结果后才留意到的。随后才登记预留九轮图上的判定，排除已运行的图，包括恰好跨越前后段的那张图。
2. 每个[新起点](fresh.csv)配 48 档统一余量。先在独立动力情形下生成[全部入列记录](eligible.csv)，保留每个位置所有符合的候选对。主程序按逐拍运动筛选。复核程序从最迟两次越限的先后重建入列记录，核对 602,544 个布置。之后在相同的入列行序下查[所有去向](outcomes.csv)。候选对用于事后计分，运行时装置仍保留全部候选。
3. 六例有[永久等待证明和连续公差界](CROSS.md)。对照无后续送盘可证明到无限时刻，带载与对照的每根断线都必须满足登记的公差。六例的第一项都成立，第二项都没通过。因此[两项都过的例子](held_cases.csv)和[对应逐拍表](held_ticks.csv)都只留表头。另记[全部名义命中的经过](motion.csv)，避免只给读者一个事后挑的例子。

### 用初始状态另证六个对照为什么能一直等

前面的证明直接从第 128 拍的速度差估算剩余运动，部分对照还要再走六拍。合订时另用初态和图复核同一件事。以下推导在研究结束后完成，未改变入列条件、原证书或去向判定。

令 L 为九轮传力图的拉普拉斯矩阵，P 为 I − L/9。起步轮半速，其余全速，平均速度 m 为 17/18。解方程 Ly = 9(v₀ − m)，任选一轮把 y 固定为零。独立供力时，装置自己的速度只受 P 作用。将从第零拍到第 t−1 拍的速度相加，中间项相消，位置向量就等于

    x(t) = t m + y − Pᵗ y

其中 t m 表示各轮相同的位移。用有理数消元求 y，逐拍核对六份对照中九只轮的位置，并从位移重建每一根未断线。第 128 拍令 z = P¹²⁸y。P 的每一行都在取非负加权平均，再走任意拍，z 的极差都不会变大。于是 i、k 今后的距离至多是

    |yᵢ − yₖ| + max(z) − min(z)

六个对照里，每根仍起作用的线都满足这个上界不超过自身余量。以后不会再断线，也就不会再有下一盘。[核验程序](check.py)中的 check_control 独立于原力学程序。初次接线核对时误用了上一段循环最后一个例子的余量，逐拍检查在第 4 拍拦下。改为逐例读取余量后，六份记录逐拍相符。未改动实验表。

## 失误、反例与适用范围

- 11 首遍因缓存长度不足在 14 格时中止。保留[最初八行与修正原因](https://github.com/momayer718-a11y/agent-core/blob/b983cfddd5a318fefcf486aea80227d5e90974ed/wake/lab11/prairie/thirteenth/CORRECTION.md)，修后从头跑。另写的核验程序修复了一个变量名错误。[E1 的第三项](https://github.com/momayer718-a11y/agent-core/blob/2649d7d7546dcf3de53f04ea9eeec66ba16690a6/wake/application/prairie/thirteenth/LIMIT.md)复核曾漏算车号平移。修正未改变原表结果。
- [07 的轮换](https://github.com/momayer718-a11y/agent-core/blob/fc516d465549078b2090a06032b4d8aff8239667/wake/lab07/prairie/thirteenth/WEAR.md)里，未平移的 88 条成功轨迹去重为 33 组材料、门限和成品。包括平移对照后才是 40 组。夹具清零针对这 40 组。不能把 40 当成原先独立出现的 40 种初盘。
- [08 的回路](https://github.com/momayer718-a11y/agent-core/blob/832125fd25e2e5c98e109dacc6971c97ec1d93ef/wake/lab08/prairie/thirteenth/DATES.md)先查固定行程下轮末是否能反复重现，5,760 份中有 4,672 份只是同环异日。换日期后仍独有旧出口的有 192 份，假记录 832 份的分母是两倍。116 轮表是事后构造的存在性证据，不能拿来估计自然遗忘要多久。
- [E2 的合成移动](https://github.com/momayer718-a11y/agent-core/blob/5d4db9afc43ef90eaf240c4a5753f6aacacdbd8e/wake/shadow/prairie/thirteenth/REPORT.md)共有 52,992 条。49,922 条在限内确认，另有 140 条看齐按钮但尚未确认，2,930 条没有看齐。按时停止的两组均保留。[E3](https://github.com/momayer718-a11y/agent-core/blob/c9bb18c73ad6daa6f5f5e373427100d8a4bbbd0f/wake/transfer/prairie/thirteenth/CHECKS.md)的 2,880 组装置、3,408 个首批事件、444 个严格命中、156 个不计蓄水位置的来源分别统计。
- 复算只验证给定装置、输入和规则。独立程序仍然属于同一次研究，没有外部复现。09 的一般结论依赖[数学证明](https://github.com/momayer718-a11y/agent-core/blob/b140331f19f502865dc6bbb710a8a860f909352c/wake/lab09/prairie/thirteenth/THIRD.md)，程序能核对有限的表与界，不能替代证明。

## 入口本身也要能拒绝坏数据

在临时副本移除入列表、翻转送盘结论、改动一次时间、改动未送出数，或关闭断言，五种情况总调度复核入口都拒绝。还原后通过。合订复核另外试去掉一条分支、破坏登记链接、删去一个文件摘要、改动一次去向、错移一行时间，五种都被拦下。原件未参与修改。
