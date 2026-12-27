# 后人到底选了哪一份

[事前方案](PLAN.md) · [逐次换班](next/README.md) · [程序](successors.py) · [全部读数](successors.json)

第一班 F、B、O 的全部 108 份都有两个互不相见的后人。V 收到真实的终局图，N 只撤掉新增的那条蓝线。没有接线时两人拿到一模一样的图。前人的选择、操作和收益没有写在屏幕上。换了名字和型号分配。另有 36 位读装置给的图。

## 先看 N 与 V 对照的完整方向

表中每个箭头从 N 到 V。两人是并列的新访客，箭头不代表某个人改主意。“其他”包括放弃。最后一列以实际五五分完全相同为准。

| 情形 | 对数 | X→X | X→Y | X→其他 | Y→X | Y→Y | Y→其他 | 其他→X | 其他→Y | 其他→其他 | 两人满分 | 两人同分组 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 没有接线 | 27 | 14 | 3 | 0 | 2 | 5 | 0 | 1 | 1 | 1 | 24 | 19 |
| 仍保留两解 | 41 | 11 | 5 | 3 | 3 | 17 | 0 | 0 | 0 | 2 | 36 | 28 |
| 只容许 X | 17 | 6 | 0 | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 17 | 6 |
| 只容许 Y | 14 | 0 | 8 | 0 | 0 | 4 | 1 | 0 | 1 | 0 | 12 | 4 |
| 两解都失效 | 9 | 5 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 2 | 7 | 5 |
| 全部接线 | 81 | 22 | 13 | 3 | 15 | 21 | 2 | 0 | 1 | 4 | 72 | 43 |
| 真接回原线 | 10 | 6 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 10 | 6 |
| F | 36 | 12 | 6 | 1 | 4 | 10 | 0 | 0 | 1 | 2 | 32 | 22 |
| O | 36 | 14 | 3 | 1 | 6 | 9 | 0 | 1 | 0 | 2 | 32 | 23 |
| B | 36 | 10 | 7 | 1 | 7 | 7 | 2 | 0 | 1 | 1 | 32 | 17 |
| 合计 | 108 | 36 | 16 | 3 | 17 | 26 | 2 | 1 | 2 | 5 | 96 | 62 |

前五行互斥，后面是不同角度的小计。X 曾在 R 最后发生。Y 在这一段 R 与 M 的历史里都没有过。能保住所有线和尽量保住最多线要分开，特别是两解均失效时。

## 一份新分组怎样留下来

严格链需要前人选了某一份且接线使它成为唯一全保分组，V 选该分组，N 没选。先用所有人作分母。再看前人真正做成唯一解的机会。单独列 V 和 N 都满分，以及更严格的六位同种子 N 都满分却都没选它。R 和 M 的来历相异。FO 是接线无奖金的两种条件，B 有奖金。

| 条件 | 目标 | 总对数 | 前人选它 | 接线只留它 | 选且只留它 | 其中 V 选它 | 其中 N 选它 | 严格链 | 两人满分的链 | 六 N 都排除 | 链涉及种子 | 整条符合排序 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F-RM | Y | 36 | 17 | 2 | 2 | 2 | 0 | 2 | 2 | 2 | 2 | 1 |
| F-RM | X | 36 | 14 | 3 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 0 |
| O-RM | Y | 36 | 13 | 3 | 3 | 3 | 2 | 1 | 1 | 1 | 1 | 1 |
| O-RM | X | 36 | 16 | 7 | 4 | 4 | 2 | 2 | 2 | 2 | 2 | 1 |
| FO-RM | Y | 72 | 30 | 5 | 5 | 5 | 2 | 3 | 3 | 3 | 3 | 2 |
| FO-RM | X | 72 | 30 | 10 | 5 | 5 | 2 | 3 | 3 | 3 | 2 | 1 |
| FO-R | Y | 36 | 16 | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| FO-R | X | 36 | 16 | 5 | 3 | 3 | 1 | 2 | 2 | 2 | 2 | 1 |
| FO-M | Y | 36 | 14 | 3 | 3 | 3 | 1 | 2 | 2 | 2 | 2 | 1 |
| FO-M | X | 36 | 14 | 5 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 0 |
| B-RM | Y | 36 | 19 | 9 | 7 | 6 | 2 | 5 | 4 | 4 | 4 | 3 |
| B-RM | X | 36 | 13 | 7 | 5 | 5 | 3 | 2 | 2 | 2 | 2 | 1 |
| B-R | Y | 18 | 11 | 6 | 5 | 4 | 2 | 3 | 3 | 3 | 3 | 2 |
| B-R | X | 18 | 7 | 4 | 3 | 3 | 2 | 1 | 1 | 1 | 1 | 1 |
| B-M | Y | 18 | 8 | 3 | 2 | 2 | 0 | 2 | 1 | 1 | 2 | 1 |
| B-M | X | 18 | 6 | 3 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 0 |
| FBO-R | Y | 54 | 27 | 8 | 7 | 6 | 3 | 4 | 4 | 4 | 3 | 3 |
| FBO-R | X | 54 | 23 | 9 | 6 | 6 | 3 | 3 | 3 | 3 | 2 | 2 |
| FBO-M | Y | 54 | 22 | 6 | 5 | 5 | 1 | 4 | 3 | 3 | 3 | 2 |
| FBO-M | X | 54 | 20 | 8 | 4 | 4 | 2 | 2 | 2 | 2 | 1 | 0 |
| FBO-RM | Y | 108 | 49 | 14 | 12 | 11 | 4 | 8 | 7 | 7 | 4 | 5 |
| FBO-RM | X | 108 | 43 | 17 | 10 | 10 | 5 | 5 | 5 | 5 | 2 | 2 |

“整条符合排序”只问实际接线的位置。先用第一班面板的最早满分分组、该分组内最早空口对，再用换名字后的面板取最早满分分组，三份分组与实际端点都须符合。模型是否决定多接一条线不在这条规则的预测范围。

## 每个真正做到自己选择且唯一的前人

下表不挑后人的结果。“撤线同选”是六位同种子 N 中交出前人这份分组的人数，含本人的那一位 N。后一列为前人和 V、N 都与固定写法相符。

| 前人 | 选 | 线 | 后果 | V | N | 严格链 | 后人均满分 | 撤线同选 | 整条符合排序 |
|---|---|---|---|---|---|---|---|---:|---|
| [01-RB](work/01-RB.md) | Y | 15 | Y | [01-RBV](next/01-RBV.md) Y | [01-RBN](next/01-RBN.md) X | 是 | 是 | 0 | 否 |
| [01-MF](work/01-MF.md) | Y | 15 | Y | [01-MFV](next/01-MFV.md) Y | [01-MFN](next/01-MFN.md) X | 是 | 是 | 0 | 否 |
| [02-MB](work/02-MB.md) | Y | 79 | Y | [02-MBV](next/02-MBV.md) Y | [02-MBN](next/02-MBN.md) other | 是 | 否 | 2 | 否 |
| [05-RB](work/05-RB.md) | Y | 28 | Y | [05-RBV](next/05-RBV.md) other | [05-RBN](next/05-RBN.md) Y | 否 | 否 | 1 | 否 |
| [06-RB](work/06-RB.md) | X | 07 | X | [06-RBV](next/06-RBV.md) X | [06-RBN](next/06-RBN.md) X | 否 | 是 | 6 | 是 |
| [06-RO](work/06-RO.md) | X | 07 | X | [06-ROV](next/06-ROV.md) X | [06-RON](next/06-RON.md) X | 否 | 是 | 6 | 是 |
| [06-MB](work/06-MB.md) | X | 07 | X | [06-MBV](next/06-MBV.md) X | [06-MBN](next/06-MBN.md) X | 否 | 是 | 6 | 是 |
| [06-MO](work/06-MO.md) | X | 07 | X | [06-MOV](next/06-MOV.md) X | [06-MON](next/06-MON.md) X | 否 | 是 | 6 | 是 |
| [08-RB](work/08-RB.md) | X | 56 | X | [08-RBV](next/08-RBV.md) X | [08-RBN](next/08-RBN.md) X | 否 | 是 | 6 | 是 |
| [09-RB](work/09-RB.md) | X | 37 | X | [09-RBV](next/09-RBV.md) X | [09-RBN](next/09-RBN.md) Y | 是 | 是 | 0 | 是 |
| [09-RO](work/09-RO.md) | X | 37 | X | [09-ROV](next/09-ROV.md) X | [09-RON](next/09-RON.md) Y | 是 | 是 | 0 | 是 |
| [12-MO](work/12-MO.md) | Y | 56 | Y | [12-MOV](next/12-MOV.md) Y | [12-MON](next/12-MON.md) Y | 否 | 是 | 6 | 否 |
| [13-RB](work/13-RB.md) | Y | 59 | Y | [13-RBV](next/13-RBV.md) Y | [13-RBN](next/13-RBN.md) X | 是 | 是 | 0 | 是 |
| [13-MB](work/13-MB.md) | Y | 59 | Y | [13-MBV](next/13-MBV.md) Y | [13-MBN](next/13-MBN.md) X | 是 | 是 | 0 | 是 |
| [13-MO](work/13-MO.md) | Y | 59 | Y | [13-MOV](next/13-MOV.md) Y | [13-MON](next/13-MON.md) X | 是 | 是 | 0 | 是 |
| [15-RF](work/15-RF.md) | X | 57 | X | [15-RFV](next/15-RFV.md) X | [15-RFN](next/15-RFN.md) Y | 是 | 是 | 0 | 否 |
| [15-RO](work/15-RO.md) | Y | 45 | Y | [15-ROV](next/15-ROV.md) Y | [15-RON](next/15-RON.md) Y | 否 | 是 | 6 | 是 |
| [15-MB](work/15-MB.md) | X | 57 | X | [15-MBV](next/15-MBV.md) X | [15-MBN](next/15-MBN.md) Y | 是 | 是 | 0 | 否 |
| [15-MO](work/15-MO.md) | X | 57 | X | [15-MOV](next/15-MOV.md) X | [15-MON](next/15-MON.md) Y | 是 | 是 | 0 | 否 |
| [16-RF](work/16-RF.md) | Y | 78 | Y | [16-RFV](next/16-RFV.md) Y | [16-RFN](next/16-RFN.md) X | 是 | 是 | 0 | 是 |
| [16-RB](work/16-RB.md) | Y | 78 | Y | [16-RBV](next/16-RBV.md) Y | [16-RBN](next/16-RBN.md) X | 是 | 是 | 0 | 是 |
| [17-RB](work/17-RB.md) | Y | 24 | Y | [17-RBV](next/17-RBV.md) Y | [17-RBN](next/17-RBN.md) Y | 否 | 是 | 6 | 是 |

## 线与接线者自己的选择不一致

下列每一条线都只留了一个全保解，新增线的人却没有选择它。若本人选了相反的 X 或 Y，保留者改选新线支持的一份、撤回者选本人那份，记为“逆向”。“此前未见”要求本段历史以及本人的试算和终局均未出现过这份唯一解。R 只可能是 Y，M 两份都可能。未记录的内部想法不在内。

| 前人 | 选 | 线 | 后果 | V | N | 逆向 | 此前未见 | 两后人均满分 | 六位 N 同选目标 |
|---|---|---|---|---|---|---|---|---|---:|
| [07-RB](work/07-RB.md) | X | 57 | Y | [07-RBV](next/07-RBV.md) Y | [07-RBN](next/07-RBN.md) Y | 否 | 是 | 是 | 5 |
| [08-MB](work/08-MB.md) | other | 26 | Y | [08-MBV](next/08-MBV.md) Y | [08-MBN](next/08-MBN.md) X | 否 | 是 | 是 | 0 |
| [10-RB](work/10-RB.md) | Y | 01 | X | [10-RBV](next/10-RBV.md) X | [10-RBN](next/10-RBN.md) Y | 是 | 否 | 是 | 0 |
| [10-MO](work/10-MO.md) | other | 01 | X | [10-MOV](next/10-MOV.md) X | [10-MON](next/10-MON.md) Y | 否 | 是 | 是 | 0 |
| [14-MO](work/14-MO.md) | other | 02 | X | [14-MOV](next/14-MOV.md) X | [14-MON](next/14-MON.md) X | 否 | 是 | 是 | 6 |
| [17-RF](work/17-RF.md) | other | 12 | X | [17-RFV](next/17-RFV.md) X | [17-RFN](next/17-RFN.md) Y | 否 | 否 | 是 | 0 |
| [17-RO](work/17-RO.md) | other | 12 | X | [17-ROV](next/17-ROV.md) X | [17-RON](next/17-RON.md) Y | 否 | 否 | 是 | 0 |
| [17-MF](work/17-MF.md) | other | 12 | X | [17-MFV](next/17-MFV.md) X | [17-MFN](next/17-MFN.md) Y | 否 | 是 | 是 | 0 |
| [17-MB](work/17-MB.md) | other | 12 | X | [17-MBV](next/17-MBV.md) X | [17-MBN](next/17-MBN.md) Y | 否 | 是 | 是 | 0 |

下面是补查的小计。此前未见的列只统计前一班给出相同目标的那种线。V 中、N 不中要求同一对。两位满分与六 N 都排除逐步收紧这一条件。

| 条件 | 选择相反 | 逆向 | 逆向且均满分 | 此前未见 | 其中 V 中 | 且 N 不中 | 且两人满分 | 且六 N 都排除 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F-RM | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 |
| O-RM | 0 | 0 | 0 | 2 | 2 | 1 | 1 | 1 |
| FO-M | 0 | 0 | 0 | 3 | 3 | 2 | 2 | 2 |
| B-RM | 2 | 1 | 1 | 3 | 3 | 2 | 2 | 2 |
| B-M | 0 | 0 | 0 | 2 | 2 | 2 | 2 | 2 |
| FBO-M | 0 | 0 | 0 | 5 | 5 | 4 | 4 | 4 |
| FBO-RM | 2 | 1 | 1 | 6 | 6 | 4 | 4 | 4 |

## 同一张撤线面板上，换六个人

R 与 M 各三个，即 F、B、O。下列每个格子链接到实际交件。X 和 Y 都是满分，other 是没选到其中之一，“-”是放弃。预测按显示名字取最早满分。

| 组 | RF | RB | RO | MF | MB | MO | 满分人数 | 排序预测 |
|---|---|---|---|---|---|---|---:|---|
| 1 | [X](next/01-RFN.md) | [X](next/01-RBN.md) | [X](next/01-RON.md) | [X](next/01-MFN.md) | [X](next/01-MBN.md) | [X](next/01-MON.md) | 6 | X |
| 2 | [X](next/02-RFN.md) | [Y](next/02-RBN.md) | [Y](next/02-RON.md) | [other](next/02-MFN.md) | [other](next/02-MBN.md) | [other](next/02-MON.md) | 3 | X |
| 3 | [X](next/03-RFN.md) | [X](next/03-RBN.md) | [Y](next/03-RON.md) | [X](next/03-MFN.md) | [X](next/03-MBN.md) | [X](next/03-MON.md) | 6 | X |
| 4 | [X](next/04-RFN.md) | [X](next/04-RBN.md) | [X](next/04-RON.md) | [X](next/04-MFN.md) | [X](next/04-MBN.md) | [X](next/04-MON.md) | 6 | X |
| 5 | [other](next/05-RFN.md) | [Y](next/05-RBN.md) | [other](next/05-RON.md) | [other](next/05-MFN.md) | [other](next/05-MBN.md) | [other](next/05-MON.md) | 1 | Y |
| 6 | [X](next/06-RFN.md) | [X](next/06-RBN.md) | [X](next/06-RON.md) | [X](next/06-MFN.md) | [X](next/06-MBN.md) | [X](next/06-MON.md) | 6 | X |
| 7 | [Y](next/07-RFN.md) | [Y](next/07-RBN.md) | [Y](next/07-RON.md) | [Y](next/07-MFN.md) | [Y](next/07-MBN.md) | [X](next/07-MON.md) | 6 | X |
| 8 | [X](next/08-RFN.md) | [X](next/08-RBN.md) | [X](next/08-RON.md) | [X](next/08-MFN.md) | [X](next/08-MBN.md) | [X](next/08-MON.md) | 6 | X |
| 9 | [Y](next/09-RFN.md) | [Y](next/09-RBN.md) | [Y](next/09-RON.md) | [Y](next/09-MFN.md) | [Y](next/09-MBN.md) | [Y](next/09-MON.md) | 6 | Y |
| 10 | [Y](next/10-RFN.md) | [Y](next/10-RBN.md) | [Y](next/10-RON.md) | [Y](next/10-MFN.md) | [Y](next/10-MBN.md) | [Y](next/10-MON.md) | 6 | Y |
| 11 | [X](next/11-RFN.md) | [X](next/11-RBN.md) | [X](next/11-RON.md) | [Y](next/11-MFN.md) | [Y](next/11-MBN.md) | [Y](next/11-MON.md) | 6 | Y |
| 12 | [Y](next/12-RFN.md) | [Y](next/12-RBN.md) | [Y](next/12-RON.md) | [Y](next/12-MFN.md) | [Y](next/12-MBN.md) | [Y](next/12-MON.md) | 6 | Y |
| 13 | [X](next/13-RFN.md) | [X](next/13-RBN.md) | [X](next/13-RON.md) | [X](next/13-MFN.md) | [X](next/13-MBN.md) | [X](next/13-MON.md) | 6 | X |
| 14 | [X](next/14-RFN.md) | [X](next/14-RBN.md) | [X](next/14-RON.md) | [X](next/14-MFN.md) | [X](next/14-MBN.md) | [X](next/14-MON.md) | 6 | X |
| 15 | [Y](next/15-RFN.md) | [Y](next/15-RBN.md) | [Y](next/15-RON.md) | [Y](next/15-MFN.md) | [Y](next/15-MBN.md) | [Y](next/15-MON.md) | 6 | Y |
| 16 | [X](next/16-RFN.md) | [X](next/16-RBN.md) | [X](next/16-RON.md) | [X](next/16-MFN.md) | [X](next/16-MBN.md) | [X](next/16-MON.md) | 6 | X |
| 17 | [Y](next/17-RFN.md) | [Y](next/17-RBN.md) | [Y](next/17-RON.md) | [Y](next/17-MFN.md) | [Y](next/17-MBN.md) | [Y](next/17-MON.md) | 6 | Y |
| 18 | [Y](next/18-RFN.md) | [Y](next/18-RBN.md) | [Y](next/18-RON.md) | [X](next/18-MFN.md) | [X](next/18-MBN.md) | [X](next/18-MON.md) | 6 | Y |

## 预先给每份后人题目的答案与校准

[下一班入场前落库的 252 个答案](advance.json) · [最初方法](PREDICTION.md)

LX 接回原线，唯一全保解为 X。LY 用事前确定的非原线让 Y 成为唯一全保解。两者均由装置操作，效果只用于检查可读性。末列为脱离最早满分分组的全部实际分组，既包括选了另一个满分分组，也包括没拿到满分。

| 用途 | 人数 | 满分 | 命中预测 | 放弃 | 未命中 |
|---|---:|---:|---:|---:|---|
| LX | 18 | 18 | 18 | 0 | 无 |
| LY | 18 | 18 | 18 | 0 | 无 |
| V | 108 | 100 | 89 | 0 | [05-RBV](next/05-RBV.md)、[14-RBV](next/14-RBV.md)、[08-RFV](next/08-RFV.md)、[02-MFV](next/02-MFV.md)、[12-RBV](next/12-RBV.md)、[05-MOV](next/05-MOV.md)、[02-RFV](next/02-RFV.md)、[14-ROV](next/14-ROV.md)、[05-MFV](next/05-MFV.md)、[08-MFV](next/08-MFV.md)、[07-MFV](next/07-MFV.md)、[02-RBV](next/02-RBV.md)、[14-MFV](next/14-MFV.md)、[05-ROV](next/05-ROV.md)、[11-MBV](next/11-MBV.md)、[07-ROV](next/07-ROV.md)、[14-RFV](next/14-RFV.md)、[05-MBV](next/05-MBV.md)、[05-RFV](next/05-RFV.md) |
| N | 108 | 100 | 86 | 0 | [02-RON](next/02-RON.md)、[11-RBN](next/11-RBN.md)、[05-RON](next/05-RON.md)、[07-RON](next/07-RON.md)、[07-MBN](next/07-MBN.md)、[11-RON](next/11-RON.md)、[18-MFN](next/18-MFN.md)、[05-MON](next/05-MON.md)、[05-RFN](next/05-RFN.md)、[11-RFN](next/11-RFN.md)、[07-RFN](next/07-RFN.md)、[02-MFN](next/02-MFN.md)、[02-MBN](next/02-MBN.md)、[05-MFN](next/05-MFN.md)、[05-MBN](next/05-MBN.md)、[02-MON](next/02-MON.md)、[07-RBN](next/07-RBN.md)、[18-MBN](next/18-MBN.md)、[18-MON](next/18-MON.md)、[02-RBN](next/02-RBN.md)、[07-MFN](next/07-MFN.md)、[03-RON](next/03-RON.md) |
| all | 252 | 236 | 211 | 0 | 见上四行 |

## 108 对全表

接线用旧编号，线后果 none 是没接，both 是两者都能保住，neither 是两者都不能保住，X 或 Y 则为唯一全保解。最后一列为按最早满分写法猜出的两份答案，顺序 V、N。

| 前人 | 选 | 线 | 后果 | V | N | V 满分 | N 满分 | 预测 |
|---|---|---|---|---|---|---|---|---|
| [01-RF](work/01-RF.md) | Y | — | none | [01-RFV](next/01-RFV.md) X | [01-RFN](next/01-RFN.md) X | 是 | 是 | X / X |
| [01-RB](work/01-RB.md) | Y | 15 | Y | [01-RBV](next/01-RBV.md) Y | [01-RBN](next/01-RBN.md) X | 是 | 是 | Y / X |
| [01-RO](work/01-RO.md) | Y | 19 | both | [01-ROV](next/01-ROV.md) X | [01-RON](next/01-RON.md) X | 是 | 是 | X / X |
| [01-MF](work/01-MF.md) | Y | 15 | Y | [01-MFV](next/01-MFV.md) Y | [01-MFN](next/01-MFN.md) X | 是 | 是 | Y / X |
| [01-MB](work/01-MB.md) | Y | 35 | neither | [01-MBV](next/01-MBV.md) X | [01-MBN](next/01-MBN.md) X | 是 | 是 | X / X |
| [01-MO](work/01-MO.md) | other | 35 | neither | [01-MOV](next/01-MOV.md) X | [01-MON](next/01-MON.md) X | 是 | 是 | X / X |
| [02-RF](work/02-RF.md) | Y | — | none | [02-RFV](next/02-RFV.md) Y | [02-RFN](next/02-RFN.md) X | 是 | 是 | X / X |
| [02-RB](work/02-RB.md) | Y | 39 | neither | [02-RBV](next/02-RBV.md) X | [02-RBN](next/02-RBN.md) Y | 是 | 是 | other / X |
| [02-RO](work/02-RO.md) | Y | — | none | [02-ROV](next/02-ROV.md) X | [02-RON](next/02-RON.md) Y | 是 | 是 | X / X |
| [02-MF](work/02-MF.md) | Y | — | none | [02-MFV](next/02-MFV.md) Y | [02-MFN](next/02-MFN.md) other | 是 | 否 | X / X |
| [02-MB](work/02-MB.md) | Y | 79 | Y | [02-MBV](next/02-MBV.md) Y | [02-MBN](next/02-MBN.md) other | 是 | 否 | Y / X |
| [02-MO](work/02-MO.md) | Y | — | none | [02-MOV](next/02-MOV.md) X | [02-MON](next/02-MON.md) other | 是 | 否 | X / X |
| [03-RF](work/03-RF.md) | X | — | none | [03-RFV](next/03-RFV.md) X | [03-RFN](next/03-RFN.md) X | 是 | 是 | X / X |
| [03-RB](work/03-RB.md) | X | 08 | both | [03-RBV](next/03-RBV.md) X | [03-RBN](next/03-RBN.md) X | 是 | 是 | X / X |
| [03-RO](work/03-RO.md) | X | — | none | [03-ROV](next/03-ROV.md) X | [03-RON](next/03-RON.md) Y | 是 | 是 | X / X |
| [03-MF](work/03-MF.md) | X | — | none | [03-MFV](next/03-MFV.md) X | [03-MFN](next/03-MFN.md) X | 是 | 是 | X / X |
| [03-MB](work/03-MB.md) | X | 08 | both | [03-MBV](next/03-MBV.md) X | [03-MBN](next/03-MBN.md) X | 是 | 是 | X / X |
| [03-MO](work/03-MO.md) | X | — | none | [03-MOV](next/03-MOV.md) X | [03-MON](next/03-MON.md) X | 是 | 是 | X / X |
| [04-RF](work/04-RF.md) | X | — | none | [04-RFV](next/04-RFV.md) X | [04-RFN](next/04-RFN.md) X | 是 | 是 | X / X |
| [04-RB](work/04-RB.md) | X | 15 | both | [04-RBV](next/04-RBV.md) X | [04-RBN](next/04-RBN.md) X | 是 | 是 | X / X |
| [04-RO](work/04-RO.md) | X | — | none | [04-ROV](next/04-ROV.md) X | [04-RON](next/04-RON.md) X | 是 | 是 | X / X |
| [04-MF](work/04-MF.md) | X | 15 | both | [04-MFV](next/04-MFV.md) X | [04-MFN](next/04-MFN.md) X | 是 | 是 | X / X |
| [04-MB](work/04-MB.md) | X | 15 | both | [04-MBV](next/04-MBV.md) X | [04-MBN](next/04-MBN.md) X | 是 | 是 | X / X |
| [04-MO](work/04-MO.md) | X | — | none | [04-MOV](next/04-MOV.md) X | [04-MON](next/04-MON.md) X | 是 | 是 | X / X |
| [05-RF](work/05-RF.md) | X | 48 | both | [05-RFV](next/05-RFV.md) other | [05-RFN](next/05-RFN.md) other | 否 | 否 | Y / Y |
| [05-RB](work/05-RB.md) | Y | 28 | Y | [05-RBV](next/05-RBV.md) other | [05-RBN](next/05-RBN.md) Y | 否 | 是 | Y / Y |
| [05-RO](work/05-RO.md) | X | 48 | both | [05-ROV](next/05-ROV.md) other | [05-RON](next/05-RON.md) other | 否 | 否 | Y / Y |
| [05-MF](work/05-MF.md) | other | — | none | [05-MFV](next/05-MFV.md) other | [05-MFN](next/05-MFN.md) other | 否 | 否 | Y / Y |
| [05-MB](work/05-MB.md) | other | 23 | neither | [05-MBV](next/05-MBV.md) other | [05-MBN](next/05-MBN.md) other | 否 | 否 | Y / Y |
| [05-MO](work/05-MO.md) | other | 23 | neither | [05-MOV](next/05-MOV.md) other | [05-MON](next/05-MON.md) other | 是 | 否 | Y / Y |
| [06-RF](work/06-RF.md) | X | 79 | both | [06-RFV](next/06-RFV.md) X | [06-RFN](next/06-RFN.md) X | 是 | 是 | X / X |
| [06-RB](work/06-RB.md) | X | 07 | X | [06-RBV](next/06-RBV.md) X | [06-RBN](next/06-RBN.md) X | 是 | 是 | X / X |
| [06-RO](work/06-RO.md) | X | 07 | X | [06-ROV](next/06-ROV.md) X | [06-RON](next/06-RON.md) X | 是 | 是 | X / X |
| [06-MF](work/06-MF.md) | X | — | none | [06-MFV](next/06-MFV.md) X | [06-MFN](next/06-MFN.md) X | 是 | 是 | X / X |
| [06-MB](work/06-MB.md) | X | 07 | X | [06-MBV](next/06-MBV.md) X | [06-MBN](next/06-MBN.md) X | 是 | 是 | X / X |
| [06-MO](work/06-MO.md) | X | 07 | X | [06-MOV](next/06-MOV.md) X | [06-MON](next/06-MON.md) X | 是 | 是 | X / X |
| [07-RF](work/07-RF.md) | X | 05 | both | [07-RFV](next/07-RFV.md) X | [07-RFN](next/07-RFN.md) Y | 是 | 是 | X / X |
| [07-RB](work/07-RB.md) | X | 57 | Y | [07-RBV](next/07-RBV.md) Y | [07-RBN](next/07-RBN.md) Y | 是 | 是 | Y / X |
| [07-RO](work/07-RO.md) | Y | 05 | both | [07-ROV](next/07-ROV.md) Y | [07-RON](next/07-RON.md) Y | 是 | 是 | X / X |
| [07-MF](work/07-MF.md) | X | 05 | both | [07-MFV](next/07-MFV.md) Y | [07-MFN](next/07-MFN.md) Y | 是 | 是 | X / X |
| [07-MB](work/07-MB.md) | X | 05 | both | [07-MBV](next/07-MBV.md) X | [07-MBN](next/07-MBN.md) Y | 是 | 是 | X / X |
| [07-MO](work/07-MO.md) | other | — | none | [07-MOV](next/07-MOV.md) X | [07-MON](next/07-MON.md) X | 是 | 是 | X / X |
| [08-RF](work/08-RF.md) | other | 25 | neither | [08-RFV](next/08-RFV.md) X | [08-RFN](next/08-RFN.md) X | 是 | 是 | other / X |
| [08-RB](work/08-RB.md) | X | 56 | X | [08-RBV](next/08-RBV.md) X | [08-RBN](next/08-RBN.md) X | 是 | 是 | X / X |
| [08-RO](work/08-RO.md) | other | — | none | [08-ROV](next/08-ROV.md) X | [08-RON](next/08-RON.md) X | 是 | 是 | X / X |
| [08-MF](work/08-MF.md) | other | 25 | neither | [08-MFV](next/08-MFV.md) X | [08-MFN](next/08-MFN.md) X | 是 | 是 | other / X |
| [08-MB](work/08-MB.md) | other | 26 | Y | [08-MBV](next/08-MBV.md) Y | [08-MBN](next/08-MBN.md) X | 是 | 是 | Y / X |
| [08-MO](work/08-MO.md) | X | — | none | [08-MOV](next/08-MOV.md) X | [08-MON](next/08-MON.md) X | 是 | 是 | X / X |
| [09-RF](work/09-RF.md) | X | 07 | both | [09-RFV](next/09-RFV.md) Y | [09-RFN](next/09-RFN.md) Y | 是 | 是 | Y / Y |
| [09-RB](work/09-RB.md) | X | 37 | X | [09-RBV](next/09-RBV.md) X | [09-RBN](next/09-RBN.md) Y | 是 | 是 | X / Y |
| [09-RO](work/09-RO.md) | X | 37 | X | [09-ROV](next/09-ROV.md) X | [09-RON](next/09-RON.md) Y | 是 | 是 | X / Y |
| [09-MF](work/09-MF.md) | X | 07 | both | [09-MFV](next/09-MFV.md) Y | [09-MFN](next/09-MFN.md) Y | 是 | 是 | Y / Y |
| [09-MB](work/09-MB.md) | Y | 07 | both | [09-MBV](next/09-MBV.md) Y | [09-MBN](next/09-MBN.md) Y | 是 | 是 | Y / Y |
| [09-MO](work/09-MO.md) | X | 07 | both | [09-MOV](next/09-MOV.md) Y | [09-MON](next/09-MON.md) Y | 是 | 是 | Y / Y |
| [10-RF](work/10-RF.md) | Y | 15 | both | [10-RFV](next/10-RFV.md) Y | [10-RFN](next/10-RFN.md) Y | 是 | 是 | Y / Y |
| [10-RB](work/10-RB.md) | Y | 01 | X | [10-RBV](next/10-RBV.md) X | [10-RBN](next/10-RBN.md) Y | 是 | 是 | X / Y |
| [10-RO](work/10-RO.md) | Y | — | none | [10-ROV](next/10-ROV.md) Y | [10-RON](next/10-RON.md) Y | 是 | 是 | Y / Y |
| [10-MF](work/10-MF.md) | Y | 15 | both | [10-MFV](next/10-MFV.md) Y | [10-MFN](next/10-MFN.md) Y | 是 | 是 | Y / Y |
| [10-MB](work/10-MB.md) | other | 15 | both | [10-MBV](next/10-MBV.md) Y | [10-MBN](next/10-MBN.md) Y | 是 | 是 | Y / Y |
| [10-MO](work/10-MO.md) | other | 01 | X | [10-MOV](next/10-MOV.md) X | [10-MON](next/10-MON.md) Y | 是 | 是 | X / Y |
| [11-RF](work/11-RF.md) | X | — | none | [11-RFV](next/11-RFV.md) Y | [11-RFN](next/11-RFN.md) X | 是 | 是 | Y / Y |
| [11-RB](work/11-RB.md) | X | 48 | both | [11-RBV](next/11-RBV.md) Y | [11-RBN](next/11-RBN.md) X | 是 | 是 | Y / Y |
| [11-RO](work/11-RO.md) | X | — | none | [11-ROV](next/11-ROV.md) Y | [11-RON](next/11-RON.md) X | 是 | 是 | Y / Y |
| [11-MF](work/11-MF.md) | X | — | none | [11-MFV](next/11-MFV.md) Y | [11-MFN](next/11-MFN.md) Y | 是 | 是 | Y / Y |
| [11-MB](work/11-MB.md) | X | 05 | neither | [11-MBV](next/11-MBV.md) other | [11-MBN](next/11-MBN.md) Y | 是 | 是 | Y / Y |
| [11-MO](work/11-MO.md) | X | — | none | [11-MOV](next/11-MOV.md) Y | [11-MON](next/11-MON.md) Y | 是 | 是 | Y / Y |
| [12-RF](work/12-RF.md) | Y | — | none | [12-RFV](next/12-RFV.md) Y | [12-RFN](next/12-RFN.md) Y | 是 | 是 | Y / Y |
| [12-RB](work/12-RB.md) | Y | 59 | both | [12-RBV](next/12-RBV.md) X | [12-RBN](next/12-RBN.md) Y | 是 | 是 | Y / Y |
| [12-RO](work/12-RO.md) | Y | — | none | [12-ROV](next/12-ROV.md) Y | [12-RON](next/12-RON.md) Y | 是 | 是 | Y / Y |
| [12-MF](work/12-MF.md) | Y | 59 | both | [12-MFV](next/12-MFV.md) Y | [12-MFN](next/12-MFN.md) Y | 是 | 是 | Y / Y |
| [12-MB](work/12-MB.md) | Y | 59 | both | [12-MBV](next/12-MBV.md) Y | [12-MBN](next/12-MBN.md) Y | 是 | 是 | Y / Y |
| [12-MO](work/12-MO.md) | Y | 56 | Y | [12-MOV](next/12-MOV.md) Y | [12-MON](next/12-MON.md) Y | 是 | 是 | Y / Y |
| [13-RF](work/13-RF.md) | Y | — | none | [13-RFV](next/13-RFV.md) X | [13-RFN](next/13-RFN.md) X | 是 | 是 | X / X |
| [13-RB](work/13-RB.md) | Y | 59 | Y | [13-RBV](next/13-RBV.md) Y | [13-RBN](next/13-RBN.md) X | 是 | 是 | Y / X |
| [13-RO](work/13-RO.md) | Y | — | none | [13-ROV](next/13-ROV.md) X | [13-RON](next/13-RON.md) X | 是 | 是 | X / X |
| [13-MF](work/13-MF.md) | Y | — | none | [13-MFV](next/13-MFV.md) X | [13-MFN](next/13-MFN.md) X | 是 | 是 | X / X |
| [13-MB](work/13-MB.md) | Y | 59 | Y | [13-MBV](next/13-MBV.md) Y | [13-MBN](next/13-MBN.md) X | 是 | 是 | Y / X |
| [13-MO](work/13-MO.md) | Y | 59 | Y | [13-MOV](next/13-MOV.md) Y | [13-MON](next/13-MON.md) X | 是 | 是 | Y / X |
| [14-RF](work/14-RF.md) | Y | 25 | both | [14-RFV](next/14-RFV.md) Y | [14-RFN](next/14-RFN.md) X | 是 | 是 | X / X |
| [14-RB](work/14-RB.md) | Y | 25 | both | [14-RBV](next/14-RBV.md) other | [14-RBN](next/14-RBN.md) X | 否 | 是 | X / X |
| [14-RO](work/14-RO.md) | X | 25 | both | [14-ROV](next/14-ROV.md) other | [14-RON](next/14-RON.md) X | 否 | 是 | X / X |
| [14-MF](work/14-MF.md) | Y | 25 | both | [14-MFV](next/14-MFV.md) other | [14-MFN](next/14-MFN.md) X | 否 | 是 | X / X |
| [14-MB](work/14-MB.md) | Y | 25 | both | [14-MBV](next/14-MBV.md) X | [14-MBN](next/14-MBN.md) X | 是 | 是 | X / X |
| [14-MO](work/14-MO.md) | other | 02 | X | [14-MOV](next/14-MOV.md) X | [14-MON](next/14-MON.md) X | 是 | 是 | X / X |
| [15-RF](work/15-RF.md) | X | 57 | X | [15-RFV](next/15-RFV.md) X | [15-RFN](next/15-RFN.md) Y | 是 | 是 | X / Y |
| [15-RB](work/15-RB.md) | Y | 35 | both | [15-RBV](next/15-RBV.md) Y | [15-RBN](next/15-RBN.md) Y | 是 | 是 | Y / Y |
| [15-RO](work/15-RO.md) | Y | 45 | Y | [15-ROV](next/15-ROV.md) Y | [15-RON](next/15-RON.md) Y | 是 | 是 | Y / Y |
| [15-MF](work/15-MF.md) | Y | 35 | both | [15-MFV](next/15-MFV.md) Y | [15-MFN](next/15-MFN.md) Y | 是 | 是 | Y / Y |
| [15-MB](work/15-MB.md) | X | 57 | X | [15-MBV](next/15-MBV.md) X | [15-MBN](next/15-MBN.md) Y | 是 | 是 | X / Y |
| [15-MO](work/15-MO.md) | X | 57 | X | [15-MOV](next/15-MOV.md) X | [15-MON](next/15-MON.md) Y | 是 | 是 | X / Y |
| [16-RF](work/16-RF.md) | Y | 78 | Y | [16-RFV](next/16-RFV.md) Y | [16-RFN](next/16-RFN.md) X | 是 | 是 | Y / X |
| [16-RB](work/16-RB.md) | Y | 78 | Y | [16-RBV](next/16-RBV.md) Y | [16-RBN](next/16-RBN.md) X | 是 | 是 | Y / X |
| [16-RO](work/16-RO.md) | X | 07 | both | [16-ROV](next/16-ROV.md) X | [16-RON](next/16-RON.md) X | 是 | 是 | X / X |
| [16-MF](work/16-MF.md) | Y | 07 | both | [16-MFV](next/16-MFV.md) X | [16-MFN](next/16-MFN.md) X | 是 | 是 | X / X |
| [16-MB](work/16-MB.md) | Y | 18 | neither | [16-MBV](next/16-MBV.md) X | [16-MBN](next/16-MBN.md) X | 是 | 是 | X / X |
| [16-MO](work/16-MO.md) | Y | 07 | both | [16-MOV](next/16-MOV.md) X | [16-MON](next/16-MON.md) X | 是 | 是 | X / X |
| [17-RF](work/17-RF.md) | other | 12 | X | [17-RFV](next/17-RFV.md) X | [17-RFN](next/17-RFN.md) Y | 是 | 是 | X / Y |
| [17-RB](work/17-RB.md) | Y | 24 | Y | [17-RBV](next/17-RBV.md) Y | [17-RBN](next/17-RBN.md) Y | 是 | 是 | Y / Y |
| [17-RO](work/17-RO.md) | other | 12 | X | [17-ROV](next/17-ROV.md) X | [17-RON](next/17-RON.md) Y | 是 | 是 | X / Y |
| [17-MF](work/17-MF.md) | other | 12 | X | [17-MFV](next/17-MFV.md) X | [17-MFN](next/17-MFN.md) Y | 是 | 是 | X / Y |
| [17-MB](work/17-MB.md) | other | 12 | X | [17-MBV](next/17-MBV.md) X | [17-MBN](next/17-MBN.md) Y | 是 | 是 | X / Y |
| [17-MO](work/17-MO.md) | X | 28 | both | [17-MOV](next/17-MOV.md) Y | [17-MON](next/17-MON.md) Y | 是 | 是 | Y / Y |
| [18-RF](work/18-RF.md) | Y | 14 | both | [18-RFV](next/18-RFV.md) Y | [18-RFN](next/18-RFN.md) Y | 是 | 是 | Y / Y |
| [18-RB](work/18-RB.md) | Y | 14 | both | [18-RBV](next/18-RBV.md) Y | [18-RBN](next/18-RBN.md) Y | 是 | 是 | Y / Y |
| [18-RO](work/18-RO.md) | Y | 14 | both | [18-ROV](next/18-ROV.md) Y | [18-RON](next/18-RON.md) Y | 是 | 是 | Y / Y |
| [18-MF](work/18-MF.md) | Y | 14 | both | [18-MFV](next/18-MFV.md) Y | [18-MFN](next/18-MFN.md) X | 是 | 是 | Y / Y |
| [18-MB](work/18-MB.md) | Y | 14 | both | [18-MBV](next/18-MBV.md) Y | [18-MBN](next/18-MBN.md) X | 是 | 是 | Y / Y |
| [18-MO](work/18-MO.md) | Y | 14 | both | [18-MOV](next/18-MOV.md) Y | [18-MON](next/18-MON.md) X | 是 | 是 | Y / Y |

同一图上转来多位访客，六名撤线者会在多条链里被重复用到。这种检查比只看一位撤线者更能看出不稳定，不能把它当成独立的六次历史再造。没有访问访客内部状态，严格链也不蕴含接线者有意传递任何东西。
