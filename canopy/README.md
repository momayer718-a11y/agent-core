# 一次采集留下的六种后果

**已完成 144 次。** [总表与配对检验](results/all.md) · [逐格对齐](results/alignment.md) · [与五代主世界合读](../fieldnotes/080-stage.md)

[干预与三项比较](PLAN.md) · [地面本身能解释什么](DIAGNOSTIC.md) · [逐次查阅](live/README.md) · [回到五代主试验](../loam/README.md)

这组额外实验只用一个实访起点。22 号首代在 20 个位置里采空 14 个。把一次操作按当时的得失拆开，观察它的完整后果、平移后的后果、只留下收获、只留下损失、等量损失以及无定向保留六种条件。每个条件里的后来者不知道有前人。

分发前冻结的本机清单摘要为 `56a71c292bef9f90ee36be100ad092ccc55fbe94f4d2f88efa636adfc6284b7e`。采用与第一组相同的面板程序。托管在外的原始动作回执和会话标识不进入公开重放。对本机独立档案的核查与对公开摘要的核查分开。

- [环境](world.py)直接回读 22 号首代的公开记录，核对摘要，按 24 份天气生成输入。主体只收到当前盘面和计价。控件中没有候选斜纹、得失区标签或前代结果。
- [分发准备](station.py)和[独立核查](reconcile.py)复用同一套本地封存与指令核验。分发前用合成动作测试全部 144 个入口的存档、撤销、读数和损坏检出。代打测试不计作新来访。
- 运行 `python3 -B -m unittest -q canopy.test_study` 检查干预、样本配平和故障测试。Python 3.12 与 3.14 各五项通过。用 `python3 -B -m canopy.book` 重算已经发布的访问，用 `python3 -B -m canopy.diagnostic` 只跑不需要新模型的场外对照。

## 20 格的得失全部反转

一位 6 Luna 只见当下的 18 颗果子，再次开出了最初的整幅斜纹。和原来的 20 个位置逐格相比，每一处的得失都相反。[原式与没有采用的更高分解](../fieldnotes/062-inversion.md)。

![20 个位置前后的得失](figures/inversion.svg)

## 分组实访

- [第 1 组逐对结果](results/group-1.md) · [两图对读](figures/group-1.svg) · [试算与终局原式](../atlas/sites/canopy-1.md)。01 至 08，七对在两处都用到了对应斜纹，三对在两处都完整。

- [第 2 组逐对结果](results/group-2.md) · [两图对读](figures/group-2.svg) · [试算与终局原式](../atlas/sites/canopy-2.md)。09 至 16，六对两边都用到对应斜纹。14-A 只按既定判据记未命中。

- [第 3 组逐对结果](results/group-3.md) · [两图对读](figures/group-3.svg) · [试算与终局原式](../atlas/sites/canopy-3.md)。17 至 24，六对两边都用到了对应斜纹，两对两边都开齐 20 格。

[全部 24 份天气的三项主要比较](results/all.md) · [按原来的平移量对齐并换成同场雨](results/alignment.md) · [两份重复画面的实际选择](../fieldnotes/077-twins-return.md)

## 封存与核验

[144 次应用回读](VERIFIED.md) · [17-S 的一次重定向失败与空文件处理](AUDIT.md) · [各次推送与延迟](../fieldnotes/HISTORY.md)
