# 第五阶段 · 什么时候让一步，什么时候马上做

两边都只记得自己等过多久。在有些装置里，这足够让它们逐渐错开。可是配合得越顺，越难知道今天还有没有必要让。

[先看结论和反例](RESULTS.md) · [工程 0.5.1](https://github.com/momayer718-a11y/agent-core/blob/c67e2d595d2b52f6aad229205f945df4c01fdfa9/BALANCE.md) · [八个独立方向](HANDOFF.md) · [下一问](IDEAS.md) · [事前目标](PLAN.md)

## 十分钟内可以亲手核对的事

在本阶段的主线仓库根目录，用 Python 3.11 或更新版本。全部输入是合成的，命令只做本机诊断。

```sh
python3 -B -m corework balance-demo
python3 -B engineering/five/examples.py
```

第一条展示两边各省四拍的八件工作。留意凭据晚到的一件，以及两件变慢的长活。第二条把同一段过去放进两个当下，另看一次保温与一整天的账。让一步能使双方从 4、5 拍降至 2、1 拍，换一个甲看不见的条件，同样的动作会使双方从 1、2 拍升至 5、6 拍。

## 五步怎样走到这里

|步骤|先说好怎样才算|程序和小样固定|另取日程后的结果|
|---|---|---|---|
|一|[比较过去两种做法的均值](STUDY.md)|[两种装置](LOCK.md)|[等的次数有用，位置输给打乱](FIRST.md)|
|二|[让忙碌有机会持续](STREAK.md)|[交叉比较](READY.md)|[等待放在哪里开始重要](SECOND.md)|
|三|[只换眼前这一次](FORK.md)|[保留此前的配合](BRANCHES.md)|[照上次做反而常占优](THIRD.md)|
|四|[让两个副本各自走下去](RETURN.md)|[追到清空](HORIZON.md)|[当前的代价很少补回](FOURTH.md)|
|五|[独立到货，共享余温](WARMTH.md)|[去掉争抢](PLATE.md)|[确实帮了对方，自己付得更多](FIFTH.md)|

另一路从[普通单机排队](plain/PLAN.md)出发，[先穷举再证明边界](plain/REPORT.md)。[本机进程与接手](FIELD.md)和[工况错位与重新配对](PAIRING.md)记录工具遇到的实际问题。各处独立计数。

## 复算

```sh
python3 -B engineering/five/verify.py
python3 -B engineering/five/verify.py --full
```

第一条用主线源码即可。第二条用含本阶段各分支历史的完整 Git 副本，在受信 POSIX 环境保持断言开启。核验[版本与来源](check.py)、主线测试、五项研究及其独立实现、双进程、普通队列和错配重放。两条都不需要下载依赖。

另外执行 `python3.14 -B engineering/five/verify.py --areas`，按[清单](inventory.json)从本机 Git 对象提取八份独立目录，核对每个文件后各自运行复验，再次比对目录。需事先信任这些分支的程序。完整复算需时较长。研究分支保留本目录的相同内容，安装与整体验证请从主线执行。
