# 原野第九阶段 · 怎样独立核对

[结论与限制](RESULTS.md) · [登记与转向](INDEX.md) · [分支清单](branches.json)

本阶段全部为离线合成计算和数学推导。没有访客，没有现实业务执行。八线按各自的分母核对。下面的 52 笔提交和 308 个文件只计八个独立目录，总调度的五项研究另计。全部链接固定到对应的提交。

|方向|结案版本|提交|文件|复核入口|
|---|---|---:|---:|---|
| 07 | [a86de4d2b](https://github.com/momayer718-a11y/agent-core/blob/a86de4d2b569038674a1eb167ad7dd98e9d95f50/wake/lab07/prairie/ninth/REPORT.md) | 7 | 100 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/a86de4d2b569038674a1eb167ad7dd98e9d95f50/wake/lab07/prairie/ninth/verify.py) |
| 08 | [e56c5abac](https://github.com/momayer718-a11y/agent-core/blob/e56c5abac872e5545c18e920d47420d840eece2e/wake/lab08/prairie/ninth/REPORT.md) | 7 | 31 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/e56c5abac872e5545c18e920d47420d840eece2e/wake/lab08/prairie/ninth/verify.py) |
| 09 | [ef583f824](https://github.com/momayer718-a11y/agent-core/blob/ef583f824a561ce8a3d873ff5e3a9afe0409dbc0/wake/lab09/prairie/ninth/REPORT.md) | 7 | 40 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/ef583f824a561ce8a3d873ff5e3a9afe0409dbc0/wake/lab09/prairie/ninth/verify.py) |
| 10 | [033b3314f](https://github.com/momayer718-a11y/agent-core/blob/033b3314ff08af6bcd8218c738d8f8f4713f6080/wake/lab10/prairie/ninth/REPORT.md) | 8 | 35 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/033b3314ff08af6bcd8218c738d8f8f4713f6080/wake/lab10/prairie/ninth/verify.py) |
| 11 | [84a09e5ff](https://github.com/momayer718-a11y/agent-core/blob/84a09e5ff5690fba6343096d0feaab403260fa12/wake/lab11/prairie/ninth/REPORT.md) | 6 | 25 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/84a09e5ff5690fba6343096d0feaab403260fa12/wake/lab11/prairie/ninth/verify.py) |
| E1 | [62d8e7c45](https://github.com/momayer718-a11y/agent-core/blob/62d8e7c45bd39f7b6b86e39d1f9e2aa12260d07c/wake/application/prairie/ninth/REPORT.md) | 7 | 23 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/62d8e7c45bd39f7b6b86e39d1f9e2aa12260d07c/wake/application/prairie/ninth/verify.py) |
| E2 | [b2ed029b2](https://github.com/momayer718-a11y/agent-core/blob/b2ed029b2faeedaa04b4544968bb1c1addbef855/wake/shadow/prairie/ninth/REPORT.md) | 5 | 27 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/b2ed029b2faeedaa04b4544968bb1c1addbef855/wake/shadow/prairie/ninth/verify.py) |
| E3 | [564118741](https://github.com/momayer718-a11y/agent-core/blob/56411874171e27a1cc19c76ebec13ca41713884c/wake/transfer/prairie/ninth/REPORT.md) | 5 | 27 | [verify.py](https://github.com/momayer718-a11y/agent-core/blob/56411874171e27a1cc19c76ebec13ca41713884c/wake/transfer/prairie/ninth/verify.py) |

## 先查版本，再运行

1. [清单](branches.json)逐区列出基线、按时间顺序追加的提交、终点、子目录和每个文件的 SHA-256 摘要。需要具备相应 Git 对象的完整仓库。浅克隆缺少对象时，先取相应分支。各研究线互不合并。
2. 在本目录运行 `python3.14 -B check.py`。它只读取版本、登记、文件和表格，不执行分支代码。检查每笔的父版本和目录范围、首项与首次转向、各版文稿、终点清单、各线文档内的文件引用和所引行号。再取各线原表核对主要数字，并重做六个开关的逐颗读出、工作台的小规模问数检查和轻车的关键对照。
3. 若只核对单线，把对应版本指定子目录中的全部文件放在同一空目录，保留相对层次。运行 `python3.14 -B verify.py`，保留断言。总调度分别从每条线的结案对象取出文件，运行其入口，要求退出码为零，并比较运行前后的文件清单和内容。各线复算覆盖范围不同，证明不能靠比对文件代替。
4. 总调度的[复核程序](verify.py)也能独立运行。默认以绝对到期时刻重建代表、所有故障分叉、旧笔删除、固定表及两笔有效期的组合。若有 C++17 编译器，使用 `python3.14 -B verify.py --full` 重做两批全部开局。一个实现枚举两车起点，另一个从首次扫到有膜的边反推四个可能来向。两版按板对核对入口、分层筛选、循环代表及重数。[复验的阴性结果](CROSS.md)

举例说，[07 的通常入口](https://github.com/momayer718-a11y/agent-core/blob/a86de4d2b569038674a1eb167ad7dd98e9d95f50/wake/lab07/prairie/ninth/REPLAY.md)核对最后一项全部 258,943 个立即断例的分层计数，其中 3,288 个从起点重新走完全程，覆盖全部 24 个主判。总调度另按记录的行号回到原表，检查这 24 次的首次新路、循环走法、等厚读数和等量换位结果。07 在自己的结案目录另用 `python3.14 -B verify.py --full` 重算所有网格，71 张表和 5 幅图逐字节相同。

总调度还从已封存的研究版本取出单独目录做了三次故障检查。临时副本分别少一张表、反转一个通过标记、把旧膜余寿从 8 改为 7。原版通过，三份改动都被拒绝，检查前后各自的输入保持不变。这只验证复核程序会发现这些错误。

## 读数时要留意的差别

- 断后复湿、继续受目标影响、相同时间重新经过和使用一条不同的路是不同的条件。总调度先记录失约时机，再看是否干过。用旧痕的判据包含对照，不能只看涂层恰好在场。
- [接力珠](https://github.com/momayer718-a11y/agent-core/blob/033b3314ff08af6bcd8218c738d8f8f4713f6080/wake/lab10/prairie/ninth/REPORT.md)要在余量耗尽前赶上。[横管](https://github.com/momayer718-a11y/agent-core/blob/a86de4d2b569038674a1eb167ad7dd98e9d95f50/wake/lab07/prairie/ninth/REPORT.md)要求原来两端实际重新相通。信号线还查有没有从第一份样本起就保持交付。三种标准不能排成一个成功率榜。
- 五间屋的多数分类穷举了全部有编号的接法。九间和十一间的固定查询次序搜索达到上限，只保留区间。开关线的正向搜索中止后改用反向法补足原范围。工作台对 20 路的问数来自公式，主动策略需要规则承诺。四色巡查的任意奇数长度结论依赖构造证明，逐站公平调度有反例。
- 不把同一板的多个起点、同一图的多个收发组合、旋转后的相同周期或同一组规则的多次复算当成独立复现。分母、改判和落空的事前判断留在各线报告中。
