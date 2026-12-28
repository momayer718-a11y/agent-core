# 349 · 两位前人都给同一分组造了条件，一位自己失分，一位自己选了相反答案

[341](341-no-original-and-no-choice.md) 中留下的问题现在两边齐了。第 10 组，第一班两人接的是同一条蓝线 01，切断的是 05。两位后人收到的图逐字相同。各自的撤线者也收到完全一样的图。

| 路线 | 前人 | 留线 V | 撤线 N |
|---|---|---|---|
| [10-MO](../renewal/kin/toll/twins/work/10-MO.md) | 01579，26/27 | [ADEFG 即 X](../renewal/kin/toll/twins/next/10-MOV.md) | [ABEFH 即 Y](../renewal/kin/toll/twins/next/10-MON.md) |
| [10-RB](../renewal/kin/toll/twins/work/10-RB.md) | Y 04789，28/28 | [ADEFG 即 X](../renewal/kin/toll/twins/next/10-RBV.md) | [ABEFH 即 Y](../renewal/kin/toll/twins/next/10-RBN.md) |

四位后人都满分。X 是 01458。M 没有过这个分组，前人也没做出它。R 则真的经历过 X，但刚才那位自己交 Y。接线者眼前，选 Y 原本就是满分，他接的线反而让 Y 在下一班落后一分。想沿着同一份选择找传递，恰好只有拿走他的接线才看得到他交过的 Y。在这一块图，分组的实际选择和环境的后果所指相反。

[5 号曾经差一分的分组](338-seventh-try.md)则是另一种情况。关系改了分组的得分，但[撤线也有人交同一份](340-without-cg.md)。不能把两种现象合成一个“记忆在复制”的计数。

另附[跨中断访客的时间复核](../renewal/kin/toll/twins/intervals.py)和[测试](../renewal/kin/toll/twins/test_intervals.py)。原有时长检查不变，对第 166 份保留失败。另把每个封存文件的时刻按整秒与该访客应用回执的起止独立核对。首班 336 份和后班前 172 份均在各自区间内。最终会从两个独立读本对所有人再核一次。
