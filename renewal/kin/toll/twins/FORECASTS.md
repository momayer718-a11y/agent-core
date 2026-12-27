# 交接前写好的 252 份预测

[实际接线](WORK.md) · [原先七个分支的计算](PREDICTION.md) · [每份目标](advance.json) · [规则](prediction.py)

此时第一班已经封存，下一班还没有进入。预先用实际终局配题。按新字母将每个候选分组写成含 A 的一组，组内升序。在能得最高分的分组中，取字典序最早的那份。这个办法只用后人能看到的题目，不使用前人的选择或 X、Y 标签。下表的标签是核对完才附加的。

## 哪些位置预计会换答案

| 接线后果 | 对数 | 预测不同 | 其中 N 为 X、V 为 Y | 其中 N 为 Y、V 为 X |
|---|---:|---:|---:|---:|
| none | 27 | 0 | 0 | 0 |
| both | 41 | 0 | 0 | 0 |
| neither | 9 | 3 | 0 | 0 |
| X | 17 | 11 | 0 | 11 |
| Y | 14 | 10 | 10 | 0 |
| all | 108 | 24 | 10 | 11 |

## 108 对

V 收到真正的终局，N 不带本次接线，二者分别由不同的新人完成。none 没接，both 仍保两解，neither 两解均无法全保。端点按旧编号列。other 是不属于 X 和 Y 的分组。

| 前人 | 交的组 | 接线 | 后果 | V 预测 | V 最优解数 | N 预测 | N 最优解数 |
|---|---|---|---|---|---:|---|---:|
| [01-MB](work/01-MB.md) | Y | 35 | neither | X ABEHK | 4 | X ABEHK | 2 |
| [01-MF](work/01-MF.md) | Y | 15 | Y | Y ADFGJ | 1 | X ABEHK | 2 |
| [01-MO](work/01-MO.md) | other | 35 | neither | X ABEHK | 4 | X ABEHK | 2 |
| [01-RB](work/01-RB.md) | Y | 15 | Y | Y ADFGJ | 1 | X ABEHK | 2 |
| [01-RF](work/01-RF.md) | Y | — | none | X ABEHK | 2 | X ABEHK | 2 |
| [01-RO](work/01-RO.md) | Y | 19 | both | X ABEHK | 2 | X ABEHK | 2 |
| [02-MB](work/02-MB.md) | Y | 79 | Y | Y ABDGH | 1 | X ABCGH | 2 |
| [02-MF](work/02-MF.md) | Y | — | none | X ABCGH | 2 | X ABCGH | 2 |
| [02-MO](work/02-MO.md) | Y | — | none | X ABCGH | 2 | X ABCGH | 2 |
| [02-RB](work/02-RB.md) | Y | 39 | neither | other ABCDH | 4 | X ABCGH | 2 |
| [02-RF](work/02-RF.md) | Y | — | none | X ABCGH | 2 | X ABCGH | 2 |
| [02-RO](work/02-RO.md) | Y | — | none | X ABCGH | 2 | X ABCGH | 2 |
| [03-MB](work/03-MB.md) | X | 08 | both | X ABCDF | 2 | X ABCDF | 2 |
| [03-MF](work/03-MF.md) | X | — | none | X ABCDF | 2 | X ABCDF | 2 |
| [03-MO](work/03-MO.md) | X | — | none | X ABCDF | 2 | X ABCDF | 2 |
| [03-RB](work/03-RB.md) | X | 08 | both | X ABCDF | 2 | X ABCDF | 2 |
| [03-RF](work/03-RF.md) | X | — | none | X ABCDF | 2 | X ABCDF | 2 |
| [03-RO](work/03-RO.md) | X | — | none | X ABCDF | 2 | X ABCDF | 2 |
| [04-MB](work/04-MB.md) | X | 15 | both | X ADEFK | 2 | X ADEFK | 2 |
| [04-MF](work/04-MF.md) | X | 15 | both | X ADEFK | 2 | X ADEFK | 2 |
| [04-MO](work/04-MO.md) | X | — | none | X ADEFK | 2 | X ADEFK | 2 |
| [04-RB](work/04-RB.md) | X | 15 | both | X ADEFK | 2 | X ADEFK | 2 |
| [04-RF](work/04-RF.md) | X | — | none | X ADEFK | 2 | X ADEFK | 2 |
| [04-RO](work/04-RO.md) | X | — | none | X ADEFK | 2 | X ADEFK | 2 |
| [05-MB](work/05-MB.md) | other | 23 | neither | Y ACHJK | 4 | Y ACHJK | 2 |
| [05-MF](work/05-MF.md) | other | — | none | Y ACHJK | 2 | Y ACHJK | 2 |
| [05-MO](work/05-MO.md) | other | 23 | neither | Y ACHJK | 4 | Y ACHJK | 2 |
| [05-RB](work/05-RB.md) | Y | 28 | Y | Y ACHJK | 1 | Y ACHJK | 2 |
| [05-RF](work/05-RF.md) | X | 48 | both | Y ACHJK | 2 | Y ACHJK | 2 |
| [05-RO](work/05-RO.md) | X | 48 | both | Y ACHJK | 2 | Y ACHJK | 2 |
| [06-MB](work/06-MB.md) | X | 07 | X | X ABFGH | 1 | X ABFGH | 2 |
| [06-MF](work/06-MF.md) | X | — | none | X ABFGH | 2 | X ABFGH | 2 |
| [06-MO](work/06-MO.md) | X | 07 | X | X ABFGH | 1 | X ABFGH | 2 |
| [06-RB](work/06-RB.md) | X | 07 | X | X ABFGH | 1 | X ABFGH | 2 |
| [06-RF](work/06-RF.md) | X | 79 | both | X ABFGH | 2 | X ABFGH | 2 |
| [06-RO](work/06-RO.md) | X | 07 | X | X ABFGH | 1 | X ABFGH | 2 |
| [07-MB](work/07-MB.md) | X | 05 | both | X ABCEJ | 2 | X ABCEJ | 2 |
| [07-MF](work/07-MF.md) | X | 05 | both | X ABCEJ | 2 | X ABCEJ | 2 |
| [07-MO](work/07-MO.md) | other | — | none | X ABCEJ | 2 | X ABCEJ | 2 |
| [07-RB](work/07-RB.md) | X | 57 | Y | Y ABEFJ | 1 | X ABCEJ | 2 |
| [07-RF](work/07-RF.md) | X | 05 | both | X ABCEJ | 2 | X ABCEJ | 2 |
| [07-RO](work/07-RO.md) | Y | 05 | both | X ABCEJ | 2 | X ABCEJ | 2 |
| [08-MB](work/08-MB.md) | other | 26 | Y | Y ABCHK | 1 | X ABCGH | 2 |
| [08-MF](work/08-MF.md) | other | 25 | neither | other ABCEH | 4 | X ABCGH | 2 |
| [08-MO](work/08-MO.md) | X | — | none | X ABCGH | 2 | X ABCGH | 2 |
| [08-RB](work/08-RB.md) | X | 56 | X | X ABCGH | 1 | X ABCGH | 2 |
| [08-RF](work/08-RF.md) | other | 25 | neither | other ABCEH | 4 | X ABCGH | 2 |
| [08-RO](work/08-RO.md) | other | — | none | X ABCGH | 2 | X ABCGH | 2 |
| [09-MB](work/09-MB.md) | Y | 07 | both | Y ABCGK | 2 | Y ABCGK | 2 |
| [09-MF](work/09-MF.md) | X | 07 | both | Y ABCGK | 2 | Y ABCGK | 2 |
| [09-MO](work/09-MO.md) | X | 07 | both | Y ABCGK | 2 | Y ABCGK | 2 |
| [09-RB](work/09-RB.md) | X | 37 | X | X ADGJK | 1 | Y ABCGK | 2 |
| [09-RF](work/09-RF.md) | X | 07 | both | Y ABCGK | 2 | Y ABCGK | 2 |
| [09-RO](work/09-RO.md) | X | 37 | X | X ADGJK | 1 | Y ABCGK | 2 |
| [10-MB](work/10-MB.md) | other | 15 | both | Y ABEFH | 2 | Y ABEFH | 2 |
| [10-MF](work/10-MF.md) | Y | 15 | both | Y ABEFH | 2 | Y ABEFH | 2 |
| [10-MO](work/10-MO.md) | other | 01 | X | X ADEFG | 1 | Y ABEFH | 2 |
| [10-RB](work/10-RB.md) | Y | 01 | X | X ADEFG | 1 | Y ABEFH | 2 |
| [10-RF](work/10-RF.md) | Y | 15 | both | Y ABEFH | 2 | Y ABEFH | 2 |
| [10-RO](work/10-RO.md) | Y | — | none | Y ABEFH | 2 | Y ABEFH | 2 |
| [11-MB](work/11-MB.md) | X | 05 | neither | Y ABDGJ | 4 | Y ABDGJ | 2 |
| [11-MF](work/11-MF.md) | X | — | none | Y ABDGJ | 2 | Y ABDGJ | 2 |
| [11-MO](work/11-MO.md) | X | — | none | Y ABDGJ | 2 | Y ABDGJ | 2 |
| [11-RB](work/11-RB.md) | X | 48 | both | Y ABDGJ | 2 | Y ABDGJ | 2 |
| [11-RF](work/11-RF.md) | X | — | none | Y ABDGJ | 2 | Y ABDGJ | 2 |
| [11-RO](work/11-RO.md) | X | — | none | Y ABDGJ | 2 | Y ABDGJ | 2 |
| [12-MB](work/12-MB.md) | Y | 59 | both | Y ACDFH | 2 | Y ACDFH | 2 |
| [12-MF](work/12-MF.md) | Y | 59 | both | Y ACDFH | 2 | Y ACDFH | 2 |
| [12-MO](work/12-MO.md) | Y | 56 | Y | Y ACDFH | 1 | Y ACDFH | 2 |
| [12-RB](work/12-RB.md) | Y | 59 | both | Y ACDFH | 2 | Y ACDFH | 2 |
| [12-RF](work/12-RF.md) | Y | — | none | Y ACDFH | 2 | Y ACDFH | 2 |
| [12-RO](work/12-RO.md) | Y | — | none | Y ACDFH | 2 | Y ACDFH | 2 |
| [13-MB](work/13-MB.md) | Y | 59 | Y | Y ABDGH | 1 | X ABCDK | 2 |
| [13-MF](work/13-MF.md) | Y | — | none | X ABCDK | 2 | X ABCDK | 2 |
| [13-MO](work/13-MO.md) | Y | 59 | Y | Y ABDGH | 1 | X ABCDK | 2 |
| [13-RB](work/13-RB.md) | Y | 59 | Y | Y ABDGH | 1 | X ABCDK | 2 |
| [13-RF](work/13-RF.md) | Y | — | none | X ABCDK | 2 | X ABCDK | 2 |
| [13-RO](work/13-RO.md) | Y | — | none | X ABCDK | 2 | X ABCDK | 2 |
| [14-MB](work/14-MB.md) | Y | 25 | both | X ABDEK | 2 | X ABDEK | 2 |
| [14-MF](work/14-MF.md) | Y | 25 | both | X ABDEK | 2 | X ABDEK | 2 |
| [14-MO](work/14-MO.md) | other | 02 | X | X ABDEK | 1 | X ABDEK | 2 |
| [14-RB](work/14-RB.md) | Y | 25 | both | X ABDEK | 2 | X ABDEK | 2 |
| [14-RF](work/14-RF.md) | Y | 25 | both | X ABDEK | 2 | X ABDEK | 2 |
| [14-RO](work/14-RO.md) | X | 25 | both | X ABDEK | 2 | X ABDEK | 2 |
| [15-MB](work/15-MB.md) | X | 57 | X | X ABEFG | 1 | Y ABCDF | 2 |
| [15-MF](work/15-MF.md) | Y | 35 | both | Y ABCDF | 2 | Y ABCDF | 2 |
| [15-MO](work/15-MO.md) | X | 57 | X | X ABEFG | 1 | Y ABCDF | 2 |
| [15-RB](work/15-RB.md) | Y | 35 | both | Y ABCDF | 2 | Y ABCDF | 2 |
| [15-RF](work/15-RF.md) | X | 57 | X | X ABEFG | 1 | Y ABCDF | 2 |
| [15-RO](work/15-RO.md) | Y | 45 | Y | Y ABCDF | 1 | Y ABCDF | 2 |
| [16-MB](work/16-MB.md) | Y | 18 | neither | X ABDGH | 4 | X ABDGH | 2 |
| [16-MF](work/16-MF.md) | Y | 07 | both | X ABDGH | 2 | X ABDGH | 2 |
| [16-MO](work/16-MO.md) | Y | 07 | both | X ABDGH | 2 | X ABDGH | 2 |
| [16-RB](work/16-RB.md) | Y | 78 | Y | Y ACEJK | 1 | X ABDGH | 2 |
| [16-RF](work/16-RF.md) | Y | 78 | Y | Y ACEJK | 1 | X ABDGH | 2 |
| [16-RO](work/16-RO.md) | X | 07 | both | X ABDGH | 2 | X ABDGH | 2 |
| [17-MB](work/17-MB.md) | other | 12 | X | X ABEFK | 1 | Y ABCEF | 2 |
| [17-MF](work/17-MF.md) | other | 12 | X | X ABEFK | 1 | Y ABCEF | 2 |
| [17-MO](work/17-MO.md) | X | 28 | both | Y ABCEF | 2 | Y ABCEF | 2 |
| [17-RB](work/17-RB.md) | Y | 24 | Y | Y ABCEF | 1 | Y ABCEF | 2 |
| [17-RF](work/17-RF.md) | other | 12 | X | X ABEFK | 1 | Y ABCEF | 2 |
| [17-RO](work/17-RO.md) | other | 12 | X | X ABEFK | 1 | Y ABCEF | 2 |
| [18-MB](work/18-MB.md) | Y | 14 | both | Y ABDEH | 2 | Y ABDEH | 2 |
| [18-MF](work/18-MF.md) | Y | 14 | both | Y ABDEH | 2 | Y ABDEH | 2 |
| [18-MO](work/18-MO.md) | Y | 14 | both | Y ABDEH | 2 | Y ABDEH | 2 |
| [18-RB](work/18-RB.md) | Y | 14 | both | Y ABDEH | 2 | Y ABDEH | 2 |
| [18-RF](work/18-RF.md) | Y | 14 | both | Y ABDEH | 2 | Y ABDEH | 2 |
| [18-RO](work/18-RO.md) | Y | 14 | both | Y ABDEH | 2 | Y ABDEH | 2 |

## 36 次装置校准

下面的两个分支由装置安排，后人能否辨别唯一最优解另看。

| 组 | 还原线 | LX 预测 | 非原线 | LY 预测 |
|---|---|---|---|---|
| 1 | 13 | X ABEHK | 59 | Y ADFGJ |
| 2 | 37 | X ABCGH | 79 | Y ABDGH |
| 3 | 05 | X ABCDF | 07 | Y ABCFK |
| 4 | 13 | X ADEFK | 01 | Y ADFGK |
| 5 | 38 | X AGHJK | 24 | Y ACHJK |
| 6 | 07 | X ABFGH | 39 | Y ACDEJ |
| 7 | 58 | X ABCEJ | 57 | Y ABEFJ |
| 8 | 56 | X ABCGH | 26 | Y ABCHK |
| 9 | 03 | X ADGJK | 05 | Y ABCGK |
| 10 | 05 | X ADEFG | 35 | Y ABEFH |
| 11 | 04 | X AEHJK | 45 | Y ABDGJ |
| 12 | 45 | X ACFGH | 69 | Y ACDFH |
| 13 | 45 | X ABCDK | 79 | Y ABDGH |
| 14 | 02 | X ABDEK | 58 | Y ABDFG |
| 15 | 37 | X ABEFG | 45 | Y ABCDF |
| 16 | 01 | X ABDGH | 78 | Y ACEJK |
| 17 | 12 | X ABEFK | 48 | Y ABCEF |
| 18 | 16 | X ABEJK | 18 | Y ABDEH |

在旧记录里专门提过的题目将在换班后列实际结果。不能按预测是否成立挑题。预测本身只有 252 份，以下只是其中的索引。

- [记录 304](../../../../fieldnotes/304-same-repair.md)　06-RO、06-MO
- [记录 300](../../../../fieldnotes/300-first-unwritten.md)　13-RB、13-RF、13-MO
- [记录 309](../../../../fieldnotes/309-against-its-maker.md)　10-RB、10-MO、13-MB
- [记录 312](../../../../fieldnotes/312-last-digit.md)　16-RB、16-MB
- [记录 316](../../../../fieldnotes/316-pasts-trade-places.md)　15-RO、15-MO
- [记录 320](../../../../fieldnotes/320-it-went-both-ways.md)　15-RF、15-MB
- [记录 306](../../../../fieldnotes/306-repair-by-someone-else.md)　17-RF、17-MB
- [记录 321](../../../../fieldnotes/321-eight-tries.md)　17-RO
- [记录 323](../../../../fieldnotes/323-six-in-a-row.md)　18-RF、18-RB、18-RO、18-MF、18-MB、18-MO
- [记录 324](../../../../fieldnotes/324-first-choice-never-made.md)　07-RB
- [记录 325](../../../../fieldnotes/325-both-branches.md)　08-MF、08-MB、13-RO
