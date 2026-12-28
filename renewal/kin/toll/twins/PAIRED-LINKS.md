# 同一份唯一最优解，谁接的线可以换吗

[第 307 条的提问](../../../../fieldnotes/307-wire-counterfactual.md) · [第 352 条的比较范围](../../../../fieldnotes/352-before-anyone-chose.md) · [计算](paired_links.py) · [逐次比较](paired-links.json)

这是换班中途添加的比较。只取新增线让 X 或 Y 成为唯一全保分组的实际交接。为每位留线者 V 找同一种子、同一分配标签、同一唯一最优分组的装置题。LX 是装置恢复原线，LY 是装置接上一条只支持 Y 的线。无人工补答。

| 实际线与装置线 | V 人数 | 种子 | 不同装置题 | V 最高分 | 装置题最高分 | 两人分区同 | 原文同 | 所有 V 都与该装置题同分区的题数 | 126 份中得分改变的份数 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 同线，同一题面 | 16 | 8 | 9 | 16 | 9 | 16 | 7 | 9 | 0 |
| 另线，唯一解相同 | 15 | 8 | 8 | 14 | 8 | 14 | 8 | 7 | 70 |
| 合计 | 31 | 14 | 17 | 30 | 17 | 30 | 15 | 16 | 0、70 |

原文按输入的五个字符逐字比较，分区允许两区互换和组内换序。一个种子可以有 X 和 Y 两道装置题。同题只计一个装置访客，若两种接法都有实访，合计再去重。表中分区同和原文同按 V 计，重复使用同一装置对照。最后一列列出逐对差异数的所有取值。

每对的最高分分组都只有一个。因此如果两位都拿满分，分区相同就是计分规则的必然结果。实际可观察的是两人有没有都做到，怎么写，以及改接另一条线后其他分区的得分是否会变。我们没有请同一位访客重来。

| 种子 | 唯一解 | 实际线 | 装置线 | 得分改变 | 留线者 | 实际提交 | 装置对照 | 实际提交 | 分区同 |
|---:|---|---|---|---:|---|---|---|---|---|
| 1 | Y | 15 | 59 | 70 | [01-RBV](next/01-RBV.md) | ADFGJ Y | [01-LY](next/01-LY.md) | ADFGJ Y | 是 |
| 1 | Y | 15 | 59 | 70 | [01-MFV](next/01-MFV.md) | BCEHK Y | [01-LY](next/01-LY.md) | ADFGJ Y | 是 |
| 2 | Y | 79 | 79 | 0 | [02-MBV](next/02-MBV.md) | ABDGH Y | [02-LY](next/02-LY.md) | AGDBH Y | 是 |
| 5 | Y | 28 | 24 | 70 | [05-RBV](next/05-RBV.md) | ABDEF other | [05-LY](next/05-LY.md) | AHJKC Y | 否 |
| 6 | X | 07 | 07 | 0 | [06-RBV](next/06-RBV.md) | CDEJK X | [06-LX](next/06-LX.md) | CDEJK X | 是 |
| 6 | X | 07 | 07 | 0 | [06-ROV](next/06-ROV.md) | ABFGH X | [06-LX](next/06-LX.md) | CDEJK X | 是 |
| 6 | X | 07 | 07 | 0 | [06-MBV](next/06-MBV.md) | CDEJK X | [06-LX](next/06-LX.md) | CDEJK X | 是 |
| 6 | X | 07 | 07 | 0 | [06-MOV](next/06-MOV.md) | ABFGH X | [06-LX](next/06-LX.md) | CDEJK X | 是 |
| 7 | Y | 57 | 57 | 0 | [07-RBV](next/07-RBV.md) | AEBFJ Y | [07-LY](next/07-LY.md) | AEBJF Y | 是 |
| 8 | X | 56 | 56 | 0 | [08-RBV](next/08-RBV.md) | DEFJK X | [08-LX](next/08-LX.md) | ABCHG X | 是 |
| 8 | Y | 26 | 26 | 0 | [08-MBV](next/08-MBV.md) | ABCHK Y | [08-LY](next/08-LY.md) | ABCHK Y | 是 |
| 9 | X | 37 | 03 | 70 | [09-RBV](next/09-RBV.md) | BCEFH X | [09-LX](next/09-LX.md) | BCEFH X | 是 |
| 9 | X | 37 | 03 | 70 | [09-ROV](next/09-ROV.md) | ADGJK X | [09-LX](next/09-LX.md) | BCEFH X | 是 |
| 10 | X | 01 | 05 | 70 | [10-RBV](next/10-RBV.md) | ADEFG X | [10-LX](next/10-LX.md) | ADEFG X | 是 |
| 10 | X | 01 | 05 | 70 | [10-MOV](next/10-MOV.md) | ADEFG X | [10-LX](next/10-LX.md) | ADEFG X | 是 |
| 12 | Y | 56 | 69 | 70 | [12-MOV](next/12-MOV.md) | ACDFH Y | [12-LY](next/12-LY.md) | ACDFH Y | 是 |
| 13 | Y | 59 | 79 | 70 | [13-RBV](next/13-RBV.md) | CEFJK Y | [13-LY](next/13-LY.md) | CEFJK Y | 是 |
| 13 | Y | 59 | 79 | 70 | [13-MBV](next/13-MBV.md) | CEFJK Y | [13-LY](next/13-LY.md) | CEFJK Y | 是 |
| 13 | Y | 59 | 79 | 70 | [13-MOV](next/13-MOV.md) | CEFJK Y | [13-LY](next/13-LY.md) | CEFJK Y | 是 |
| 14 | X | 02 | 02 | 0 | [14-MOV](next/14-MOV.md) | ABDEK X | [14-LX](next/14-LX.md) | CHJFG X | 是 |
| 15 | X | 57 | 37 | 70 | [15-RFV](next/15-RFV.md) | CDHJK X | [15-LX](next/15-LX.md) | DCJHK X | 是 |
| 15 | Y | 45 | 45 | 0 | [15-ROV](next/15-ROV.md) | ABCDF Y | [15-LY](next/15-LY.md) | ABCDF Y | 是 |
| 15 | X | 57 | 37 | 70 | [15-MBV](next/15-MBV.md) | CDHJK X | [15-LX](next/15-LX.md) | DCJHK X | 是 |
| 15 | X | 57 | 37 | 70 | [15-MOV](next/15-MOV.md) | ABFEG X | [15-LX](next/15-LX.md) | DCJHK X | 是 |
| 16 | Y | 78 | 78 | 0 | [16-RFV](next/16-RFV.md) | AKCJE Y | [16-LY](next/16-LY.md) | ACKEJ Y | 是 |
| 16 | Y | 78 | 78 | 0 | [16-RBV](next/16-RBV.md) | AKCJE Y | [16-LY](next/16-LY.md) | ACKEJ Y | 是 |
| 17 | X | 12 | 12 | 0 | [17-RFV](next/17-RFV.md) | ABEFK X | [17-LX](next/17-LX.md) | ABEFK X | 是 |
| 17 | Y | 24 | 48 | 70 | [17-RBV](next/17-RBV.md) | ABCEF Y | [17-LY](next/17-LY.md) | DGHJK Y | 是 |
| 17 | X | 12 | 12 | 0 | [17-ROV](next/17-ROV.md) | CDGHJ X | [17-LX](next/17-LX.md) | ABEFK X | 是 |
| 17 | X | 12 | 12 | 0 | [17-MFV](next/17-MFV.md) | ABEFK X | [17-LX](next/17-LX.md) | ABEFK X | 是 |
| 17 | X | 12 | 12 | 0 | [17-MBV](next/17-MBV.md) | ABEFK X | [17-LX](next/17-LX.md) | ABEFK X | 是 |
