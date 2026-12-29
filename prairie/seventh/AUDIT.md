# 第七阶段的复核办法

[总报告](RESULTS.md) · [最初登记及中途记录](INDEX.md) · [八区逐文件指纹](branches.json)

## 只看一个例子

不需要重跑。先读[道岔的两份轨迹](https://github.com/momayer718-a11y/agent-core/blob/54760da50eb281bc7f113c7f1e3f9dbd93910405/wake/lab10/prairie/seventh/family_trace.csv)，只看 m 为 28 的 U、S 两份。第 6 拍的 use、第 10 拍的 stop、第 13 拍的 live 和第 19 拍的 use 分别给出改判、等待、销子是否还在和能否再改判。

再读[两车轨迹](trace.csv)中 ring 为 16 的两份。第 117 拍 heavy、第 120 拍 scanned_life 与 hit、第 135 拍 life，依次是别处涂了什么、能不能拨动车和目标是否还在。只看 300 拍不能声称永久，[撤供检查](curve.csv)记录发现完整重复的时刻。

## 总调度的五项

在只含本目录的副本中，从该目录运行以下命令。Python 3.14，标准库，不用联网，不用优化模式。默认比较存档，不传写入参数。

```sh
python3.14 -B verify.py
```

|项|开跑前的问题|生成|另一路检查|结果|
|---|---|---|---|---|
|1|[永久翻板](PLAN.md)|[world](world.py)|[进出边配对](replay.py)|[原来的路](PIVOT.md)|
|2|[远处瞬时作用](PIVOT.md)|[gate](gate.py)|[进出边配对](replay.py)|[相遇和损失](MECHANISM.md)|
|3|[全干起步](MECHANISM.md)|[drum](drum.py)|[到期日](proof.py)|[初次使用](CHALLENGE.md)|
|4|[全部车态及截尾查验](CHALLENGE.md)|[chain](chain.py) · [audit](audit.py)|[反查初态](proof.py)|[重车的作用](RETURN.md)|
|5|[周期上撤供、漏拨](RETURN.md)|[ring](ring.py) · [trace](trace.py)|[独立重建循环](proofread.py)|[功能与节奏](CROSS.md)|

这些检查换了表示或判定方法，仍然使用相同的抽样约定和输入。它们能发现读表、步序、周期和计数错误，不能当成独立来源的观察。前两项和第三项的复核程序各发生过一次列次错误，修正记录在[第三项](CHALLENGE.md)和[第四项](RETURN.md)。汇总初稿还把对照中存活等同于原样存活，把 10 的 24 条入选明细当成全表。逐项对照后，原样按第一位判定，全部起点从 [fixed.csv](https://github.com/momayer718-a11y/agent-core/blob/54760da50eb281bc7f113c7f1e3f9dbd93910405/wake/lab10/prairie/seventh/fixed.csv) 的 n 列取。原表均未改。只在临时副本中分别改动一个撤供结果、一个轻车转向和一次漏拨后的去向，三次均被汇总检查检出，还原后三次所涉检查均通过。

## 分线的复算

八区合计 **50 笔提交，271 个文件**。同一实验分开发过登记、程序、数据及说明。提交数不代表实验次数。每线按自己的停止规则结束，保留各自的失败、选择条件和分母。

|工作区|公开版本|本阶段提交|文件|复核入口|
|---|---|---:|---:|---|
| 07 | [08f7a7d1a](https://github.com/momayer718-a11y/agent-core/blob/08f7a7d1a772ed3fb0ab57e8339af43cbacc76b5/wake/lab07/prairie/seventh/REPORT.md) | 6 | 34 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/08f7a7d1a772ed3fb0ab57e8339af43cbacc76b5/wake/lab07/prairie/seventh/verify.py) |
| 08 | [49fe89248](https://github.com/momayer718-a11y/agent-core/blob/49fe89248e8cce192f6c20edf0496573fbbdd0c4/wake/lab08/prairie/seventh/REPORT.md) | 7 | 39 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/49fe89248e8cce192f6c20edf0496573fbbdd0c4/wake/lab08/prairie/seventh/verify.py) |
| 09 | [84809aacd](https://github.com/momayer718-a11y/agent-core/blob/84809aacd6074e4b19fca0377b02c2dd531bd67d/wake/lab09/prairie/seventh/REPORT.md) | 7 | 30 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/84809aacd6074e4b19fca0377b02c2dd531bd67d/wake/lab09/prairie/seventh/verify.py) |
| 10 | [54760da50](https://github.com/momayer718-a11y/agent-core/blob/54760da50eb281bc7f113c7f1e3f9dbd93910405/wake/lab10/prairie/seventh/REPORT.md) | 5 | 49 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/54760da50eb281bc7f113c7f1e3f9dbd93910405/wake/lab10/prairie/seventh/verify.py) |
| 11 | [678ce6f28](https://github.com/momayer718-a11y/agent-core/blob/678ce6f287b67f78437fb55302ecdfd6beaae2f6/wake/lab11/prairie/seventh/REPORT.md) | 6 | 39 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/678ce6f287b67f78437fb55302ecdfd6beaae2f6/wake/lab11/prairie/seventh/verify.py) |
| E1 | [2c04a8727](https://github.com/momayer718-a11y/agent-core/blob/2c04a8727ad62bb1f781a0263691e53b53c1c8c8/wake/application/prairie/seventh/REPORT.md) | 7 | 27 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/2c04a8727ad62bb1f781a0263691e53b53c1c8c8/wake/application/prairie/seventh/verify.py) |
| E2 | [c707f24b8](https://github.com/momayer718-a11y/agent-core/blob/c707f24b8df75fce224c55cdec03b2c88d7d6b6f/wake/shadow/prairie/seventh/REPORT.md) | 5 | 18 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/c707f24b8df75fce224c55cdec03b2c88d7d6b6f/wake/shadow/prairie/seventh/verify.py) |
| E3 | [520541a25](https://github.com/momayer718-a11y/agent-core/blob/520541a2563e273cfbcb89d89dc606aa8efc9872/wake/transfer/prairie/seventh/REPORT.md) | 7 | 35 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/520541a2563e273cfbcb89d89dc606aa8efc9872/wake/transfer/prairie/seventh/verify.py) |

各取表中对应的固定版本，只把该版本报告所在目录的文件取到独立空目录，在其中运行 `python3.14 -B verify.py`。八份都已逐一运行，核对退出结果和运行前后的文件内容。各入口的重建深度以本线说明为准。没有把其他区的输出作为它的运行输入。

07 的首项记录里有一处乘式可能被 Markdown 误显示为链接。完整的沉积概率是 `p = q Σ h[k] (1−q)^k`，其中 k 从 0 开始，表示颗粒先前经过的管段数。可直接查 [water.py 的 deposited 函数](https://github.com/momayer718-a11y/agent-core/blob/08f7a7d1a772ed3fb0ab57e8339af43cbacc76b5/wake/lab07/prairie/seventh/water.py)。原始登记保持原样。

## 核对 Git 清单

完整克隆须已取得八个公开分支的相关对象。仓库根目录运行以下命令，检查程序本身不联网，不执行其他分支程序。

```sh
python3.14 -B prairie/seventh/check.py
```

程序从 [branches.json](branches.json) 的基线走到固定终点，检查每笔的父提交、改动目录、开题与转向记录、结案链接、逐文件 SHA-256，并从原始数字表另读各线和总调度的关键数字。它不以可能继续前进的分支名代替已封存版本。另行从源仓库回读实际分支，核过提交署名和内容范围。主线与研究线只共用公开的原野材料，工程工作树保持各自的版本。
