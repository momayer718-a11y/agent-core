# 八份独立登记与首次回读

[总预判](https://github.com/momayer718-a11y/agent-core/blob/cd459262b112de88d78aba86514200f0d90a12f1/wake/second/README.md) · [第二轮入口](README.md)

第一次逐线核对已发布的方案。以下进度固定在本次快照，保留中途失败，不能据此判断最终到访。这轮共计划五线 84 席，E3 另 32 席。两项程序验收分开，读点、重放、同一底图的多次比较都不增加独立来源数。

| 方向 | 初次登记 | 比较单位 | 首次汇总取样 |
|---|---|---|---|
| 07 | [016da0b3](https://github.com/momayer718-a11y/agent-core/blob/016da0b3a50b32734e3ef2d101f32abd968ef171/wake/lab07/second/PLAN.md) | 4 图 × 5 席。比较 K 与 M 是否落在相反两侧，中心单列。 | [016da0b3](https://github.com/momayer718-a11y/agent-core/blob/016da0b3a50b32734e3ef2d101f32abd968ef171/wake/lab07/second/README.md) |
| 08 | [f673b20a](https://github.com/momayer718-a11y/agent-core/blob/f673b20ac069da96429d364025dcab59a88ee77c/wake/lab08/second/PLAN.md) | 2 图 × 8 席。每因素 8 对，比较变向对数，另看有符号差。 | [f673b20a](https://github.com/momayer718-a11y/agent-core/blob/f673b20ac069da96429d364025dcab59a88ee77c/wake/lab08/second/README.md) |
| 09 | [82941b91](https://github.com/momayer718-a11y/agent-core/blob/82941b917eaf85fbee7ae032930c71d50b5866b9/wake/lab09/second/PLAN.md) | 4 个起点 × 2 组 × 2 席。另有 64 个留出输入。改接单项的 2,048 个判断单列简单局部、传播及查表。 | [f3abd2d1](https://github.com/momayer718-a11y/agent-core/blob/f3abd2d1f7829ce877071a25a48ceba4bf7a1230/wake/lab09/second/README.md) |
| 10 | [2f282f82](https://github.com/momayer718-a11y/agent-core/blob/2f282f8246243e35b8047144abc2930b0cac695d/wake/lab10/second/PLAN.md) | 2 来源 × 2 臂 × 4 代。首拍前映射不可辨，另查慢层能否改变实际读数。 | [6c675fd7](https://github.com/momayer718-a11y/agent-core/blob/6c675fd77c9141354aae4472cd1e2f98faf98e4b/wake/lab10/second/README.md) |
| 11 | [89bdb2a7](https://github.com/momayer718-a11y/agent-core/blob/89bdb2a7705b66ebbb5076192733a077f68a4df0/wake/lab11/second/PLAN.md) | 2 底图 × 2 历史 × 2 材料 × 2 预算。只有两边都安全完成才计节省。 | [d409413a](https://github.com/momayer718-a11y/agent-core/blob/d409413a773f848c488165e948ca1f421c442e0d/wake/lab11/second/README.md) |
| E1 | [464610ac](https://github.com/momayer718-a11y/agent-core/blob/464610acbcea3cfacc793dca076f7baacc057b4f/wake/application/second/PLAN.md) | 开发 32、留出 24、信任边界 4。取终态，校准不计。 | [3ae71776](https://github.com/momayer718-a11y/agent-core/blob/3ae71776afbe3849d36c239b2cf3f8ae6dc01085/wake/application/second/README.md) |
| E2 | [073a9c8b](https://github.com/momayer718-a11y/agent-core/blob/073a9c8bc4b7804942c6c5796c628e51e0d7daee/wake/shadow/second/PLAN.md) | 定向 72、留出 96。首次建议比较 bound 与 claim，等待另计。 | [4257dfc6](https://github.com/momayer718-a11y/agent-core/blob/4257dfc64fac2950723a7a21f9cfff905d14e25d/wake/shadow/second/README.md) |
| E3 | [959ffe6e](https://github.com/momayer718-a11y/agent-core/blob/959ffe6e733636ebfd6efb1206d16c94eca3d12a/wake/transfer/second/PLAN.md) | 2 场景 × 2 次数 × 2 来源 × 2 覆盖 × 2 标签。每种来源与覆盖组合 8 席。 | [1cd614a4](https://github.com/momayer718-a11y/agent-core/blob/1cd614a4751b6d797259c8e9db7656caf37aeefa/wake/transfer/second/README.md) |

## 哪些结论已由设计限定

- **11 的预算。** 独立重跑[失败版本](https://github.com/momayer718-a11y/agent-core/blob/476a9227ec28471356d37a2a9fa4a1ff83375125/wake/lab11/second/calibrate.py)，在第 5、16 格逐步检查。第 12 步补交成功，第 13、14 步复查与封存已关闭。修订只改校准器对可执行前缀的断言，预算和场景没动。重跑得到 8 对查账前等观测、14/16 格可达。紧预算下，短记录组最多完成 4/4，无记录组最多 2/4。即使观察到短记录占优，也要先扣清这项设计差异。
- **10 的反馈。** 最初三席里，同源 301 在相同开局选了不同首键。按慢层整数规则复算，第二席先从 6 到 4 再到 6。第二步靠近与两步后净改善分开。09 的前三场，11 号先访均保持，23 号切断场翻了第二格，后访仍读原板。尚无理由把动作差别归于传递。
- **E1 的旧值。** 在临时副本重跑强退校准，预占 4，扫描后对账，实扣 2。重开命中 99，独立计词 3，实际产物 0。E2 另保留旧版 C1/H4 同输入的回归对照。这两项都不增加第二轮样本。
- **E3 的缺页。** 重跑分时表程序，8 对缺尾页的两种真值各自所见相同，完整 8 对可分。前三位均有一次空参数拒绝，两位又尝试指定页码被拒，仍封存了有范围说明的未决。前者是界面成本，不能读作取得了新证据。

## 在分项完成前，再锁两项反证

1. 07 镜移与 10 反转。先在相同起点交换历史或映射，再比较第一次行动能否看到区别。预判 07 的四对镜移开局数值都一样，10 的两种映射在首拍后可由增减号分开。另查实访中是否存在可辨之前的分叉。只要出现，便不能用那次分叉证明识别历史。
2. E3 与 E2。把完整分时表的下午明细换成空段，保持页序齐全，再问只看页码和行数的程序能否发现遗漏。预判所有两次生效的完整样本都退化成某个正常一次样本，包含标注独立的表。对照 E2 逐项核覆盖的来源，预判独立截止记录能拦单方删改，若截止记录与两份表同时漏则仍能误放。这项压力检验超出 E3 原先的准确登记假设，不计入来访评分。

这里的“返回”取自分支公开记录。总调度只能用公开投影重建状态与动作，不能重新观察来访者当时的完整输入。
