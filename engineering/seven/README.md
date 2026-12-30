# 工程与环境研究 · 第七阶段

**第 28 件走弯，第 29 件走直，第 30 件又走弯。** 拆开读数才发现，中间那件的两只夹具都没受过压。过去的工作让前后两件需要绕路，环境不必给中间那件单独存一条命令。

[逐件读数和总结果](RESULTS.md) · [八区发现与反例](BRANCHES.md) · [本机 0.7.1](ENGINEERING.md) · [独立接手](HANDOFF.md) · [下一问](IDEAS.md)

## 先走一遍

在含本目录和 0.7.1 的 main 仓库根目录运行。用受信 POSIX 单机和 Python 3.14，无需安装第三方包。第一条看一张迟来的收条怎样改变现在的解释，第二条回看上期的时序对照，第三条读出夹具的压力和本件先例。

```sh
python3 -B -m corework precedent-demo
python3 -B -m corework contrast-demo
python3 -B engineering/seven/walk.py
```

[工程用法](https://github.com/momayer718-a11y/agent-core/blob/723a6f2adf4ec1893ee142f1bbb33d26b053d686/PRECEDENT.md)给出输入格式、开本、补件、旧截止以及按本件查询的完整命令。[工程回放](REPLAY.md)可以导出一份日程，核对第 3 件和第 16 件。所有工作为合成输入，仅供复核。

## 查证据

[事前目标](PLAN.md) → [先例的最短条件未过](FIRST.md) → [让两种实际收条都能起作用](SECOND.md) → [相同过去下的相反选择](THIRD.md) → [不用记录表的夹具](FOURTH.md) → [无关工作混入压力](FIFTH.md)。每项报告都能回到事前登记、冻结实现和留出结果。[无名槽位的旁题](anonymous/REPORT.md)单列。

以下从短到长。后两条需要有完整历史、含八条工作区分支及两个总分支对象的可信 Git 副本。程序不下载代码。最后一条会在临时目录中运行八区各自的复核程序，最多同时两区。完整重放耗时较长，分别执行即可。

```sh
python3 -B engineering/seven/verify.py
python3 -B engineering/seven/verify.py --full
python3 -B engineering/seven/verify.py --areas
```

[版本清单](inventory.json)列出八区起止点、每笔修订、逐文件摘要和两次工程发版前后的登记次序。[核验程序](check.py)比对完整历史与集成模块。main 和 research/agent-worlds 保存相同阶段材料，产品代码只在 main 更新。

任一总分支可以单独运行 `python3 -B engineering/seven/verify.py --study columns`，依次把末词换成 `both`、`limit`、`pressure` 或 `occupied`。第一项原脚本直接加 `--check` 会把内存元组和 JSON 数组的差异误报为失败。这里用原始输出逐字节比对，再用另一算法核算。[更正说明](REPLAY.md)保留这一限制。
