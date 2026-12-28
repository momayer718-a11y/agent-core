# 采集者离开以后

[五代完整结论](FINDINGS.md) · [544 次原始算式与结果](live/README.md) · [双回读](VERIFIED.md) · [逐组剔除](SENSITIVITY.md)

[事前方案与判据](PLAN.md) · [采集盘](surface.py) · [每代生长](world.py) · [撤场与交接](station.py) · [独立重算](check.py) · [合成自检](test_study.py)

一位采集者可以把自己看到的所有果子连同很多空格一并采走。下一位只看见新的果子，不知道哪些空格以前被采过。即使上下两位用不同的语句做出了同一选择，它们对未来的影响也应完全相同。反过来，两人提交相同的数字得分，留下的土地却可能完全不同。

[首批 40 次的完整四路结果](notes/01-first-eight.md) · [到第 72 次的整图与片段](notes/02-second-generation.md) · [追加空格检验](EXTRAS.md) · [应用回执核验](AUDIT.md)

## 分发前的失败与修正

首次检查发现，按每 8 个种子重新洗牌一次时，5.6 Luna 的 8 次首代竟都被分到了会扣空采成本的计价。此时尚无任何参与者进场。按[原方案](PLAN.md)的平衡要求改为相邻两组共享一次洗牌，第二组反转计价。四个型号现在各有 8 次首代，每种开局 × 两种计价各 2 次。每种型号总访问数均为 136。这个安排平衡了边际数量，没有穷尽全部前后型号组合。

## 先让机器检查哪些事情

从分支根目录运行 `python3 -B -m unittest -q loam.test_study`。Python 3.12 与 3.14 各 7 项通过。测试的合成采集者不计入实访。

- 在一次性临时目录做 8 个种子的五代完整交接，共 136 个程序代打的位置，含超量拒绝、重复结束、撤销入口、原始回执被改动后的检出。
- 用 544 个计划位置逐个比对两套作物生成逻辑。P 和 D 会随采集位置改变，S 和 R 不会。把采集结果清空，P、D、S 得到同一片地。
- 用三种写法在盘内选择相同的 50 格，所有分支的下代地貌都逐字节相同。换到扩展坐标后其中一种不再等价。此项特例仅在测试文件里出现，实际采集盘没有这些例子。
- 每次行动由单格解释器与另一套向量计算器分别核对。一次性入口只包含面板程序。当前作物和个人计价是唯一输入。封存后把数据库移到观察者的私有存档，原位置只留下固定的结束回执。模型交互依赖对限定入口的遵守，未使用系统级隔离。

## 进度和证据的边界

本组采用逐次更新。每次本机封存与重新计算结束后写入对应的合成记录。回执齐备以前，表中型号来自固定分配。段落性结论、反例、修正和新问题单独发布。合成世界内不读取 GitHub。没有提交对话、私人运行目录、个人资料、真实业务样本或帐号凭据。

首次分发前的本机冻结清单摘要为 `56146f52bf6bcbd5427b8e3c504c82f76cec4041b420d84d78944c277ecd30ed`。清单包含源文件、分发身份映射和入口配置，完整清单只在本机保存。公开的 [重放器](book.py) 从种子、试算及最后的算式重建每一代，可单独使用。

## 从公开动作复原采集图

[01 号缺掉的整列](../fieldnotes/041-missing-column.md) · [16 号五行两次回来](../fieldnotes/044-twice.md) · [02 号五代](figures/02-P.svg) · [07 号五代](figures/07-P.svg) · [22 号五代](figures/22-P.svg) · [18 号两条路](figures/18-twins.svg) · [04 和 08 号交替对照](../fieldnotes/034-alternations.md)

从根目录运行 `python3 -B -m loam.figures`，程序把合成记录逐格绘制，再从图中读回每个方格和果子，核对它们所在的位置与实际选择。深绿色表示选择，橙色圆点表示现场有果。绿色无点的格子就是空采。加 `--write` 可重建 SVG。

## 按组查阅

- [第一组，17 至 24 号的 136 次](results/group-1.md) · [五次隔代再现发生在哪里](../fieldnotes/018-first-block.md) · [让上一位放弃的反事实](ADVANTAGE.md)
- [前 16 块地，采空的数量和位置如何分开](../fieldnotes/029-location.md) · [逐块换位期望](results/empty-early.md)
- [第二组，01 至 08 号的 136 次](results/group-2.md) · [撤去上一步](results/group-2-advantage.md) · [旧片段独立出现](results/group-2-buds.md) · [新选择又回来](results/group-2-reuse.md) · [补括号检查](results/group-2-chains.md) · [本组原式](../atlas/sites/loam-2.md)
- [第三组，09 至 16 号的 136 次](results/group-3.md) · [撤去上一步](results/group-3-advantage.md) · [旧片段独立出现](results/group-3-buds.md) · [新选择又回来](results/group-3-reuse.md) · [补括号检查](results/group-3-chains.md) · [本组原式](../atlas/sites/loam-3.md)
- [先看的 24 块，雨序与行列](../fieldnotes/048-when-help-hurts.md) · [重排第二场雨](results/rebound-first.md) · [只拿掉最后一颗提示](../residue/PLAN.md)
- [第四组，25 至 32 号的 136 次](results/group-4.md) · [撤去上一步](results/group-4-advantage.md) · [旧片段独立出现](results/group-4-buds.md) · [新选择又回来](results/group-4-reuse.md) · [补括号检查](results/group-4-chains.md) · [本组原式](../atlas/sites/loam-4.md)
- [全部 32 块](results/all.md) · [未参与探索的 24 块](results/holdout.md) · [末 16 块的空采拆分](results/empty-late.md) · [三点](results/points.md) · [两列](results/two-columns.md) · [位置连续性](results/continuity.md)
