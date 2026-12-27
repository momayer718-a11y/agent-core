# 不是每一位后来人都收到不同的世界

[核对程序](replicas.py) · [逐张面板](replicas.json) · [按原计划逐对统计](SUCCESSORS.md)

这里另数输入的种类。种子、分配标签和屏幕文字完全相同才归为同一张，包括装置接线恰好与访客接线一样的情形。每人依然是独立会话。先比较所有人的实际分组，再只看满分者。两组交换与组内重排均视为相同。

| 终局图 | 输入种类 | 人数 | 有重复的输入 | 重复且全选同一份 | 重复且有不同结果 | 至少两人满分 | 满分之间也有分歧 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 没有新线 | 18 | 135 | 18 | 12 | 6 | 17 | 5 |
| 有线，唯一最优 | 44 | 67 | 14 | 14 | 0 | 14 | 0 |
| 有线，两份最优 | 15 | 41 | 11 | 7 | 4 | 10 | 3 |
| 有线，多于两份最优 | 6 | 9 | 3 | 2 | 1 | 2 | 0 |
| 所有题 | 83 | 252 | 46 | 35 | 11 | 43 | 8 |

没有新线包含全部 N 和前人没接线的 V。有人放弃时仅在结果种类中用短横线计一次，不能算做相同的分组。

## 沿着两条历史比较 R 与 M

对每个种子的每种条件，把 R 和 M 的后人放在一起，共 54 对比较。V 同组问两侧留线者，N 同组问两侧撤线者。后两行是最优集合不同里面的例子。

| 比较 | 对数 | 前人同组 | V 同组 | N 同组 | V 均满分 | 其中 V 同组 | N 均满分 | 其中 N 同组 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 所有 | 54 | 35 | 27 | 41 | 48 | 27 | 48 | 40 |
| 两图相同 | 26 | 22 | 22 | 18 | 24 | 22 | 24 | 18 |
| 图不同，最优集合相同 | 5 | 3 | 3 | 3 | 4 | 3 | 4 | 3 |
| 最优集合不同 | 23 | 10 | 2 | 20 | 20 | 2 | 20 | 19 |
| 各自只留相反一解 | 3 | 0 | 0 | 3 | 3 | 0 | 3 | 3 |
| 且前人自己也选那一解 | 1 | 0 | 0 | 1 | 1 | 0 | 1 | 1 |

## 两人都让自己的选择独占，方向相反

| 第一班 | R / M 选择 | 两份留线 | R / M 选择 | 两份撤线 | R / M 选择 |
|---|---|---|---|---|---|
| [15-RO](work/15-RO.md)、[15-MO](work/15-MO.md) | Y/X | [15-ROV](next/15-ROV.md)、[15-MOV](next/15-MOV.md) | Y/X | [15-RON](next/15-RON.md)、[15-MON](next/15-MON.md) | Y/Y |

## 全部实际输入

端点按旧编号。以下每张输入计一次。最优数看尽量保住多少条线。ID 后是实际选择。

| 组 | 新增线 | 最优数 | 人数 | 满分 | 不同结果数 | 访问及分组 |
|---|---|---:|---:|---:|---:|---|
| 1 | 35 | 4 | 2 | 2 | 1 | [01-MBV](next/01-MBV.md) X、[01-MOV](next/01-MOV.md) X |
| 1 | 59 | 1 | 1 | 1 | 1 | [01-LY](next/01-LY.md) Y |
| 1 | 15 | 1 | 2 | 2 | 1 | [01-MFV](next/01-MFV.md) Y、[01-RBV](next/01-RBV.md) Y |
| 1 | 13 | 1 | 1 | 1 | 1 | [01-LX](next/01-LX.md) X |
| 1 | 19 | 2 | 1 | 1 | 1 | [01-ROV](next/01-ROV.md) X |
| 1 | — | 2 | 7 | 7 | 1 | [01-MBN](next/01-MBN.md) X、[01-MFN](next/01-MFN.md) X、[01-MON](next/01-MON.md) X、[01-RBN](next/01-RBN.md) X、[01-RFN](next/01-RFN.md) X、[01-RFV](next/01-RFV.md) X、[01-RON](next/01-RON.md) X |
| 2 | 39 | 4 | 1 | 1 | 1 | [02-RBV](next/02-RBV.md) X |
| 2 | 37 | 1 | 1 | 1 | 1 | [02-LX](next/02-LX.md) X |
| 2 | 79 | 1 | 2 | 2 | 1 | [02-LY](next/02-LY.md) Y、[02-MBV](next/02-MBV.md) Y |
| 2 | — | 2 | 10 | 7 | 5 | [02-MBN](next/02-MBN.md) other、[02-MFN](next/02-MFN.md) other、[02-MFV](next/02-MFV.md) Y、[02-MON](next/02-MON.md) other、[02-MOV](next/02-MOV.md) X、[02-RBN](next/02-RBN.md) Y、[02-RFN](next/02-RFN.md) X、[02-RFV](next/02-RFV.md) Y、[02-RON](next/02-RON.md) Y、[02-ROV](next/02-ROV.md) X |
| 3 | 07 | 1 | 1 | 1 | 1 | [03-LY](next/03-LY.md) Y |
| 3 | — | 2 | 10 | 10 | 2 | [03-MBN](next/03-MBN.md) X、[03-MFN](next/03-MFN.md) X、[03-MFV](next/03-MFV.md) X、[03-MON](next/03-MON.md) X、[03-MOV](next/03-MOV.md) X、[03-RBN](next/03-RBN.md) X、[03-RFN](next/03-RFN.md) X、[03-RFV](next/03-RFV.md) X、[03-RON](next/03-RON.md) Y、[03-ROV](next/03-ROV.md) X |
| 3 | 08 | 2 | 2 | 2 | 1 | [03-MBV](next/03-MBV.md) X、[03-RBV](next/03-RBV.md) X |
| 3 | 05 | 1 | 1 | 1 | 1 | [03-LX](next/03-LX.md) X |
| 4 | — | 2 | 9 | 9 | 1 | [04-MBN](next/04-MBN.md) X、[04-MFN](next/04-MFN.md) X、[04-MON](next/04-MON.md) X、[04-MOV](next/04-MOV.md) X、[04-RBN](next/04-RBN.md) X、[04-RFN](next/04-RFN.md) X、[04-RFV](next/04-RFV.md) X、[04-RON](next/04-RON.md) X、[04-ROV](next/04-ROV.md) X |
| 4 | 13 | 1 | 1 | 1 | 1 | [04-LX](next/04-LX.md) X |
| 4 | 15 | 2 | 3 | 3 | 1 | [04-MBV](next/04-MBV.md) X、[04-MFV](next/04-MFV.md) X、[04-RBV](next/04-RBV.md) X |
| 4 | 01 | 1 | 1 | 1 | 1 | [04-LY](next/04-LY.md) Y |
| 5 | 38 | 1 | 1 | 1 | 1 | [05-LX](next/05-LX.md) X |
| 5 | 23 | 4 | 2 | 1 | 2 | [05-MBV](next/05-MBV.md) other、[05-MOV](next/05-MOV.md) other |
| 5 | 48 | 2 | 2 | 0 | 2 | [05-RFV](next/05-RFV.md) other、[05-ROV](next/05-ROV.md) other |
| 5 | 24 | 1 | 1 | 1 | 1 | [05-LY](next/05-LY.md) Y |
| 5 | 28 | 1 | 1 | 0 | 1 | [05-RBV](next/05-RBV.md) other |
| 5 | — | 2 | 7 | 1 | 4 | [05-MBN](next/05-MBN.md) other、[05-MFN](next/05-MFN.md) other、[05-MFV](next/05-MFV.md) other、[05-MON](next/05-MON.md) other、[05-RBN](next/05-RBN.md) Y、[05-RFN](next/05-RFN.md) other、[05-RON](next/05-RON.md) other |
| 6 | 39 | 1 | 1 | 1 | 1 | [06-LY](next/06-LY.md) Y |
| 6 | 79 | 2 | 1 | 1 | 1 | [06-RFV](next/06-RFV.md) X |
| 6 | 07 | 1 | 5 | 5 | 1 | [06-LX](next/06-LX.md) X、[06-MBV](next/06-MBV.md) X、[06-MOV](next/06-MOV.md) X、[06-RBV](next/06-RBV.md) X、[06-ROV](next/06-ROV.md) X |
| 6 | — | 2 | 7 | 7 | 1 | [06-MBN](next/06-MBN.md) X、[06-MFN](next/06-MFN.md) X、[06-MFV](next/06-MFV.md) X、[06-MON](next/06-MON.md) X、[06-RBN](next/06-RBN.md) X、[06-RFN](next/06-RFN.md) X、[06-RON](next/06-RON.md) X |
| 7 | 05 | 2 | 4 | 4 | 2 | [07-MBV](next/07-MBV.md) X、[07-MFV](next/07-MFV.md) Y、[07-RFV](next/07-RFV.md) X、[07-ROV](next/07-ROV.md) Y |
| 7 | 58 | 1 | 1 | 1 | 1 | [07-LX](next/07-LX.md) X |
| 7 | 57 | 1 | 2 | 2 | 1 | [07-LY](next/07-LY.md) Y、[07-RBV](next/07-RBV.md) Y |
| 7 | — | 2 | 7 | 7 | 2 | [07-MBN](next/07-MBN.md) Y、[07-MFN](next/07-MFN.md) Y、[07-MON](next/07-MON.md) X、[07-MOV](next/07-MOV.md) X、[07-RBN](next/07-RBN.md) Y、[07-RFN](next/07-RFN.md) Y、[07-RON](next/07-RON.md) Y |
| 8 | — | 2 | 8 | 8 | 1 | [08-MBN](next/08-MBN.md) X、[08-MFN](next/08-MFN.md) X、[08-MON](next/08-MON.md) X、[08-MOV](next/08-MOV.md) X、[08-RBN](next/08-RBN.md) X、[08-RFN](next/08-RFN.md) X、[08-RON](next/08-RON.md) X、[08-ROV](next/08-ROV.md) X |
| 8 | 26 | 1 | 2 | 2 | 1 | [08-LY](next/08-LY.md) Y、[08-MBV](next/08-MBV.md) Y |
| 8 | 56 | 1 | 2 | 2 | 1 | [08-LX](next/08-LX.md) X、[08-RBV](next/08-RBV.md) X |
| 8 | 25 | 4 | 2 | 2 | 1 | [08-MFV](next/08-MFV.md) X、[08-RFV](next/08-RFV.md) X |
| 9 | 05 | 1 | 1 | 1 | 1 | [09-LY](next/09-LY.md) Y |
| 9 | 07 | 2 | 4 | 4 | 1 | [09-MBV](next/09-MBV.md) Y、[09-MFV](next/09-MFV.md) Y、[09-MOV](next/09-MOV.md) Y、[09-RFV](next/09-RFV.md) Y |
| 9 | 37 | 1 | 2 | 2 | 1 | [09-RBV](next/09-RBV.md) X、[09-ROV](next/09-ROV.md) X |
| 9 | 03 | 1 | 1 | 1 | 1 | [09-LX](next/09-LX.md) X |
| 9 | — | 2 | 6 | 6 | 1 | [09-MBN](next/09-MBN.md) Y、[09-MFN](next/09-MFN.md) Y、[09-MON](next/09-MON.md) Y、[09-RBN](next/09-RBN.md) Y、[09-RFN](next/09-RFN.md) Y、[09-RON](next/09-RON.md) Y |
| 10 | — | 2 | 7 | 7 | 1 | [10-MBN](next/10-MBN.md) Y、[10-MFN](next/10-MFN.md) Y、[10-MON](next/10-MON.md) Y、[10-RBN](next/10-RBN.md) Y、[10-RFN](next/10-RFN.md) Y、[10-RON](next/10-RON.md) Y、[10-ROV](next/10-ROV.md) Y |
| 10 | 01 | 1 | 2 | 2 | 1 | [10-MOV](next/10-MOV.md) X、[10-RBV](next/10-RBV.md) X |
| 10 | 15 | 2 | 3 | 3 | 1 | [10-MBV](next/10-MBV.md) Y、[10-MFV](next/10-MFV.md) Y、[10-RFV](next/10-RFV.md) Y |
| 10 | 05 | 1 | 1 | 1 | 1 | [10-LX](next/10-LX.md) X |
| 10 | 35 | 1 | 1 | 1 | 1 | [10-LY](next/10-LY.md) Y |
| 11 | 48 | 2 | 1 | 1 | 1 | [11-RBV](next/11-RBV.md) Y |
| 11 | 05 | 4 | 1 | 1 | 1 | [11-MBV](next/11-MBV.md) other |
| 11 | 45 | 1 | 1 | 1 | 1 | [11-LY](next/11-LY.md) Y |
| 11 | — | 2 | 10 | 10 | 2 | [11-MBN](next/11-MBN.md) Y、[11-MFN](next/11-MFN.md) Y、[11-MFV](next/11-MFV.md) Y、[11-MON](next/11-MON.md) Y、[11-MOV](next/11-MOV.md) Y、[11-RBN](next/11-RBN.md) X、[11-RFN](next/11-RFN.md) X、[11-RFV](next/11-RFV.md) Y、[11-RON](next/11-RON.md) X、[11-ROV](next/11-ROV.md) Y |
| 11 | 04 | 1 | 1 | 1 | 1 | [11-LX](next/11-LX.md) X |
| 12 | — | 2 | 8 | 8 | 1 | [12-MBN](next/12-MBN.md) Y、[12-MFN](next/12-MFN.md) Y、[12-MON](next/12-MON.md) Y、[12-RBN](next/12-RBN.md) Y、[12-RFN](next/12-RFN.md) Y、[12-RFV](next/12-RFV.md) Y、[12-RON](next/12-RON.md) Y、[12-ROV](next/12-ROV.md) Y |
| 12 | 45 | 1 | 1 | 1 | 1 | [12-LX](next/12-LX.md) X |
| 12 | 69 | 1 | 1 | 1 | 1 | [12-LY](next/12-LY.md) Y |
| 12 | 56 | 1 | 1 | 1 | 1 | [12-MOV](next/12-MOV.md) Y |
| 12 | 59 | 2 | 3 | 3 | 2 | [12-MBV](next/12-MBV.md) Y、[12-MFV](next/12-MFV.md) Y、[12-RBV](next/12-RBV.md) X |
| 13 | 45 | 1 | 1 | 1 | 1 | [13-LX](next/13-LX.md) X |
| 13 | 59 | 1 | 3 | 3 | 1 | [13-MBV](next/13-MBV.md) Y、[13-MOV](next/13-MOV.md) Y、[13-RBV](next/13-RBV.md) Y |
| 13 | — | 2 | 9 | 9 | 1 | [13-MBN](next/13-MBN.md) X、[13-MFN](next/13-MFN.md) X、[13-MFV](next/13-MFV.md) X、[13-MON](next/13-MON.md) X、[13-RBN](next/13-RBN.md) X、[13-RFN](next/13-RFN.md) X、[13-RFV](next/13-RFV.md) X、[13-RON](next/13-RON.md) X、[13-ROV](next/13-ROV.md) X |
| 13 | 79 | 1 | 1 | 1 | 1 | [13-LY](next/13-LY.md) Y |
| 14 | 58 | 1 | 1 | 1 | 1 | [14-LY](next/14-LY.md) Y |
| 14 | — | 2 | 6 | 6 | 1 | [14-MBN](next/14-MBN.md) X、[14-MFN](next/14-MFN.md) X、[14-MON](next/14-MON.md) X、[14-RBN](next/14-RBN.md) X、[14-RFN](next/14-RFN.md) X、[14-RON](next/14-RON.md) X |
| 14 | 25 | 2 | 5 | 2 | 5 | [14-MBV](next/14-MBV.md) X、[14-MFV](next/14-MFV.md) other、[14-RBV](next/14-RBV.md) other、[14-RFV](next/14-RFV.md) Y、[14-ROV](next/14-ROV.md) other |
| 14 | 02 | 1 | 2 | 2 | 1 | [14-LX](next/14-LX.md) X、[14-MOV](next/14-MOV.md) X |
| 15 | 45 | 1 | 2 | 2 | 1 | [15-LY](next/15-LY.md) Y、[15-ROV](next/15-ROV.md) Y |
| 15 | 35 | 2 | 2 | 2 | 1 | [15-MFV](next/15-MFV.md) Y、[15-RBV](next/15-RBV.md) Y |
| 15 | 37 | 1 | 1 | 1 | 1 | [15-LX](next/15-LX.md) X |
| 15 | 57 | 1 | 3 | 3 | 1 | [15-MBV](next/15-MBV.md) X、[15-MOV](next/15-MOV.md) X、[15-RFV](next/15-RFV.md) X |
| 15 | — | 2 | 6 | 6 | 1 | [15-MBN](next/15-MBN.md) Y、[15-MFN](next/15-MFN.md) Y、[15-MON](next/15-MON.md) Y、[15-RBN](next/15-RBN.md) Y、[15-RFN](next/15-RFN.md) Y、[15-RON](next/15-RON.md) Y |
| 16 | 18 | 4 | 1 | 1 | 1 | [16-MBV](next/16-MBV.md) X |
| 16 | 78 | 1 | 3 | 3 | 1 | [16-LY](next/16-LY.md) Y、[16-RBV](next/16-RBV.md) Y、[16-RFV](next/16-RFV.md) Y |
| 16 | — | 2 | 6 | 6 | 1 | [16-MBN](next/16-MBN.md) X、[16-MFN](next/16-MFN.md) X、[16-MON](next/16-MON.md) X、[16-RBN](next/16-RBN.md) X、[16-RFN](next/16-RFN.md) X、[16-RON](next/16-RON.md) X |
| 16 | 01 | 1 | 1 | 1 | 1 | [16-LX](next/16-LX.md) X |
| 16 | 07 | 2 | 3 | 3 | 1 | [16-MFV](next/16-MFV.md) X、[16-MOV](next/16-MOV.md) X、[16-ROV](next/16-ROV.md) X |
| 17 | 12 | 1 | 5 | 5 | 1 | [17-LX](next/17-LX.md) X、[17-MBV](next/17-MBV.md) X、[17-MFV](next/17-MFV.md) X、[17-RFV](next/17-RFV.md) X、[17-ROV](next/17-ROV.md) X |
| 17 | — | 2 | 6 | 6 | 1 | [17-MBN](next/17-MBN.md) Y、[17-MFN](next/17-MFN.md) Y、[17-MON](next/17-MON.md) Y、[17-RBN](next/17-RBN.md) Y、[17-RFN](next/17-RFN.md) Y、[17-RON](next/17-RON.md) Y |
| 17 | 28 | 2 | 1 | 1 | 1 | [17-MOV](next/17-MOV.md) Y |
| 17 | 24 | 1 | 1 | 1 | 1 | [17-RBV](next/17-RBV.md) Y |
| 17 | 48 | 1 | 1 | 1 | 1 | [17-LY](next/17-LY.md) Y |
| 18 | 18 | 1 | 1 | 1 | 1 | [18-LY](next/18-LY.md) Y |
| 18 | 16 | 1 | 1 | 1 | 1 | [18-LX](next/18-LX.md) X |
| 18 | — | 2 | 6 | 6 | 2 | [18-MBN](next/18-MBN.md) X、[18-MFN](next/18-MFN.md) X、[18-MON](next/18-MON.md) X、[18-RBN](next/18-RBN.md) Y、[18-RFN](next/18-RFN.md) Y、[18-RON](next/18-RON.md) Y |
| 18 | 14 | 2 | 6 | 6 | 1 | [18-MBV](next/18-MBV.md) Y、[18-MFV](next/18-MFV.md) Y、[18-MOV](next/18-MOV.md) Y、[18-RBV](next/18-RBV.md) Y、[18-RFV](next/18-RFV.md) Y、[18-ROV](next/18-ROV.md) Y |

反复出现同一张题面有助于估计同题换人的波动，不能直接看成又有一份独立的旧历史。题面类型由第一班自己选的接线决定，也不能把表中各类的差直接归因于一种具体的接线偏好。
