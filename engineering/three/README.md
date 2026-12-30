# Agent Core · 工程与环境研究第三阶段

[本阶段结果](RESULTS.md) · [0.3 使用说明](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/WARNING.md) · [一次真实离线接手](HANDOFF.md) · [上一阶段](../two/README.md)

## 先看一个例子

在主分支仓库根目录用 Python 3.11 或以上版本。只需标准库和受信的本机 POSIX 环境。第一条演示在请求出现前只暂停一项建议。第二条把 27 次真实记账的合成工作放慢看，解释为什么换一条交货线会推翻同一个预警。第三条运行快速核验。

```sh
python3 -B -m corework warning-demo
PYTHONPATH=. python3 -B engineering/three/example.py
python3 -B engineering/three/verify.py
```

独立虚拟环境里可用 `python3 -m pip install .` 安装，在其他目录运行 `core warning-demo`。查看 [0.3 分步说明](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/WARNING.md)了解如何建表、登记、补回执和核对。另附[只读查看器](LINKS.md)，使用本目录的 `drift.py`。实验性的对应调整只用于对照，未改变安装包。

## 证据顺序

|要核实的事|先登记的内容|结果和边界|
|---|---|---|
|怎样界定“第一次错误前”|[目标](PLAN.md) · [设计和分母](MATRIX.md) · [首次冻结](HOLDOUT.md)|[第一轮计数](counts.json) · [独立复核](pilot.json)|
|能否只在正常回升后解除|[首次失败与新预测](CONTROL.md) · [第二次冻结](NOTES.md)|[两台装置与反例](REPORT.md) · [完整计数](transfer.json)|
|旧摘要和迟到回执会不会骗过接手者|[接手前登记](RECEIVER.md)|[实际接手](HANDOFF.md) · [程序重放](intake.json)|
|已有命令会拒收什么文件|[七组条件](CHECKS.md)|[调用原命令](PILOT.md) · [逐组计数](matrix.json)|
|原本就有的警报应该给谁|[只重排报警位置](BINDING.md) · [锁定](PIVOT.md)|[同一记录、两种交货](LINKS.md) · [全部排列](bindings.json)|
|暂停后无回执、换接后不知归属|[两条带](silence/PLAN.md) · [四盏灯](rewire/PLAN.md)|[恢复条件](silence/REPORT.md) · [辨认换接](rewire/REPORT.md) · [下一问](IDEAS.md)|

## 完整离线复算

在含本阶段所有分支对象和历史的主线检出里执行。若只下载了文件快照，可运行上面的快速核验。完整复算还会运行包测试、独立研究程序、两个判断进程的时序对照，以及 1,368 次真实离线命令调用，需等待几分钟。

```sh
python3 -B engineering/three/verify.py --full
```

[复核入口](verify.py)逐项显示检查进度。测试和示例只在临时目录写合成输入。[八区清单](inventory.json)保留各分支的起点、提交序列、终点和所有文件摘要。[核查程序](check.py)只读取 Git 对象，核对八个模块、测试导入、原有账本及过往研究目录。为避免隐式执行其他分支的程序，八个工作区自己的复算另做。按清单逐一取终点的指定目录，在各自空白副本执行 `python3.14 -B verify.py`。不能把相同程序重复运行当作新增样本。

## 版本与修订

工程包固定在 [08bcc8c263a9](https://github.com/momayer718-a11y/agent-core/blob/08bcc8c263a94ce7703811bbbfcc82c54d2d1d68/pyproject.toml)。研究分支只保存同文材料和复算程序，运行时从上述主线读取工程包。[原冻结版](https://github.com/momayer718-a11y/agent-core/blob/75cf3ac09304f78bfaf95b9806f1cfc1cd269dc3/engineering/three/PIVOT.md)之后，核对程序把过短的变量名换成完整名称，输送带检查把局部匿名函数写成具名函数，文件比较包装程序明示自行处理退出状态，独立复核改用字典字面量。判据、装置、读数算法、抽取次序和分母均未变。
