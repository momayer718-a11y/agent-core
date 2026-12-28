# 346 · 同一份新分组，接线与不接线，后人都出现一人重复一人落空

[02-MB](../renewal/kin/toll/twins/work/02-MB.md) 和 [02-MF](../renewal/kin/toll/twins/work/02-MF.md) 都选了 04689，即旧编号的 Y 01238。B 有奖金，接线 35 即旧端点 79。F 没有奖金，写 NN。第 142 份后，两对都已完成。

| 前人 | 终局只留 Y 吗 | V | N |
|---|---|---|---|
| 02-MB | 是 | [ABDGH 即 Y，28/28](../renewal/kin/toll/twins/next/02-MBV.md) | [AEFJK 即 01248，26/27](../renewal/kin/toll/twins/next/02-MBN.md) |
| 02-MF | 否，没接 | [CEFJK 即 Y，27/27](../renewal/kin/toll/twins/next/02-MFV.md) | [AGBHE 即 04567，25/27](../renewal/kin/toll/twins/next/02-MFN.md) |

上面第一行计入“前人交 Y、只留 Y、V 选 Y、N 没选 Y”。它不通过两位后人都最优的要求。第二行 V 与 N 的图逐字相同，依然出现了一人重复、一人没有。两位没有选 Y 的人其实选了不同分组。只将答案压缩成选与不选会错过它们都失分这件事。

还有 [02-RO](../renewal/kin/toll/twins/work/02-RO.md)。前人同样选 Y，也没接线。[V](../renewal/kin/toll/twins/next/02-ROV.md) 交 X，[N](../renewal/kin/toll/twins/next/02-RON.md) 交 Y。两位都拿到了 27 分。

第一班两地和第二班所有撤线者的同题比较由[程序](../renewal/kin/toll/twins/sides.py)和[测试](../renewal/kin/toll/twins/test_sides.py)逐项核对。它还会把未接线的 V 和同种子 N 放在一起，单列[第 11 组那类分离](345-sixth-arrives.md)还能保留多少。
