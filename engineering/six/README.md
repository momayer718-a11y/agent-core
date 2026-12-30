# 工程与环境研究 · 第六阶段

**普通工作能替自己撞见一个机会。仅凭上次没有撞车，无法保证下一次也不必让路。**

[先看第九件和第十件](RESULTS.md) · [本机 0.6.1](https://github.com/momayer718-a11y/agent-core/blob/22761cafe2d77800cb8644750dbfa0c55df7f558/CONTRAST.md) · [八区结果与源码](BRANCHES.md) · [下一问](IDEAS.md)

## 本机试读

在包含本目录和 0.6.1 的 main 仓库根目录运行。用受信 POSIX 单机和 Python 3.14 标准库，无需安装软件包。研究分支只保留同一份材料，命令行实现只在主线。

```sh
python3 -B -m corework contrast-demo
python3 -B -m corework scope-demo
python3 -B engineering/six/walk.py
python3 -B engineering/six/verify.py
```

- 第一条区分当时能看见什么、什么时候做了不同选择、外面何时能证实。加 `--unheard` 让前件结果直到决定之后才被本方获悉。
- 第二条看上游省两拍、下游却多花三拍。需逐件核对已声明的各方和条件。没有输入的外部成本仍然不可见。
- [第三条](walk.py)取[第五项保留全表](fixture_hold.json)的第一个纯提前通过例，重建甲乙各 16 件。每条日程分别比较始终准备和允许复用。两侧主动等待都为零。把完成当作即时获知，审计同步收件。工时四拍，工装静置十拍，同拍乙优先。乙持续晚到和只晚一次的经历只比较差异，工具会拒绝跨日程合计。
- 回看第十件时，可在第三条后分别加 `--case temporary` 和 `--scope` 导出两个 JSON，用 `core contrast` 的 `--before 300 --focus A10` 及范围选项复核。其余输入名为 `stay`、`gone` 和 `twice`。运行 `--json` 可看四种情况。此处只重放已发表的数据。
- 第四条在新进程核对两种演示、接手、时间线、五组开发样本和旁题。停等规则与试验动作只存在于合成研究里，命令不自动调整现实工作。

## 完整复核

需要包含分支历史与[八区指定对象](inventory.json)的完整 Git 副本，勿用浅克隆或只含单分支的副本。先核对代码与来源，使用可信本机仓库，不要关闭 Python 断言。两条命令离线工作，分别使用临时目录和本机子进程。第二条会执行八个指定版本的独立核验入口。

```sh
python3 -B engineering/six/verify.py --full
python3 -B engineering/six/verify.py --areas
```

[总复核](verify.py)的 `--full` 包括两套产品测试、旧账、跨区重放、五组保留样本和另一套实现的重建。`--areas` 从 Git 对象逐区取出文件，逐文件核对，分开运行八份原始核验。两者都先用 [check.py](check.py) 查上阶段边界、登记顺序、产品版本、分区历史、模块和单测。单独运行后者不执行分区代码，在两条分支均可核对。已封存的材料应在本次发布的版本上复现。

## 查原记录

[分工与目标](PLAN.md) · [工程与范围验收](ENGINEERING.md) · [一次独立接手](HANDOFF.md) · [进程回放](processes.json) · [下游复核](cohort.json) · [旁题](silence/REPORT.md)

|按发生顺序|先写下要推翻什么|开发与冻结|保留结果|
|---|---|---|---|
|1|[提前与快返](EARLY.md)|[冻结一](FIRSTLOCK.md)|[一次误停](FIRST.md)|
|2|[短缺与长期错开](ABSENCE.md)|[冻结二](SECONDLOCK.md)|[同样的过去](SECOND.md)|
|3|[共用准备](WARM.md)|[冻结三及开发修正](THIRDLOCK.md)|[不再省时的早件](THIRD.md)|
|4|[上件用时](LOAD.md)|[冻结四](FOURTHLOCK.md)|[只留一格](FOURTH.md)|
|5|[工装静置](FIXTURE.md)|[冻结五](FIFTHLOCK.md)|[没有主动等待](FIFTH.md)|

[上阶段](../five/README.md)确认过让一步有时能帮到双方。本阶段只使用合成材料，保留未过门槛的实验和反例。阶段完成，未启用生产调度。
