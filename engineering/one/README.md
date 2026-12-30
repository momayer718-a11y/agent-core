# Agent Core · 工程化第一阶段

**[使用本机命令行](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/WORKSPACE.md)**　[阶段结果和限制](RESULTS.md) · [事前计划](PLAN.md) · [环境对照](ENVIRONMENT.md) · [版本与文件清单](inventory.json)

当处理一批工作的人离开，下一位要能看到计划中从未提交的部分、收件方已经核对的部分，以及不应重发的部分。主线交付一份可安装的 Python 包。研究分支保留登记、研究结论和复核清单。各区独立实现的八个模块逐字节进入主线，原单机账本接口不变。

切到主分支，在仓库根目录运行一次临时演示。

```sh
python3 -B -m corework demo
```

## 从模块回到独立证据

|工作区与报告|工程模块|提交|文件|独立材料|
|---|---|---:|---:|---|
|07 · [跨进程接手与祖先阻塞](https://github.com/momayer718-a11y/agent-core/blob/51f660c1919487cc681b5e8dd5c589bc1eecf6b8/wake/lab07/engineering/one/REPORT.md)|[continuity.py](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/corework/continuity.py)|4|7|[登记](https://github.com/momayer718-a11y/agent-core/blob/51f660c1919487cc681b5e8dd5c589bc1eecf6b8/wake/lab07/engineering/one/PLAN.md) · [复核](https://github.com/momayer718-a11y/agent-core/blob/51f660c1919487cc681b5e8dd5c589bc1eecf6b8/wake/lab07/engineering/one/verify.py)|
|08 · [改变一个依据会影响谁](https://github.com/momayer718-a11y/agent-core/blob/44e387e3616effbb12fcea88509aa1065ce252f2/wake/lab08/engineering/one/REPORT.md)|[impact.py](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/corework/impact.py)|5|24|[登记](https://github.com/momayer718-a11y/agent-core/blob/44e387e3616effbb12fcea88509aa1065ce252f2/wake/lab08/engineering/one/PLAN.md) · [复核](https://github.com/momayer718-a11y/agent-core/blob/44e387e3616effbb12fcea88509aa1065ce252f2/wake/lab08/engineering/one/verify.py)|
|09 · [撤销后怎样判断旧授权](https://github.com/momayer718-a11y/agent-core/blob/6ade33f5316224339e3e0cf025859e8359334355/wake/lab09/engineering/one/REPORT.md)|[authority.py](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/corework/authority.py)|5|24|[登记](https://github.com/momayer718-a11y/agent-core/blob/6ade33f5316224339e3e0cf025859e8359334355/wake/lab09/engineering/one/PLAN.md) · [复核](https://github.com/momayer718-a11y/agent-core/blob/6ade33f5316224339e3e0cf025859e8359334355/wake/lab09/engineering/one/verify.py)|
|10 · [排队、延迟与隐性依赖](https://github.com/momayer718-a11y/agent-core/blob/e9525b336b79327d65a0ec6879f19ef7528d9a2b/wake/lab10/engineering/one/REPORT.md)|[signals.py](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/corework/signals.py)|4|20|[登记](https://github.com/momayer718-a11y/agent-core/blob/e9525b336b79327d65a0ec6879f19ef7528d9a2b/wake/lab10/engineering/one/PLAN.md) · [复核](https://github.com/momayer718-a11y/agent-core/blob/e9525b336b79327d65a0ec6879f19ef7528d9a2b/wake/lab10/engineering/one/verify.py)|
|11 · [中文终端交接](https://github.com/momayer718-a11y/agent-core/blob/7e314df4f03f0e64f62a62e12a8dca93a98cc8c4/wake/lab11/engineering/one/REPORT.md)|[presentation.py](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/corework/presentation.py)|4|11|[登记](https://github.com/momayer718-a11y/agent-core/blob/7e314df4f03f0e64f62a62e12a8dca93a98cc8c4/wake/lab11/engineering/one/PLAN.md) · [复核](https://github.com/momayer718-a11y/agent-core/blob/7e314df4f03f0e64f62a62e12a8dca93a98cc8c4/wake/lab11/engineering/one/verify.py)|
|E1 · [单机日志与重复请求](https://github.com/momayer718-a11y/agent-core/blob/4ef74cac1111ea6c1c8197da579472645c41261c/wake/application/engineering/one/REPORT.md)|[journal.py](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/corework/journal.py)|5|9|[登记](https://github.com/momayer718-a11y/agent-core/blob/4ef74cac1111ea6c1c8197da579472645c41261c/wake/application/engineering/one/PLAN.md) · [复核](https://github.com/momayer718-a11y/agent-core/blob/4ef74cac1111ea6c1c8197da579472645c41261c/wake/application/engineering/one/verify.py)|
|E2 · [收件核验与证据覆盖](https://github.com/momayer718-a11y/agent-core/blob/0734535b86e8be156a5e9db861d61b1221f85076/wake/shadow/engineering/one/REPORT.md)|[reconcile.py](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/corework/reconcile.py)|4|11|[登记](https://github.com/momayer718-a11y/agent-core/blob/0734535b86e8be156a5e9db861d61b1221f85076/wake/shadow/engineering/one/PLAN.md) · [复核](https://github.com/momayer718-a11y/agent-core/blob/0734535b86e8be156a5e9db861d61b1221f85076/wake/shadow/engineering/one/verify.py)|
|E3 · [能力版本与带状态接手](https://github.com/momayer718-a11y/agent-core/blob/7e1983b75fed1d4877f82b0c8c931dc467144cef/wake/transfer/engineering/one/REPORT.md)|[catalog.py](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/corework/catalog.py)|6|39|[登记](https://github.com/momayer718-a11y/agent-core/blob/7e1983b75fed1d4877f82b0c8c931dc467144cef/wake/transfer/engineering/one/PLAN.md) · [复核](https://github.com/momayer718-a11y/agent-core/blob/7e1983b75fed1d4877f82b0c8c931dc467144cef/wake/transfer/engineering/one/verify.py)|

共 37 笔分线提交、145 份终点文件。分线各自的验收和研究以报告为准。首笔均只登记计划。总调度的工程、测试及结果另列。

## 复核顺序

1. 使用包含八条研究分支历史及主分支工程版本的完整 Git 仓库。在本目录所在的仓库根目录运行 `python3 -B engineering/one/check.py`。该程序只读 Git 对象，检查登记顺序、分线范围、终点清单、八个模块的集成副本和原账本。不会执行分线代码。浅克隆或丢失历史对象时需先补齐历史。
2. 如需复算某条线，从清单中该线的 head 取出 folder 对应的整个目录。复制到独立的空目录，进入副本，按对应报告运行 `python3.14 -B verify.py`。保留断言。各自的统计单位不同，不相加。
3. [主分支工程版本](https://github.com/momayer718-a11y/agent-core/blob/89aafb26a58963494be49e262ee71a70b8b46d54/WORKSPACE.md)可另运行 `python3 -B engineering/one/dogfood.py --check` 和 `python3 -B engineering/one/study.py --check`，分别核对上一阶段八区历史回放和输入依赖的有限枚举。

只处理本地合成材料或已经公开的工程成果。没有连接生产系统、真实订单或外部模型。
