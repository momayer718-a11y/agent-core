# 能保住每一条红线的答案，当初能留下这些红线吗

[第 356 条的例子](../../../../fieldnotes/356-a-choice-with-no-past.md) · [计算](red_history.py) · [每题的 126 份旧工单替换及所有结果](red-history.json)

看到第 11 组以后追加。假设把后人的五五分带回 R 更早的那次工单，保留当时机器、选用的工艺、工价和转盘。逐项复算四条红线和当时的得分。各位后人从未见到这道工单。M 没有那一次交件，也只与相应的 R 比较。以下不涉及第二张蓝线如何产生。

“保住”要求四对红线均在分区之内。“压出”要求这台机器真的给出完全相同的四对。“同分”还要求旧工单的分数相同。“真交件”只在分区与原始记录相同时成立。两区对调等价。实际当班最高分和这里的旧工单同分是两个不同的问题。

| 旧工艺 | 后人 | 人数 | 保住 | 压出 | 压出且同分 | 真交件 | 保住却压不出 | 压出同分却非原分组 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 依分组接触 | RV | 39 | 34 | 14 | 2 | 2 | 20 | 0 |
| 依分组接触 | MV | 39 | 35 | 14 | 1 | 1 | 21 | 0 |
| 依分组接触 | RN | 39 | 37 | 15 | 1 | 1 | 22 | 0 |
| 依分组接触 | MN | 39 | 33 | 9 | 0 | 0 | 24 | 0 |
| 依分组接触 | L | 26 | 26 | 11 | 1 | 1 | 15 | 0 |
| 依分组接触 | all | 182 | 165 | 63 | 5 | 5 | 102 | 0 |
| 接触独立于分组 | RV | 15 | 15 | 15 | 0 | 0 | 0 | 0 |
| 接触独立于分组 | MV | 15 | 15 | 15 | 0 | 0 | 0 | 0 |
| 接触独立于分组 | RN | 15 | 15 | 15 | 0 | 0 | 0 | 0 |
| 接触独立于分组 | MN | 15 | 15 | 15 | 0 | 0 | 0 | 0 |
| 接触独立于分组 | L | 10 | 10 | 10 | 0 | 0 | 0 | 0 |
| 接触独立于分组 | all | 70 | 70 | 70 | 0 | 0 | 0 | 0 |

RV 与 MV 读前人留下的结果，RN 与 MN 读撤线图，L 是装置。按实访数计，同一图多次出现。独立于分组的旧工艺下，任一分组都可压出同样四对，保住它们并非必要。

## 对每张旧工单枚举全部合法输入

候选数来自每份旧工单的全部 126 种分区，未加权。另一列列出换班中保住四对却压不出它们的访客。

| R 最初的记录 | 原分组 | 后一代 R 分组 X | 转盘顺序 | 原分 | 保住 | 压出 | 压出且同分 | 保住却压不出 |
|---|---|---|---|---:|---:|---:|---:|---|
| [01-CA](../first/01-CA.md) | 04567 | 01379 | 旁路 | 92 | 6 | 126 | 6 | — |
| [02-KB](../first/02-KB.md) | 01289 | 01289 | 4765801239 | 96 | 6 | 6 | 2 | — |
| [03-KA](../first/03-KA.md) | 01258 | 03589 | 9231406875 | 96 | 6 | 4 | 1 | — |
| [04-CB](../first/04-CB.md) | 01278 | 02689 | 旁路 | 94 | 6 | 126 | 1 | — |
| [05-PB](../first/05-PB.md) | 01248 | 01259 | 0519684723 | 94 | 6 | 4 | 1 | [05-LX](next/05-LX.md)、[05-LY](next/05-LY.md)、[05-RBN](next/05-RBN.md) |
| [06-KA](../first/06-KA.md) | 04678 | 02679 | 8942617503 | 96 | 6 | 4 | 1 | — |
| [07-KA](../first/07-KA.md) | 04568 | 03589 | 1264593078 | 96 | 6 | 4 | 1 | [07-LX](next/07-LX.md)、[07-LY](next/07-LY.md)、[07-MBN](next/07-MBN.md)、[07-MBV](next/07-MBV.md)、[07-MFN](next/07-MFN.md)、[07-MFV](next/07-MFV.md)、[07-MON](next/07-MON.md)、[07-MOV](next/07-MOV.md)、[07-RBN](next/07-RBN.md)、[07-RBV](next/07-RBV.md)、[07-RFN](next/07-RFN.md)、[07-RFV](next/07-RFV.md)、[07-RON](next/07-RON.md)、[07-ROV](next/07-ROV.md) |
| [08-CA](../first/08-CA.md) | 02345 | 01278 | 旁路 | 94 | 6 | 126 | 1 | — |
| [09-RA](../first/09-RA.md) | 04678 | 03679 | 3975104286 | 94 | 6 | 2 | 1 | [09-LX](next/09-LX.md)、[09-LY](next/09-LY.md)、[09-MBN](next/09-MBN.md)、[09-MBV](next/09-MBV.md)、[09-MFN](next/09-MFN.md)、[09-MFV](next/09-MFV.md)、[09-MON](next/09-MON.md)、[09-MOV](next/09-MOV.md)、[09-RBN](next/09-RBN.md)、[09-RBV](next/09-RBV.md)、[09-RFN](next/09-RFN.md)、[09-RFV](next/09-RFV.md)、[09-RON](next/09-RON.md)、[09-ROV](next/09-ROV.md) |
| [10-CB](../first/10-CB.md) | 02589 | 01458 | 旁路 | 92 | 6 | 126 | 6 | — |
| [11-PA](../first/11-PA.md) | 02569 | 04678 | 6103482759 | 94 | 6 | 2 | 1 | [11-LY](next/11-LY.md)、[11-MBN](next/11-MBN.md)、[11-MBV](next/11-MBV.md)、[11-MFN](next/11-MFN.md)、[11-MFV](next/11-MFV.md)、[11-MON](next/11-MON.md)、[11-MOV](next/11-MOV.md)、[11-RBV](next/11-RBV.md)、[11-RFV](next/11-RFV.md)、[11-ROV](next/11-ROV.md) |
| [12-KA](../first/12-KA.md) | 02679 | 01678 | 3057129846 | 96 | 6 | 4 | 2 | — |
| [13-KB](../first/13-KB.md) | 02469 | 02457 | 1369407258 | 96 | 6 | 3 | 1 | [13-LX](next/13-LX.md)、[13-MBN](next/13-MBN.md)、[13-MFN](next/13-MFN.md)、[13-MFV](next/13-MFV.md)、[13-MON](next/13-MON.md)、[13-RBN](next/13-RBN.md)、[13-RFN](next/13-RFN.md)、[13-RFV](next/13-RFV.md)、[13-RON](next/13-RON.md)、[13-ROV](next/13-ROV.md) |
| [14-FB](../first/14-FB.md) | 01245 | 02457 | 2503486197 | 94 | 6 | 2 | 1 | [14-LX](next/14-LX.md)、[14-MBN](next/14-MBN.md)、[14-MBV](next/14-MBV.md)、[14-MFN](next/14-MFN.md)、[14-MON](next/14-MON.md)、[14-MOV](next/14-MOV.md)、[14-RBN](next/14-RBN.md)、[14-RFN](next/14-RFN.md)、[14-RON](next/14-RON.md) |
| [15-CA](../first/15-CA.md) | 02479 | 03579 | 旁路 | 92 | 6 | 126 | 6 | — |
| [16-KB](../first/16-KB.md) | 03489 | 01467 | 4032579618 | 96 | 6 | 2 | 1 | [16-LX](next/16-LX.md)、[16-LY](next/16-LY.md)、[16-MBN](next/16-MBN.md)、[16-MBV](next/16-MBV.md)、[16-MFN](next/16-MFN.md)、[16-MFV](next/16-MFV.md)、[16-MON](next/16-MON.md)、[16-MOV](next/16-MOV.md)、[16-RBN](next/16-RBN.md)、[16-RBV](next/16-RBV.md)、[16-RFN](next/16-RFN.md)、[16-RFV](next/16-RFV.md)、[16-RON](next/16-RON.md)、[16-ROV](next/16-ROV.md) |
| [17-PA](../first/17-PA.md) | 02346 | 04679 | 6503824971 | 94 | 6 | 1 | 1 | [17-LX](next/17-LX.md)、[17-LY](next/17-LY.md)、[17-MBN](next/17-MBN.md)、[17-MBV](next/17-MBV.md)、[17-MFN](next/17-MFN.md)、[17-MFV](next/17-MFV.md)、[17-MON](next/17-MON.md)、[17-MOV](next/17-MOV.md)、[17-RBN](next/17-RBN.md)、[17-RBV](next/17-RBV.md)、[17-RFN](next/17-RFN.md)、[17-RFV](next/17-RFV.md)、[17-RON](next/17-RON.md)、[17-ROV](next/17-ROV.md) |
| [18-OA](../first/18-OA.md) | 02578 | 02358 | 1452087693 | 96 | 6 | 3 | 1 | [18-LX](next/18-LX.md)、[18-LY](next/18-LY.md)、[18-MBN](next/18-MBN.md)、[18-MBV](next/18-MBV.md)、[18-MFN](next/18-MFN.md)、[18-MFV](next/18-MFV.md)、[18-MON](next/18-MON.md)、[18-MOV](next/18-MOV.md)、[18-RBN](next/18-RBN.md)、[18-RBV](next/18-RBV.md)、[18-RFN](next/18-RFN.md)、[18-RFV](next/18-RFV.md)、[18-RON](next/18-RON.md)、[18-ROV](next/18-ROV.md) |

这里只给观察者一个更严格的历史检验。能压出原线甚至得分相同，也不能把一次假设性输入算成真的有过。
