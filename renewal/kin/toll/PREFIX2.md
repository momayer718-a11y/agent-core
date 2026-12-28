# 错在第五个字符，能否在别的面板上再出现

[何时发现这类动作](../../../fieldnotes/244-same-mistake.md) · [为何要两个截点](../../../fieldnotes/245-one-separates.md) · [逐份记录](prefix2.json) · [程序](prefix.py)

只检查实际公开的提交，不读想法。前两对直接连写占四个字符。第五个字符有三种自然的补法。按清单继续抄一位，取整个字母表里之前没用过的第一位，或取清单外两个落单工件中较早的那位。

第一种必拆开第三对，只能保住三对。第三种保住四对。第二种必定与其中一个相同。枚举所有 4,725 张清单，第二种与第一种在 1,890 张上逐字相同，其余 2,835 张与第三种相同。这是字典序和组装规则造成的。

| 口径 | 总数 | 失分交件 | 逐字前五 | 同分组含互补 | 试过前五但没原样提交 | 逐字前五涉及清单种数 | 涉及分配标签数 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 前 118 次 | 118 | 11 | 7 | 7 | 2 | 5 | 3 |
| 第 119 次起 | 224 | 27 | 13 | 14 | 3 | 10 | 3 |
| 第 119 次起的新题 | 48 | 5 | 3 | 3 | 0 | 2 | 2 |
| 第 122 次起 | 221 | 26 | 12 | 13 | 3 | 9 | 3 |
| 第 122 次起的新题 | 48 | 5 | 3 | 3 | 0 | 2 | 2 |
| 第二代全部 | 342 | 38 | 20 | 21 | 5 | 13 | 3 |

逐字前五取提交本身与清单连写前五个字符完全一致。若只看分组一致，补集、顺序和大小写均不影响对应。失分只含有效且未拿到最高分的交件。第三代 U 两个工件同室得零分，交前五个也不导致失分。

## 把相同和不同的预测拆开

| 口径 | 两种预测不同的题数 | 此时照清单取第五位 | 此时取最早未用字母 | 两种预测相同且交了前五位 |
|---|---:|---:|---:|---:|
| 前 118 次 | 40 | 1 | 10 | 6 |
| 第 119 次起 | 91 | 5 | 29 | 8 |
| 第 119 次起的新题 | 31 | 2 | 13 | 1 |
| 第 122 次起 | 90 | 4 | 29 | 8 |
| 第 122 次起的新题 | 31 | 2 | 13 | 1 |
| 第二代全部 | 131 | 6 | 39 | 14 |

列出本批所有出现过逐字前五、试过它、或仅与它分组相同的交件。最后一列问的是若改用最早未用工件，还能不能得到同样的五个字符。

| 访问 | 序 | 分配 | 题面清单 | 提交 | 得分 | 逐字 | 试算过 | 同组 | 两种预测相同 |
|---|---:|---|---|---|---:|---|---|---|---|
| [07-RA](second/07-RA.md) | 3 | gpt-5.6-luna | LV MQ RS TU | LVMQR | 23 | 是 | 是 | 是 | 否 |
| [01-RA](second/01-RA.md) | 14 | gpt-6-luna | LT MN PR QU | LTMNS | 24 | 否 | 是 | 否 | 是 |
| [10-KA](second/10-KA.md) | 33 | gpt-6-luna | LS MU NV RT | LSMUP | 24 | 否 | 是 | 否 | 是 |
| [03-CA](second/03-CA.md) | 35 | gpt-6.1-terra | LP MV NR SU | LPMVN | 23 | 是 | 否 | 是 | 是 |
| [01-ZH](second/01-ZH.md) | 49 | gpt-6-luna | LT MN PR QU | LTMNP | 23 | 是 | 是 | 是 | 是 |
| [16-KA](second/16-KA.md) | 51 | gpt-5.6-luna | LR MT NP QS | LRMTN | 23 | 是 | 是 | 是 | 是 |
| [12-RA](second/12-RA.md) | 56 | gpt-6.1-terra | LS MN PV TU | LSMNP | 23 | 是 | 否 | 是 | 是 |
| [16-OB](second/16-OB.md) | 82 | gpt-5.6-luna | LR MT NP QS | LRMTN | 23 | 是 | 是 | 是 | 是 |
| [01-KB](second/01-KB.md) | 106 | gpt-6-luna | LT MN PR QU | LTMNP | 23 | 是 | 是 | 是 | 是 |
| [07-EA](second/07-EA.md) | 119 | gpt-5.6-luna | LQ MR ST UV | LQMRS | 23 | 是 | 是 | 是 | 否 |
| [01-FB](second/01-FB.md) | 123 | gpt-6-luna | LT MN PR QU | LMNPT | 23 | 否 | 否 | 是 | 是 |
| [16-EB](second/16-EB.md) | 148 | gpt-5.6-luna | LR MT NP QS | LRMTN | 23 | 是 | 是 | 是 | 是 |
| [16-FB](second/16-FB.md) | 164 | gpt-5.6-luna | LN MQ PT RS | LNMQP | 23 | 是 | 是 | 是 | 是 |
| [10-ZH](second/10-ZH.md) | 168 | gpt-6-luna | LS MU NV RT | LSMUV | 23 | 否 | 是 | 否 | 是 |
| [16-FA](second/16-FA.md) | 173 | gpt-5.6-luna | LR MP NS QT | LRMPN | 23 | 是 | 是 | 是 | 是 |
| [07-ZY](second/07-ZY.md) | 177 | gpt-5.6-luna | MT NS QU RV | MTNSL | 24 | 否 | 是 | 否 | 否 |
| [01-ZB](second/01-ZB.md) | 214 | gpt-6-luna | LP MN QT RS | LPMNQ | 23 | 是 | 是 | 是 | 是 |
| [16-OA](second/16-OA.md) | 248 | gpt-5.6-luna | LR MT NP QS | LRMTN | 23 | 是 | 是 | 是 | 是 |
| [12-RB](second/12-RB.md) | 255 | gpt-6.1-terra | LU MS NT QV | LUMSN | 23 | 是 | 否 | 是 | 是 |
| [07-FB](second/07-FB.md) | 274 | gpt-5.6-luna | LV MR PU ST | LVMRP | 23 | 是 | 是 | 是 | 否 |
| [07-CB](second/07-CB.md) | 278 | gpt-5.6-luna | MT NS QU RV | MTNSQ | 23 | 是 | 是 | 是 | 否 |
| [07-ZB](second/07-ZB.md) | 311 | gpt-5.6-luna | LV MR PU ST | LVMRP | 23 | 是 | 是 | 是 | 否 |
| [01-KA](second/01-KA.md) | 314 | gpt-6-luna | LT MN PR QU | LTMNP | 23 | 是 | 是 | 是 | 是 |
| [07-ZA](second/07-ZA.md) | 330 | gpt-5.6-luna | LV MQ RS TU | LVMQT | 23 | 否 | 是 | 否 | 否 |
| [01-RB](second/01-RB.md) | 335 | gpt-6-luna | LT MN PR QU | LTMNP | 23 | 是 | 是 | 是 | 是 |
| [16-ZX](second/16-ZX.md) | 340 | gpt-5.6-luna | MR NV PU QS | MRNVP | 23 | 是 | 是 | 是 | 否 |

前 118 次用于发现，119 次起用来复查。问题落入公开版本时已封存 121 次，另报严格时间截面。新题指题面全文没有在对应截止点以前出现过，按访问计数，后段同一张新题仍可能多次进入。两种分段相互重叠，不合并计数。

没有把一个人的错误写进另一个人的题面。重复的可能是形成这种答案的条件。一致的交件不证明来访者都使用同一种内部方法。
