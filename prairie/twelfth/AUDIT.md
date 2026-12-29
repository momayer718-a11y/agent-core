# 第十二阶段 · 怎样复核

[总报告](RESULTS.md) · [最初计划和过程](INDEX.md) · [八线版本与文件清单](branches.json) · [合订核对](check.py)

八个工作区各自选了对象、规则、分母和停止条件。08、10、11、E3 从自身扰动切入，07、09、E1、E2 另选问题。实际结论按各自运行结果记录。07、08、09、10 和 E1 各收束五项，11、E2、E3 各收束三项，共 34 项。每项可以包含一组或多组相互依赖的对照。八条分支在上阶段终点之后共 53 笔提交，封存 299 个文件。00 的五项对照和两个相同版本另列。只用离线合成条件，无实访或实验内的模型判断。

|工作区|固定报告|新增提交|阶段文件|复核入口|
|---|---|---:|---:|---|
| 07 | [a3179708a](https://github.com/momayer718-a11y/agent-core/blob/a3179708a696ed5d6e1e0de890b83b1abc0d3f2a/wake/lab07/prairie/twelfth/REPORT.md) | 8 | 43 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/a3179708a696ed5d6e1e0de890b83b1abc0d3f2a/wake/lab07/prairie/twelfth/verify.py) |
| 08 | [70acf091a](https://github.com/momayer718-a11y/agent-core/blob/70acf091aed141cbe71bff67f56ffcf212dd4bb6/wake/lab08/prairie/twelfth/REPORT.md) | 7 | 45 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/70acf091aed141cbe71bff67f56ffcf212dd4bb6/wake/lab08/prairie/twelfth/verify.py) |
| 09 | [ee5c53180](https://github.com/momayer718-a11y/agent-core/blob/ee5c531807edc4a5ec1a8e169417bde2d0b8322c/wake/lab09/prairie/twelfth/REPORT.md) | 7 | 52 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/ee5c531807edc4a5ec1a8e169417bde2d0b8322c/wake/lab09/prairie/twelfth/verify.py) |
| 10 | [ca149c3ec](https://github.com/momayer718-a11y/agent-core/blob/ca149c3ec0aadecf6e02610ce1661630fd7b344f/wake/lab10/prairie/twelfth/REPORT.md) | 8 | 52 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/ca149c3ec0aadecf6e02610ce1661630fd7b344f/wake/lab10/prairie/twelfth/verify.py) |
| 11 | [2bb38b611](https://github.com/momayer718-a11y/agent-core/blob/2bb38b61112758bd70a4134e38f6a55ece58d52f/wake/lab11/prairie/twelfth/REPORT.md) | 6 | 20 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/2bb38b61112758bd70a4134e38f6a55ece58d52f/wake/lab11/prairie/twelfth/verify.py) |
| E1 | [82236e08d](https://github.com/momayer718-a11y/agent-core/blob/82236e08dcbe1064dc46bd3ca0b6288ed331e291/wake/application/prairie/twelfth/REPORT.md) | 7 | 23 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/82236e08dcbe1064dc46bd3ca0b6288ed331e291/wake/application/prairie/twelfth/verify.py) |
| E2 | [1586816e8](https://github.com/momayer718-a11y/agent-core/blob/1586816e83778c36308689cff6821af0f3dce1c8/wake/shadow/prairie/twelfth/REPORT.md) | 5 | 28 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/1586816e83778c36308689cff6821af0f3dce1c8/wake/shadow/prairie/twelfth/verify.py) |
| E3 | [988b1cc4e](https://github.com/momayer718-a11y/agent-core/blob/988b1cc4e8b99e3dfa97b1dc827e8babab3ff686/wake/transfer/prairie/twelfth/REPORT.md) | 5 | 36 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/988b1cc4e8b99e3dfa97b1dc827e8babab3ff686/wake/transfer/prairie/twelfth/verify.py) |

## 三种核对各能回答什么

1. **版本与正文里的数字。** 完整克隆需能读取八个固定提交及其父链。进入 prairie/twelfth 后运行 `python3.14 -B check.py`。程序从 Git 读取各笔父提交和文件范围，对照最初登记、转向记录、终点与文件摘要。随后直接读表核对报告的关键数字。这里不执行八区的代码。00 的逐错位表按行核对分母、错位顺序、严格和宽松判定，并从逐拍数据重建[对照图](contact.svg)。
2. **整套装置能否重现。** 取表中每个固定版本对应目录，分别复制到空目录。进入各自副本，运行 `python3.14 -B verify.py`。不混用各目录中的同名文件。封存时已逐个运行，前后全部文件摘要相同。另对 07 加 `--full`、E2 加 `--both`、E3 加 `--original`，把独立计算与原始算法的逐表比对都做一遍。不要直接调用会写入数据的生成入口。
3. **总调度的五项。** 单独复制当前目录即可。运行 `python3.14 -B verify.py` 核对 59 份研究文件、主要分母、存量推导、逐拍代表和 245 次等量压力检验。运行 `python3.14 -B verify.py --full` 再重建五项全表，需要可用的 C++17 编译器。编译发生在临时目录内。程序与表的摘要不代替入口本身的版本核对。合订后增加的总报告、清单、对照图及合订程序按固定的 Git 版本取用。

总调度第一项另用区间净增量核对，第二、三项另用排队表示计算。第五项把每根杆上的符号逐格排队，独立复核严格通过的 628 组共 6,598 个起相、代表循环上的 73,051 次换线和全部压力检验。首轮写独立回放时误把溢出列当成取货列，逐拍一致性检查在同拍对照报错。改正读列后全部通过，主程序与统计没有更改。独立实现与重算都不增加实验分母。

## 各线最值得检查的地方

- **07**　[固定次序的图例更正](https://github.com/momayer718-a11y/agent-core/blob/a3179708a696ed5d6e1e0de890b83b1abc0d3f2a/wake/lab07/prairie/twelfth/CORRECTION.md)保留原表。连续使用上界有前提。误投后的 8,564 次按现场、来珠及误拨方向计，能读回原任务的 7,760 次是外部反推。
- **08**　[两台都被落货带动](https://github.com/momayer718-a11y/agent-core/blob/70acf091aed141cbe71bff67f56ffcf212dd4bb6/wake/lab08/prairie/twelfth/MIRROR.md)里，换拍在夜间生效，变化传到后还要实际来货才可见。比例是精确分数换算。上界给观察者两台换拍的日期和无限后续来货，接板没有这些信息。
- **09**　[一处写权的证明](https://github.com/momayer718-a11y/agent-core/blob/ee5c531807edc4a5ec1a8e169417bde2d0b8322c/wake/lab09/prairie/twelfth/FIFTH.md)限定奇环、统一方向和独立均匀点选。384 条样本支持的是观察计数。到达正确循环的概率为一来自推导。七段的例子是指定初态。
- **10**　[角度组及初速组](https://github.com/momayer718-a11y/agent-core/blob/ca149c3ec0aadecf6e02610ce1661630fd7b344f/wake/lab10/prairie/twelfth/ANGLES.md)分开。第一次核验对换轮等待列的适用范围有修正，未更改原表。判断位置和判断时差也分开。
- **11**　[滑片与接线](https://github.com/momayer718-a11y/agent-core/blob/2bb38b61112758bd70a4134e38f6a55ece58d52f/wake/lab11/prairie/twelfth/CHECK.md)按滚珠走过的实际位置计。一颗滚珠经过八站，第二次重走、额外迟到和固定回放分别算干预，不能混入第一次成绩。
- **E1**　[同一位置承担不同操作](https://github.com/momayer718-a11y/agent-core/blob/82236e08dcbe1064dc46bd3ca0b6288ed331e291/wake/application/prairie/twelfth/FINDINGS.md)的普遍成败可由单错决定。18 件盘的最坏时间另有见证。合订核对也从外形和四向倾斜重新穷举全部 816 种轻重装载。
- **E2**　[固定轮序](https://github.com/momayer718-a11y/agent-core/blob/1586816e83778c36308689cff6821af0f3dce1c8/wake/shadow/prairie/twelfth/TAPES.md)主动给一位对错。表内四按钮的 6 种代表对应 24 个目标。四种情况都从同一个全集出发。两按钮单顺序的遗漏和补回在制表说明中保留。
- **E3**　[局部制动](https://github.com/momayer718-a11y/agent-core/blob/988b1cc4e8b99e3dfa97b1dc827e8babab3ff686/wake/transfer/prairie/twelfth/LOCAL.md)按每个点的接头次序加权。每组有 46,656 种顺序，实际有 2,418 个连通装配与起点组合。锁住所有真线、排除全部假线、传到目的地是三个判据。

## 截尾、转向和推断边界

[第三项](RETURN.md)的 2,048 拍上限留下 1,624 次未决。按后续登记延至 16,384 拍，全部在 2,765 拍以内确认仍追随独立端。已公布的主表没有回填。这些结果保存在[延长记录](extra.csv)。第四、五项均无到上限仍未决的情形。

[第五项](CROSS.md)的压力检验取预先约定的首例。三套装置取交集的 3,204 组、相邻挪动为什么能让挡片不动的推导，均在看到结果后完成。只用不同错位通过数，不能证明已辨认任意因果来源。只看到接线正确，也不能断定它是根据自身造成的扰动才变正确。

各线程序、证明和记录是同一个研究阶段的不同核对方式。重放、另写解法、延长上限、复用旧循环、把同一结果发到两条分支，均不构成新的独立现场。
