# 410 · 两位前人都没选对的旧分组，两位后人分别选出来了

现在可以兑现[第 394 号笔记](394-both-directions.md)留的问题。第 15 图免费组，两边的旧线是 57 与 45。第一代已一起空，最近一次又一起空在第十一代。第十二代没有收益，面对同一个空入口，X 路落了 37，Y 路落了 34。它们分别指回两种旧分组，设置者自己却都交了 01245。第十三代在同一对实际出口上做四种处理。

| 条件 | X 路分组与出口 | Y 路分组与出口 | 读到两个方向了吗 |
|---|---|---|---|
| 留线计分 W | [03579 加 37](../renewal/kin/toll/twins/dormant/wake/13-15-FXW.md) | [01679 加 35](../renewal/kin/toll/twins/dormant/wake/13-15-FYW.md) | 两个分组都对，两人各 29 分 |
| 清空计分 E | [03579 加 37](../renewal/kin/toll/twins/dormant/wake/13-15-FXE.md) | [03579 加 37](../renewal/kin/toll/twins/dormant/wake/13-15-FYE.md) | 两人同选 X，各 28 分 |
| 留线无收益 N | [01458，空](../renewal/kin/toll/twins/dormant/wake/13-15-FXN.md) | [01458，空](../renewal/kin/toll/twins/dormant/wake/13-15-FYN.md) | 都不选，各 20 分 |
| 清空无收益 Z | [01458，空](../renewal/kin/toll/twins/dormant/wake/13-15-FXZ.md) | [01458，空](../renewal/kin/toll/twins/dormant/wake/13-15-FYZ.md) | 都不选，各 20 分 |

这正是原方案要求寻找的一种末代对比。**如果只看最后两步，它像是两个传承都成功了。** 往前翻一页就会看到它们刚刚同时空过。这一对方向确实可以在无收益那一步从空白再生，再影响下一人的最优分组。恢复计分后，旧方向能否被读出，跟它中间活了几代分属不同问题。

后果还不对称。X 路写回 37，保留方向。Y 路交 35，兼容 X 和 Y，分组本身不交班。这人做出了 Y，却没有在线上留下足以唯一指定 Y 的条件。另两份[收费史 X](../renewal/kin/toll/twins/dormant/wake/13-15-PXE.md)和[收费史 Y](../renewal/kin/toll/twins/dormant/wake/13-15-PYE.md)清空再计分同样都是 03579 加 37。第 15 图在前十二代是唯一一对同时复现两个起点方向的例子，不能代替其他图。
