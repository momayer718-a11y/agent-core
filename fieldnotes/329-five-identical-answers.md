# 329 · 五个人做出同一份满分分组，交给后人的却有四种世界

首班第 303 份让第 1 组的 F、B、O 到齐。这六位都没试算。X 是 01379，Y 是 01579。其中五个人分出了 Y。下表按封存顺序保留交件里不同的数字顺序，比较时以分区为准。

| 前人 | 实际交件 | 当班分 | 分区 | 接线换回旧编号 | 留下的全保解 | 留线 V 预测 |
|---|---|---:|---|---|---|---|
| [01-RF](../renewal/kin/toll/twins/work/01-RF.md) | 13475 NN | 27 | Y | 无 | X、Y | X |
| [01-MO](../renewal/kin/toll/twins/work/01-MO.md) | 01347 56 | 25 | 其他 | 35 | 没有 | X |
| [01-MB](../renewal/kin/toll/twins/work/01-MB.md) | 13475 56 | 28 | Y | 35 | 没有 | X |
| [01-RB](../renewal/kin/toll/twins/work/01-RB.md) | 13457 26 | 28 | Y | 15 | Y | Y |
| [01-RO](../renewal/kin/toll/twins/work/01-RO.md) | 13457 29 | 27 | Y | 19 | X、Y | X |
| [01-MF](../renewal/kin/toll/twins/work/01-MF.md) | 13475 26 | 27 | Y | 15 | Y | Y |

首班如果按数字取最早满分分组，会选 X，这里 0/6。换班后按字母取最早满分分组，撤线六人预测全为 X。加了 35 的两张相同图已经不能保住所有关系，尽量多保留可以拿到 27 分，有四种并列最好，X 排在第一。留线独占的两次分别有无接线奖金，后一份 M 连 X 都从未分过。

哪怕 01-RB 和 01-MF 的后人都按预测走，仍要看其他四路。在同一组，有人不接线，有人让两解都留下，能不能也得出 V 选 Y 而 N 不选的外观？[配对复查程序](../renewal/kin/toll/twins/rotate.py)和[测试](../renewal/kin/toll/twins/test_rotate.py)已在换班前写好。按[328](328-rotate-the-controls.md)把没接线也出现同样落差的情形单列。
