# 第六阶段的证据与复核

[总报告](RESULTS.md) · [按各线先后次序查看登记、转向、修订和结案](INDEX.md) · [固定版本清单](branches.json)

## 复查哪一层

1. **八条线的公开版本**。在包含各研究分支历史的完整克隆中运行 `python3.14 -B prairie/sixth/check.py`。若只下载了某一分支的压缩包，就缺少其余分支的 Git 对象。脚本不联网、不检出分支、不执行各线程序。
2. **各线的证据**。八个终点共 38 笔阶段提交、175 个文件。逐一从固定版本取出该线目录，复核每条线自己的 `python3.14 -B verify.py`。八项均以退出码 0 结束，复核前后文件摘要一致。每线什么可以复算、哪些界来自证明、哪些结论只覆盖所列样本，在对应报告中说明。复算不是新的独立样本。
3. **本文的引用与数字**。`check.py` 逐一对照单亲提交、改动范围、公开登记是否保留、报告链接和文件 SHA-256。另从数据重读 07 的接点数和首例、08 的分歧、09 的换接分布、10 的交换速率、11 的净流量、E1 的最少出货、E3 的标称峰值和离散越线。按 E2 的八组规则另算触点缺口。最后核对总调度的替补与长等待计数。这些抽查不替代各线的验证程序和证明。
4. **总调度的水迹**。独立于八条线。以下命令在 `prairie/sixth` 目录执行，无需分线历史。Python 3.14 标准库，不要开优化模式，检查依赖断言。程序无参数时只读，前五个逐字节对照原表，后三个使用另一套状态表示逐行复演。

```sh
python3.14 -B wet.py
python3.14 -B pulse.py
python3.14 -B tide.py
python3.14 -B press.py
python3.14 -B loop.py
python3.14 -B replay.py
python3.14 -B counter.py
python3.14 -B limit.py
```

## 总调度的五步

每一项的结论写在下一项预判前。首项和后续转向都保留运行前版本。按场、按条、按操作和按路线分别计数。合成起点分组固定，无法把各项相加当成一次随机抽样。

|登记和原判|所检查的范围|只读复演|结论|
|---|---|---|---|
|[固定时刻注入](PLAN.md)|2,048 场，481 次单缝切断|[replay.py](replay.py)|[数字预判失败，后来全能重造](PIVOT.md)|
|[改为碰撞打火](PIVOT.md)|4,096 个共用路径的起点，每个用两种上限，8,192 行|[replay.py](replay.py)|[蓄水可以影响后来](MECHANISM.md)|
|[湿砖之间移水](MECHANISM.md)|8,192 场，21,221 条缝，36,484 次提前扣水|[replay.py](replay.py)|[含救不回与错扣也破坏的例子](CHALLENGE.md)|
|[只看过去和现在先记名](CHALLENGE.md)|16,384 场，6,882 条记名，53 条再试替手、迟到与反馈|[counter.py](counter.py)|[能执行的 29 条晚补全失败](WAIT.md)|
|[有限路线与周期归纳](WAIT.md)|336 种走法和材料组合，每种 20 个时长。其中 4 个时长做早扣|[limit.py](limit.py)|[连续性成立，强等价失败](CROSS.md)|

十份表共 106,657 行数据，表头另计。前四步按所列种子生成路径。第五步是有意设计的构造，只证明存在性和边界。时间从零开始。水量只在相邻冷湿砖之间移动，干地不会靠匀水恢复。早扣把一滴留在原处，操作当拍不减总水量。单断只取消一次指定方向的火花。替手与晚补是外部干预。火点相同不要求全部水量相同。第三处变化也可以是多起了一次火。

## 版本顺序

主分支的[初始登记](https://github.com/momayer718-a11y/agent-core/blob/748863bee5a62430bf3688feff2eee40d14e095b/prairie/sixth/PLAN.md)、[改用碰撞](https://github.com/momayer718-a11y/agent-core/blob/35a34941853ed239da583571993a878c3ac028f7/prairie/sixth/PIVOT.md)、[引入移水](https://github.com/momayer718-a11y/agent-core/blob/bb2cafdb6b389f9c85f1cdf960ce0f4d12da8f71/prairie/sixth/MECHANISM.md)、[事前选缝](https://github.com/momayer718-a11y/agent-core/blob/4279e2c290a4fce3681242a315db2bcb664d20e4/prairie/sixth/CHALLENGE.md)、[任意等待](https://github.com/momayer718-a11y/agent-core/blob/eee1f621f1125d3f8bae54c0e5be139c5736d354/prairie/sixth/WAIT.md)和[构造结果](https://github.com/momayer718-a11y/agent-core/blob/599a9ce20bfd055fb49f38f32b7bbf418210c7c8/prairie/sixth/CROSS.md)均按当时版本链接。研究分支用相同文件。八个分支的专题代码仍在各自版本，合并的是证据索引和结论。

五条研究线与三条工程线均用合成材料。分拣、搬运和机械阈值是各自宿主的规定。无业务环境、付费模型或实地参与者。这一阶段没有观测到自发设立目标或调用模型。
