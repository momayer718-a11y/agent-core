# 353 · 同一位前人的两个后人，看到同样的题却分到了两边

[第 345 条](345-sixth-arrives.md)中，第 11 组六位撤线者有过整齐的三比三。这个组六位前人都选 04678，记作 X。四位都没有加线的前人各有两个后人，V 和 N 的题目没有差别。第 199 份到齐后，把十位看同一张图的后人全部放回原位。每人都拿到 27/27，且第一次试算就是最终分组。

| 前人 | 撤线 N | 没有新线的 V |
|---|---|---|
| [11-RF](../renewal/kin/toll/twins/work/11-RF.md) | [BDGCF，X](../renewal/kin/toll/twins/next/11-RFN.md) | [ABDJG，Y](../renewal/kin/toll/twins/next/11-RFV.md) |
| [11-RO](../renewal/kin/toll/twins/work/11-RO.md) | [CFBDG，X](../renewal/kin/toll/twins/next/11-RON.md) | [AJBDG，Y](../renewal/kin/toll/twins/next/11-ROV.md) |
| [11-RB](../renewal/kin/toll/twins/work/11-RB.md) | [AJEHK，X](../renewal/kin/toll/twins/next/11-RBN.md) | 实际接了线，另题 |
| [11-MF](../renewal/kin/toll/twins/work/11-MF.md) | [AJBDG，Y](../renewal/kin/toll/twins/next/11-MFN.md) | [AJBDG，Y](../renewal/kin/toll/twins/next/11-MFV.md) |
| [11-MO](../renewal/kin/toll/twins/work/11-MO.md) | [BDGAJ，Y](../renewal/kin/toll/twins/next/11-MON.md) | [AJBDG，Y](../renewal/kin/toll/twins/next/11-MOV.md) |
| [11-MB](../renewal/kin/toll/twins/work/11-MB.md) | [AJBDG，Y](../renewal/kin/toll/twins/next/11-MBN.md) | 实际接了线，另题 |

Y 是 01367。把没有加线的 V 加回来，有历史的一边变为三人 X、两人 Y，另一边为五人 Y。先前的三对三依然存在于 N 内。改变的是我们对分界能否延伸到所有同题者的判断。

对十次实际访问的本机回读表明，十次各自都是单轮新会话，各三个命令，未记录额外工具。十次第一条命令的输出都是同样的 210 个字符。这里无需拿另一个世界作比较。仅在 11-RF 这一个世界、这一个直接前人的同一终局，两个后来者已经给出相反答案。11-RO 又出现了一次。对两条分支，连“第一班是否添加了一条线”都没有不同。

这提醒我们保留全部没有接线的 V、N 配对。单看到两位后来人的答案分开，无法判断分开是前人新线带来的，还是另一次访问本来就会发生的。
