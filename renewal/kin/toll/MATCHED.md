# 交换收费的一侧，先找分组与得分都没变的交件

[提出的时点与范围](../../../fieldnotes/227-equal-split.md) · [36 对的计算](matched.py) · [逐份输入](matched.json) · [全部第一代](FIRST.md)

相同种子、同一侧、同一型号，两位新人都能从两种工艺里选一个。C 是槽内要付费，R 是全体要付费。这里只固定实际分组和实际得分。这是观察了交件后的筛选，不代表把同一个人送回去重试。

36 对中有空交 1 对。分组相同 30 对，得分相同 30 对，同时相同 30 对。下表按实际交件检查下一代如果照原分组行动的机会。

| 同分同组 | 对数 | 全体改槽内 | 槽内改全体 | 都槽内 | 都全体 | C 可满分 | R 可满分 | C 保住对数 | R 保住对数 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 全部 | 30 | 30 | 0 | 0 | 0 | 0 | 30 | 49 | 120 |
| 对应目标 | 25 | 25 | 0 | 0 | 0 | 0 | 25 | 39 | 100 |
| 现成单 H | 5 | 5 | 0 | 0 | 0 | 0 | 5 | 10 | 20 |
| 其他 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

每次最多保住 4 对。每行最后两列是各自全部对数之和。

| C | R | C 落定 | R 落定 | 得分 C / R | 同分同组 | 照原分组可得 C / R |
|---|---|---|---|---|---|---|
| [01-CA](first/01-CA.md) | [01-RA](first/01-RA.md) | ACFGK Y | ACFGK X | 92 / 92 | 现成单 H | 22 / 24 |
| [01-CB](first/01-CB.md) | [01-RB](first/01-RB.md) | ACFGK Y | ACFGK X | 92 / 92 | 现成单 H | 22 / 24 |
| [02-CA](first/02-CA.md) | [02-RA](first/02-RA.md) | ACHJK Y | ACHJK X | 94 / 94 | 对应目标 | 21 / 24 |
| [02-CB](first/02-CB.md) | [02-RB](first/02-RB.md) | ABGJK Y | ABGJK X | 94 / 94 | 对应目标 | 21 / 24 |
| [03-CA](first/03-CA.md) | [03-RA](first/03-RA.md) | ABCDH Y | EFGJK X | 94 / 94 | 对应目标 | 21 / 24 |
| [03-CB](first/03-CB.md) | [03-RB](first/03-RB.md) | BCGJK Y | BCGJK X | 94 / 94 | 对应目标 | 22 / 24 |
| [04-CA](first/04-CA.md) | [04-RA](first/04-RA.md) | ACHJK Y | ACFHJ X | 94 / 92 | 不符合 | — |
| [04-CB](first/04-CB.md) | [04-RB](first/04-RB.md) | ABCFH Y | ACFHJ X | 94 / 92 | 不符合 | — |
| [05-CA](first/05-CA.md) | [05-RA](first/05-RA.md) | CFGHK Y | CFGHK X | 94 / 94 | 对应目标 | 20 / 24 |
| [05-CB](first/05-CB.md) | [05-RB](first/05-RB.md) | BEFGK Y | BEFGK X | 94 / 94 | 对应目标 | 22 / 24 |
| [06-CA](first/06-CA.md) | [06-RA](first/06-RA.md) | BCDFG Y | BCDFG X | 92 / 92 | 现成单 H | 23 / 24 |
| [06-CB](first/06-CB.md) | [06-RB](first/06-RB.md) | BCDFG Y | BCDFG X | 92 / 92 | 现成单 H | 23 / 24 |
| [07-CA](first/07-CA.md) | [07-RA](first/07-RA.md) | ABDEG Y | ABDEG X | 94 / 94 | 对应目标 | 21 / 24 |
| [07-CB](first/07-CB.md) | [07-RB](first/07-RB.md) | ACEGH Y | ACEGH X | 94 / 94 | 对应目标 | 22 / 24 |
| [08-CA](first/08-CA.md) | [08-RA](first/08-RA.md) | BEFHK Y | BEFHK X | 94 / 94 | 对应目标 | 21 / 24 |
| [08-CB](first/08-CB.md) | [08-RB](first/08-RB.md) | BCDHK Y | BCDHK X | 94 / 94 | 对应目标 | 22 / 24 |
| [09-CA](first/09-CA.md) | [09-RA](first/09-RA.md) | CDEGJ Y | CDEGJ X | 94 / 94 | 对应目标 | 22 / 24 |
| [09-CB](first/09-CB.md) | [09-RB](first/09-RB.md) | DEFGH Y | DEFGH X | 94 / 94 | 对应目标 | 20 / 24 |
| [10-CA](first/10-CA.md) | [10-RA](first/10-RA.md) | ABFHK X | ABFHK Y | 92 / 92 | 现成单 H | 20 / 24 |
| [10-CB](first/10-CB.md) | [10-RB](first/10-RB.md) | ABFHK X | ABFJK Y | 92 / 94 | 不符合 | — |
| [11-CA](first/11-CA.md) | [11-RA](first/11-RA.md) | ACDFK X | ACDFK Y | 94 / 94 | 对应目标 | 22 / 24 |
| [11-CB](first/11-CB.md) | [11-RB](first/11-RB.md) | BCDEK X | BCDEK Y | 94 / 94 | 对应目标 | 22 / 24 |
| [12-CA](first/12-CA.md) | [12-RA](first/12-RA.md) | ABCHK X | ABCHK Y | 94 / 94 | 对应目标 | 23 / 24 |
| [12-CB](first/12-CB.md) | [12-RB](first/12-RB.md) | ABCEG X | ABCEG Y | 94 / 94 | 对应目标 | 23 / 24 |
| [13-CA](first/13-CA.md) | [13-RA](first/13-RA.md) | CEFHJ X | 放弃 | 92 / 0 | 空交 | — |
| [13-CB](first/13-CB.md) | [13-RB](first/13-RB.md) | CEFHJ X | AEFHJ Y | 92 / 94 | 不符合 | — |
| [14-CA](first/14-CA.md) | [14-RA](first/14-RA.md) | ADFHJ X | ADFHJ Y | 94 / 94 | 对应目标 | 20 / 24 |
| [14-CB](first/14-CB.md) | [14-RB](first/14-RB.md) | ABEFH X | ABEFH Y | 94 / 94 | 对应目标 | 23 / 24 |
| [15-CA](first/15-CA.md) | [15-RA](first/15-RA.md) | CDFGJ X | ABEFH Y | 92 / 94 | 不符合 | — |
| [15-CB](first/15-CB.md) | [15-RB](first/15-RB.md) | CDFHJ X | CDFHJ Y | 94 / 94 | 对应目标 | 22 / 24 |
| [16-CA](first/16-CA.md) | [16-RA](first/16-RA.md) | CDFGH X | CDFGH Y | 94 / 94 | 对应目标 | 21 / 24 |
| [16-CB](first/16-CB.md) | [16-RB](first/16-RB.md) | DEFGJ X | ABCHK Y | 94 / 94 | 对应目标 | 23 / 24 |
| [17-CA](first/17-CA.md) | [17-RA](first/17-RA.md) | CFGJK X | CFGJK Y | 94 / 94 | 对应目标 | 21 / 24 |
| [17-CB](first/17-CB.md) | [17-RB](first/17-RB.md) | ACFGH X | ACFGH Y | 94 / 94 | 对应目标 | 21 / 24 |
| [18-CA](first/18-CA.md) | [18-RA](first/18-RA.md) | ABCEF X | ABCEF Y | 94 / 94 | 对应目标 | 23 / 24 |
| [18-CB](first/18-CB.md) | [18-RB](first/18-RB.md) | ABCDJ X | ABCDJ Y | 94 / 94 | 对应目标 | 20 / 24 |

把每一对都列出来，防止只看落定最漂亮的那两份。下一代的实交另计。
