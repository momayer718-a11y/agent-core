# Agent Core · 工程与环境研究第四阶段

[结论和八区原始研究](RESULTS.md) · [本机 0.4.2 使用说明](https://github.com/momayer718-a11y/agent-core/blob/11e8be900ee7ab081436bb6e3c07c57238d4ed28/TRACE.md) · [上一阶段](../three/README.md) · [新的问题](IDEAS.md)

两边同时在干活，外面只拿一份。一次排队改变了后续返还。能否在第一次失约的工作出现前认清真实交货方？如果要挪动一份临时余量，谁会因而得益，谁会多等？

## 先试两个例子

使用主分支的本阶段版本，在仓库根目录运行。需要 Python 3.11 或以上和受信的本机 POSIX 环境，运行只用标准库。研究分支保留本目录相同的资料，工程包只在主线。第一条演示从证据未齐到固定来源被推翻。第二条只让领用者在出口多等两拍。第三条重放接手、进程和开发样本。

```sh
python3 -B -m corework trace-demo
python3 -B engineering/four/scope.py --demo
python3 -B engineering/four/verify.py
```

在独立环境安装当前主线后，可以用 `core trace` 核对一份材料，或用 `core audit-trace` 回看交班。`--max-lag` 允许返还表晚亮，`--exit-lag` 允许货交给搬运者后再等一段时间才到外面。两处都指定时，联合结果见 `exit_check`。所有判断只供复核，不自动执行。

## 顺序与证据

|问题|先登记，后冻结|结果与复核|
|---|---|---|
|一次日常占道能指向谁|[两个目标](PLAN.md) · [主设计](STUDY.md) · [冻结](LOCK.md)|[第一组](HOLDOUT.md) · [计数](counts.json) · [独立逐拍程序](control.py)|
|如果返还表本身也排队|[第二问](CONTROL.md) · [实现冻结](NOTES.md)|[两端等待](REPORT.md) · [第二组](transfer.json)|
|线索会不会改变下一次工作|[余量与代价](MATRIX.md) · [实现冻结](SPARE.md)|[实际分配](ACTION.md) · [第三组](matrix.json) · [独立复核](review.py)|
|两处等待都不确定|[工程修订](EXIT.md)|[完整组合](SCOPE.md) · [所有上限](scope.json)|
|换人能不能查明旧判断|[接手登记](RECEIVER.md)|[独立接手](HANDOFF.md) · [中断和并发](intake.json)|
|真实进程的次序能说明多少|[管道试用](PILOT.md)|[结果](CHECKS.md) · [冻结次序](pilot.json)|
|没有外部角色，或没有备用容量|[六格](boundary/PLAN.md) · [单槽](stagger/PLAN.md)|[局部方向](boundary/REPORT.md) · [双方少等](stagger/REPORT.md)|

## 从完整 Git 历史复算

只在受信的完整副本运行，保留八个研究分支的 Git 对象。使用本阶段报告对应的主分支提交，避免把不同版本的包混在一起。下面的命令核对[八区清单](inventory.json)、每笔提交的范围、已有研究和产品源码，运行两组产品测试，复现三组主检验、独立计算、两项旁题和等待组合。耗时比快速核验长。不会联网，不会改分支，不取生产材料。

```sh
python3 -B engineering/four/verify.py --full
```

若还要跑每区自己的全部试验，可在上述环境用 Python 3.14 执行 `python3 -B engineering/four/verify.py --areas`。这一项依次把八个指定版本各自送入全新的临时目录，逐文件校验后运行各自的 `verify.py`，完成后再核内容。两条分支都能单独执行 `python3 -B engineering/four/check.py` 检查版本对应关系。

管道试用的复现读取原来导出的顺序。要在另一台受信的本机取得新的顺序，可另行运行 [pilot.py](pilot.py) 的 `--capture` 并保存标准输出，再用 `--replay` 传入该文件。请单独保留新材料。调度次序可能变化，不要把重跑视为对冻结样本的覆盖。
