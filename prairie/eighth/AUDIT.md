# 第八阶段的复核办法

[总报告](RESULTS.md) · [登记与转向](INDEX.md) · [八条线的逐文件摘要](branches.json)

## 最短的读法

- [10 号逐拍表](https://github.com/momayer718-a11y/agent-core/blob/b8307ed87bb78ee8aa5ba4e994f17f7c4e557676/wake/lab10/prairie/eighth/examples.csv)取十格环的 loss 和 free_C 两份。第 3、5 拍分别遇到 C、D。到第 7 拍，只有一份还能再遇到 C。第 8 拍看 a 是否耗尽。
- [00 的现场](pulse.csv)从第 18 拍读到第 38 拍。signal 为 1 时，看杆查哪一条边，source 是哪辆车的膜，lightcoat 又涂了哪一条边。[分叉表](visit.csv)取寿命 16、种子 353280、重车 14、轻车 128 的一行。
- [07 的读数表](https://github.com/momayer718-a11y/agent-core/blob/82da7308cd68be2de8b75f57e6fc582ebf89c41c/wake/lab07/prairie/eighth/sensors.tsv)里，比较 bit 和 lag。两档现况重现了原路，直接抄昨天的读数都会断。知道相位的重播和未知相位的一张共用表是另外两种要求。

## 八个独立目录

从完整仓库的当前目录运行 `python3.14 -B check.py`。它只读取 Git 对象和表格，不执行其他分支的代码。需要保留下面八个提交及其父链，单分支浅副本可能缺这些对象。它检查每条线的起止版本、单父链、先后顺序、历史记录、路径、摘要和中间记录链接，另算每条线的至少一个具体结果。两份总报告共用同一组证据。

|工作区|固定版本与报告|本阶段提交|文件|本线独立入口|
|---|---|---:|---:|---|
| 07 | [82da7308c](https://github.com/momayer718-a11y/agent-core/blob/82da7308cd68be2de8b75f57e6fc582ebf89c41c/wake/lab07/prairie/eighth/REPORT.md) | 7 | 32 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/82da7308cd68be2de8b75f57e6fc582ebf89c41c/wake/lab07/prairie/eighth/verify.py) |
| 08 | [9992beb9f](https://github.com/momayer718-a11y/agent-core/blob/9992beb9fc65c6fb380413d93b8385d1801687c7/wake/lab08/prairie/eighth/REPORT.md) | 7 | 28 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/9992beb9fc65c6fb380413d93b8385d1801687c7/wake/lab08/prairie/eighth/verify.py) |
| 09 | [bd20e4558](https://github.com/momayer718-a11y/agent-core/blob/bd20e455871761aaaeffda5b929e68e785ebf5a8/wake/lab09/prairie/eighth/REPORT.md) | 7 | 38 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/bd20e455871761aaaeffda5b929e68e785ebf5a8/wake/lab09/prairie/eighth/verify.py) |
| 10 | [b8307ed87](https://github.com/momayer718-a11y/agent-core/blob/b8307ed87bb78ee8aa5ba4e994f17f7c4e557676/wake/lab10/prairie/eighth/REPORT.md) | 7 | 31 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/b8307ed87bb78ee8aa5ba4e994f17f7c4e557676/wake/lab10/prairie/eighth/verify.py) |
| 11 | [f60604087](https://github.com/momayer718-a11y/agent-core/blob/f60604087d057ec9ff4721554436a59cf72e730f/wake/lab11/prairie/eighth/REPORT.md) | 5 | 22 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/f60604087d057ec9ff4721554436a59cf72e730f/wake/lab11/prairie/eighth/verify.py) |
| E1 | [9368e1e2a](https://github.com/momayer718-a11y/agent-core/blob/9368e1e2ad4414e3b858d393c7e5752d9c66d10c/wake/application/prairie/eighth/REPORT.md) | 7 | 24 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/9368e1e2ad4414e3b858d393c7e5752d9c66d10c/wake/application/prairie/eighth/verify.py) |
| E2 | [27b5fca7d](https://github.com/momayer718-a11y/agent-core/blob/27b5fca7dd93db907acdb293b890e8f917a70f4a/wake/shadow/prairie/eighth/REPORT.md) | 5 | 16 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/27b5fca7dd93db907acdb293b890e8f917a70f4a/wake/shadow/prairie/eighth/verify.py) |
| E3 | [32becb875](https://github.com/momayer718-a11y/agent-core/blob/32becb875be6d74a552bb123a9683c89fdf4dbfe/wake/transfer/prairie/eighth/REPORT.md) | 5 | 24 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/32becb875be6d74a552bb123a9683c89fdf4dbfe/wake/transfer/prairie/eighth/verify.py) |

共 50 笔、215 个文件，00 另计。各线从自己的七阶段末版线性追加。总复核另外从各自终点逐个取出本阶段文件，在单独的空目录用 Python 3.14 运行 `python3.14 -B verify.py`，前后逐文件比对。07 的默认入口复核重放和证明，重新遍历其全部大搜索另有可选的 `--full`。复算同一套模型不能算一次新的独立发现。

## 00 的五项

整个目录可单独复制。以下命令都在本目录运行，不联网。Python 3.14 只用标准库，保留断言。默认核对全部新旧板对的干地初遇及干预、放宽表、单膜枚举的权重与代表、最早相遇的各组实板和轨迹图。

```sh
python3.14 -B verify.py
```

若有 C++17 编译器，再用 `python3.14 -B verify.py --cpp`。它在临时目录编译两份独立实现，重做第二项的分枝计数和第五项最早相遇的反向拼接、逐板走车。若要把原始 Python 枚举器也全部重放，追加 `--full`，单膜那一项耗时最长。单独运行各生成程序且不传参数时，比对已有文件。

|项|开跑前的问题|生成|另一种复核|结果|
|---|---|---|---|---|
|1|[放回旧的失败](PLAN.md)|[镜面](world.py) · [五份分叉](first.py)|[从拨动倒推初态](proof.py)|[旧板](PIVOT.md)|
|2|[人为摆好的相遇](PIVOT.md)|[逐步分枝](bare.py)|[每次从开头走](fast.cpp)|[不完整枚举](TRIAL.md)|
|3|[能否排除原圈避端](TRIAL.md)|[返回表](gate.py)|[逐张逐拍](replay.py)|[十六拍限制](RELAY.md)|
|4|[只改寿命](RELAY.md)|[拼镜面](relay.py)|[按拍检查](truth.py)|[二十拍实板](RETURN.md)|
|5|[两车全干出发](RETURN.md)|[最早相遇](bridge.py) · [自由相遇](twins.py)|[反向拼板](mirror.cpp) · [从轻车起查](withdraw.py)|[旧膜的作用](CROSS.md)|

第二项先得到 C++ 分类，较慢的 Python 枚举在后续核验时完成。两份实现的 303 行分类一致。[分头汇总](bare.csv)、[权重](field.csv)、[活跃分组](clean.csv)、[代表](maps.csv)与先发布的[原计数](panel.csv)相符。97,636,328,830 个分枝预算内未判清的开局仍记未决。第三项只排除了其中原圈避端的一种联合性质。

第五项最初逐叶重建各条路，耗时较长，在写出结果前停下。同一张表下重复的逐格检查改按行程表分组，仍枚举每个合法部分赋值。首次汇总时提前释放了列表，改读已经存下的叶数后重算。全部 470 张候选的分枝次序、预算与入组条件未变。另一份实现从终点倒走，逐个展开成功类内的每个自由位组合，实走全部 27,053,976 份。逐拍说明表初版在撤车后一拍仍显示了已离场的车号，发布前修正，原样轨迹与分类计数未变。

- [分组表](twins.csv)中 early 是第 2 拍初遇，apart 是原圈不共格。kept 指目标不干，uses 再要求成熟期还拨车，strong 再要求三种初始干预分别致断，every 再要求成熟期每次目标拨车的三种干预分别致断。unknown 是截尾。
- [逐局表](visit.csv)列出全部 uses 及未决。miss、mute、dry 依次为漏首次、只停后续、只禁轻车补目标。one、stop、ban 为成熟时逐次单漏、停拨、禁补的最小首断拍。0 表示不断，−1 为未决，−2 为不适用。ring 按寿命内的板对、目标、去相位的完整循环分组，同板同目标允许有不同循环。
- [最早相遇分组](bridge.csv)中的 maps 是放宽表数。实板数见 strong 与 every。[正拼](team.csv)与[反拼](mirror.csv)中的 leaves 是镜面部分赋值数。[代表](trace.csv)的 weight 只给该行第一个部分赋值的补法数，absolute 给还原到杆从 0 起步的轻车板，heavy 对应全零镜面的重车初态。next 与 length 按六位字符串读取。
- [回看](track.py)与[核对](chain.py)只描述已登记的原样轨迹。[归属表](track.csv)的 inherited 只计初遇之后、轻车还没重涂的非目标旧膜拨动车的次数。H 表示重车，L 表示轻车，HL 为两份残留仍有效。pattern 每段依次是循环内时刻、拨动车的边、车新涂的边，边号按目标为零平移，v 表示竖走。它们属于事后描述。
