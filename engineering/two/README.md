# Agent Core · 工程与环境研究第二阶段

[成果与边界](RESULTS.md) · [工程使用说明](https://github.com/momayer718-a11y/agent-core/blob/ec0f7118a4fb55a014a30da8089830377d7e182e/RECOVERY.md) · [学习与预测](https://github.com/momayer718-a11y/agent-core/blob/ec0f7118a4fb55a014a30da8089830377d7e182e/LEARNING.md) · [上一阶段](../one/README.md)

## 直接试用

切到主分支，在仓库根目录使用 Python 3.11 及以上版本。运行时只用标准库。以下命令在独立临时副本中模拟收件证据丢失、补回以及按原票据复核。

```sh
python3 -B -m corework demo --sealed
```

在独立虚拟环境执行 `python3 -m pip install .` 后，可在别的目录直接使用 `core --root DIR recover`。详情见[完整交接示例](https://github.com/momayer718-a11y/agent-core/blob/ec0f7118a4fb55a014a30da8089830377d7e182e/WORKSPACE.md)。支持受信的本机 POSIX 工作区，不部署外部服务。

## 有哪些可查的原始依据

|要核对的结论|事先记录|观察和限制|
|---|---|---|
|缺页时能否局部继续工作|[双线计划](PLAN.md) · [组合矩阵](MATRIX.md)|[进程退出](pilot.json) · [组合结果](matrix.json)|
|看见过期快照会不会误判|[交接判据](RECEIVER.md)|[一次独立接手](HANDOFF.md) · [程序回放](intake.json)|
|旧经验能否在不同次序下工作|[留出登记](HOLDOUT.md) · [开发计数](https://github.com/momayer718-a11y/agent-core/blob/ec0f7118a4fb55a014a30da8089830377d7e182e/engineering/two/dev.json)|[全部留出](counts.json) · [解释与下一项登记](LEARN.md)|
|换设备和漏记后能否继续计算|[后续对照](LEARN.md) · [删减规则](IDEAS.md)|[完整计数](transfer.json) · [同史异答反例](REPORT.md)|
|选哪些历史、失准后怎么办|[选列计划](forget/PLAN.md) · [换挡计划](drift/PLAN.md)|[删减](forget/REPORT.md) · [停用或重学](drift/REPORT.md)|

[八线清单](inventory.json)记录各分支起点、终点、顺序、目录和文件摘要。主线工程版固定在 [ec0f7118a4fb](https://github.com/momayer718-a11y/agent-core/blob/ec0f7118a4fb55a014a30da8089830377d7e182e/pyproject.toml)。研究分支保留阶段资料和独立检查，工程代码从主分支运行。

## 离线复算

在完整主分支检出中运行。前九条只需主线文件。最后三条需要版本清单所列的 Git 历史对象，单独下载仓库快照或只拉最新一层的检出不足以做这部分核对。

```sh
python3 -B -m unittest discover -s tests -t . -q
python3 -B -m unittest test_agent_core -q
python3 -B engineering/two/study.py --dev --check
python3 -B engineering/two/study.py --held --check
python3 -B engineering/two/transfer.py --check
python3 -B engineering/two/control.py
python3 -B engineering/two/forget/verify.py
python3 -B engineering/two/drift/verify.py
python3 -B engineering/two/probe.py --check
python3 -B engineering/two/check.py
python3 -B engineering/two/pilot.py --check
python3 -B engineering/two/intake.py --check
```

`probe.py` 用本机临时文件即可执行。另三个 Git 核查脚本分别检查历史文件与合入内容、冷启动与进程退出、过期快照交接。[核验程序](check.py)只读 Git 对象，不执行分支文件。逐区复算时，用每个分支固定终点的指定子目录，在空白副本中单独执行 `python3.14 -B verify.py`。每区报告列出了规则与例外。
