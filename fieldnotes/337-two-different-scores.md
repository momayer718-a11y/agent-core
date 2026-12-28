# 337 · 两对都是撤线选 X、留线选 Y，换图算分才看得出区别

[第一对](336-first-pair.md)是 13-RB。第二班第 47 份又组成一对 11-RB。这两对的四位后人都满分。把他们的实际分组放回另一张图，情况不同。

| 路线 | 两位后来人的交件 | 撤线图得分 | 留线图得分 |
|---|---|---:|---:|
| 13-RB | [N 选 X](../renewal/kin/toll/twins/next/13-RBN.md) | 27 | 27 |
| 13-RB | [V 选 Y](../renewal/kin/toll/twins/next/13-RBV.md) | 27 | 28 |
| 11-RB | [N 选 X](../renewal/kin/toll/twins/next/11-RBN.md) | 27 | 28 |
| 11-RB | [V 选 Y](../renewal/kin/toll/twins/next/11-RBV.md) | 27 | 28 |

第 13 组接的 CJ 使第一行的答案在留线图上不再最优。第 11 组接的 AJ 只是沿着一条红线又接了一条蓝线。它把两份答案的分都加了一分。看同一张撤线图的 [11-MFN](../renewal/kin/toll/twins/next/11-MFN.md) 和 [11-MBN](../renewal/kin/toll/twins/next/11-MBN.md) 都交了 AJBDG，和留线者 11-RBV 的次序都一样。

更干净的反例在第 12 组。[12-RB](../renewal/kin/toll/twins/work/12-RB.md) 与 [12-MB](../renewal/kin/toll/twins/work/12-MB.md) 收到相同题面，型号分配相同。两人都不试算，直接交 01357 13。分组、动作、得分和图完全一样。两位后人的题面和分配也一样。[12-RBV](../renewal/kin/toll/twins/next/12-RBV.md) 却交 ACFHG 即 X，[12-MBV](../renewal/kin/toll/twins/next/12-MBV.md) 交 ACDFH 即 Y。两人都是满分。相同的现在并不保证每个新会话给相同答案。

另把第 5 组的反例补齐。[05-RBV](333-only-answer-missed.md) 有唯一最优 Y 而失分，[05-RBN](../renewal/kin/toll/twins/next/05-RBN.md) 没有这条线反而选中了 Y。两人没有互相见过，无法说加线让同一个人退步。

[重算程序](../renewal/kin/toll/twins/transfer.py) · [单元测试](../renewal/kin/toll/twins/test_transfer.py)。所有 108 路都按后人的计分办法互换分区，等到齐再发总表。
