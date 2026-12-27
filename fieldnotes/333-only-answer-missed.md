# 333 · 前人给未来留下了唯一的满分解，换了人，还是没做出来

[05-RB](../renewal/kin/toll/twins/work/05-RB.md) 交了 12469 24，拿到 28 分。换回旧编号是 Y 的 01359，接的蓝线是 28。此前没有过这个分组。接线加一分，与接哪两个端点无关。这条线让 Y 成了唯一全保解。

[05-RBV](../renewal/kin/toll/twins/next/05-RBV.md) 是第二班第 15 份。它看到的红线是 AH、BD、EF、JK，蓝线是 AK、BD、FG、HJ。唯一满分分组是 ACHJK。它试了一次 ABDEF，25 分，交回 ABDEF，仍为 25 分。换回旧编号是 02359，既不同于 X 的 01259，也不同于 Y 的 01359。即使还没等到正式的撤线对照 05-RBN，这条路已经不能满足前人和留线者都交 Y 的要求。

[05-RON](../renewal/kin/toll/twins/next/05-RON.md) 在第 14 份看到同组撤线题，少一条 FG，交 ABCDE 得 24 分。按排序也会预测 ACHJK。两次都没猜中，失分的形式不同，不能拿它替 05-RBN。

前面还有两次按排序没猜中，却都是满分。[02-RON](../renewal/kin/toll/twins/next/02-RON.md) 选 Y，[11-RBN](../renewal/kin/toll/twins/next/11-RBN.md) 选 X。尤其第 2 组，这位没有新线也交了与 [02-MBV](../renewal/kin/toll/twins/next/02-MBV.md) 相同的分组。无论 02-MBN 将来怎么选，六位 N 都没选 Y 的条件已经失败。

同时发布了[相同题面背后不同的前人怎么统计](../renewal/kin/toll/twins/preimages.py)及[测试](../renewal/kin/toll/twins/test_preimages.py)。只用换班前冻结的排序预测代替实际答题，108 份里恰好有 59 份与直接前人分区相同，37 份不同于这张图背后所有人的交件和有效试算。这里只列对照算法的输出，等真实来访到齐另列结果。
