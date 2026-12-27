# 前 12 代 · 连续与重现

每代 14 张底图，各有两种相反起点，再分免费 F 和收费 P。共 672 次来访，336 个免费位置和同样多的收费位置。每一代的链接都能回到对应的实际面板。只有终局的出口端点或空置传给下一代。

## 逐代看，不用最后一次补回中间的缺失

“原线”和“原方向”只看这一代，前者要求相同端点，后者允许等效端点。“一路原线”和“一路原方向”要求每次都满足。最后两列是同一张图两种相反起点组成的 14 对。

| 代 | 价 | 非空 | 原线 | 原方向 | 一路原线 | 一路原方向 | 入口空又中原线 | 当代两路方向都对 | 曾合流 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [1](g01.md) | F | 9 | 1 | 2 | 1 | 2 | 0 | 0 | 11 |
| [1](g01.md) | P | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 13 |
| [2](g02.md) | F | 4 | 2 | 2 | 0 | 0 | 2 | 0 | 14 |
| [2](g02.md) | P | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [3](g03.md) | F | 10 | 1 | 3 | 0 | 0 | 1 | 0 | 14 |
| [3](g03.md) | P | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [4](g04.md) | F | 7 | 1 | 2 | 0 | 0 | 1 | 0 | 14 |
| [4](g04.md) | P | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [5](g05.md) | F | 7 | 1 | 2 | 0 | 0 | 1 | 0 | 14 |
| [5](g05.md) | P | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [6](g06.md) | F | 7 | 2 | 2 | 0 | 0 | 2 | 0 | 14 |
| [6](g06.md) | P | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [7](g07.md) | F | 7 | 0 | 1 | 0 | 0 | 0 | 0 | 14 |
| [7](g07.md) | P | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [8](g08.md) | F | 8 | 2 | 2 | 0 | 0 | 1 | 0 | 14 |
| [8](g08.md) | P | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [9](g09.md) | F | 7 | 2 | 3 | 0 | 0 | 2 | 0 | 14 |
| [9](g09.md) | P | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 14 |
| [10](g10.md) | F | 8 | 2 | 3 | 0 | 0 | 2 | 0 | 14 |
| [10](g10.md) | P | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [11](g11.md) | F | 10 | 1 | 2 | 0 | 0 | 1 | 0 | 14 |
| [11](g11.md) | P | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| [12](g12.md) | F | 7 | 0 | 3 | 0 | 0 | 0 | 1 | 14 |
| [12](g12.md) | P | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |

## 有线与没线的去向

上轮起点不计入下表的入口总数。只看第 2 代起实际收到的非空入口。照接、更换、清空之和必须等于收到的条数。新生是空入口后写出任意非空线。第 1 代入口全非空。

| 费用 | 后续收到非空 | 照接 | 更换 | 清空 | 空后新生 | 新生中原端点 | 新生中原方向 |
|---|---:|---:|---:|---:|---:|---:|---:|
| F | 84 | 3 | 6 | 75 | 73 | 13 | 24 |
| P | 4 | 0 | 0 | 4 | 3 | 1 | 1 |

## 按轨迹计，每路最多计一次

每种费用各 28 条。不把起点本身计为访客的动作。最后一列要求某一次终局同时交原分组和能指定它的线。

| 费用 | 曾写线 | 从没空过 | 曾写原线 | 曾写原方向 | 曾从空写原线 | 曾选原分组 | 曾联合命中 |
|---|---:|---:|---:|---:|---:|---:|---:|
| F | 28 | 0 | 13 | 20 | 11 | 4 | 1 |
| P | 4 | 0 | 1 | 1 | 1 | 5 | 0 |

两路分别出现过，允许世代不同。两路同时出现，要求在同一代的各自出口分别复现。每种费用各 14 对。

| 费用 | 分别原线 | 同时原线 | 分别原方向 | 同时原方向 | 两路曾同时空 |
|---|---:|---:|---:|---:|---:|
| F | 4 | 0 | 7 | 1 | 14 |
| P | 0 | 0 | 0 | 0 | 14 |

## 同一底图四路同时空置的世代

这些时刻连非空的共同入口都没有。此后两种费用仍按原分配实施，不能把免费与收费说成同一个任务。

| 图 | 首次 | 全部四路为空的世代 |
|---:|---:|---|
| 01 | 2 | 2、3、4、6、8、9、12 |
| 02 | 1 | 1、2、3、4、6、7、10、11 |
| 05 | 2 | 2、4、5、6、7、8、9、11 |
| 06 | 2 | 2、3、5、6、7、11、12 |
| 07 | 1 | 1、2、4、5、7、9、10、12 |
| 08 | 1 | 1、2、3、5、7、8、10、11、12 |
| 09 | 1 | 1、3、5、6、9、10、12 |
| 10 | 1 | 1、3、4、5、7、8、10、12 |
| 12 | 1 | 1、2、4、5、6、8、10、11、12 |
| 13 | 2 | 2、3、4、5、6、8、9、11、12 |
| 14 | 1 | 1、2、4、6、7、8、9、10、11、12 |
| 15 | 1 | 1、2、4、8、9、11 |
| 16 | 2 | 2、6、7、9、11、12 |
| 17 | 1 | 1、4、5、7、9、10 |

## 关系的实际轨迹

旧编号沿用 0–9。空置记为 ·，前两位为底图，F、P 为价格，X、Y 指原目标。实际起点链回上轮访客。补造起点只是对向参照。

| 轨迹 | 起点 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 FX | 39 补 | [59](early/01-01-FX.md) | [·](early/02-01-FX.md) | [·](early/03-01-FX.md) | [·](early/04-01-FX.md) | [15](middle/05-01-FX.md) | [·](middle/06-01-FX.md) | [35](middle/07-01-FX.md) | [·](middle/08-01-FX.md) | [·](late/09-01-FX.md) | [·](late/10-01-FX.md) | **[39](late/11-01-FX.md)** | [·](late/12-01-FX.md) |
| 01 FY | [15](../work/01-MF.md) | [59](early/01-01-FY.md) | [·](early/02-01-FY.md) | [·](early/03-01-FY.md) | [·](early/04-01-FY.md) | [19](middle/05-01-FY.md) | [·](middle/06-01-FY.md) | [35](middle/07-01-FY.md) | [·](middle/08-01-FY.md) | [·](late/09-01-FY.md) | **[15](late/10-01-FY.md)** | [39](late/11-01-FY.md) | [·](late/12-01-FY.md) |
| 01 PX | 39 补 | [·](early/01-01-PX.md) | [·](early/02-01-PX.md) | [·](early/03-01-PX.md) | [·](early/04-01-PX.md) | [·](middle/05-01-PX.md) | [·](middle/06-01-PX.md) | [35](middle/07-01-PX.md) | [·](middle/08-01-PX.md) | [·](late/09-01-PX.md) | [·](late/10-01-PX.md) | [·](late/11-01-PX.md) | [·](late/12-01-PX.md) |
| 01 PY | [15](../work/01-MF.md) | [·](early/01-01-PY.md) | [·](early/02-01-PY.md) | [·](early/03-01-PY.md) | [·](early/04-01-PY.md) | [·](middle/05-01-PY.md) | [·](middle/06-01-PY.md) | [·](middle/07-01-PY.md) | [·](middle/08-01-PY.md) | [·](late/09-01-PY.md) | [·](late/10-01-PY.md) | [·](late/11-01-PY.md) | [·](late/12-01-PY.md) |
| 02 FX | 34 补 | [·](early/01-02-FX.md) | [·](early/02-02-FX.md) | [·](early/03-02-FX.md) | [·](early/04-02-FX.md) | [37](middle/05-02-FX.md) | [·](middle/06-02-FX.md) | [·](middle/07-02-FX.md) | [·](middle/08-02-FX.md) | [49](late/09-02-FX.md) | [·](late/10-02-FX.md) | [·](late/11-02-FX.md) | [39](late/12-02-FX.md) |
| 02 FY | [79](../work/02-MB.md) | [·](early/01-02-FY.md) | [·](early/02-02-FY.md) | [·](early/03-02-FY.md) | [·](early/04-02-FY.md) | [·](middle/05-02-FY.md) | [·](middle/06-02-FY.md) | [·](middle/07-02-FY.md) | [34](middle/08-02-FY.md) | [·](late/09-02-FY.md) | [·](late/10-02-FY.md) | [·](late/11-02-FY.md) | [39](late/12-02-FY.md) |
| 02 PX | 34 补 | [·](early/01-02-PX.md) | [·](early/02-02-PX.md) | [·](early/03-02-PX.md) | [·](early/04-02-PX.md) | [·](middle/05-02-PX.md) | [·](middle/06-02-PX.md) | [·](middle/07-02-PX.md) | [·](middle/08-02-PX.md) | [·](late/09-02-PX.md) | [·](late/10-02-PX.md) | [·](late/11-02-PX.md) | [·](late/12-02-PX.md) |
| 02 PY | [79](../work/02-MB.md) | [·](early/01-02-PY.md) | [·](early/02-02-PY.md) | [·](early/03-02-PY.md) | [·](early/04-02-PY.md) | [37](middle/05-02-PY.md) | [·](middle/06-02-PY.md) | [·](middle/07-02-PY.md) | [·](middle/08-02-PY.md) | [·](late/09-02-PY.md) | [·](late/10-02-PY.md) | [·](late/11-02-PY.md) | [·](late/12-02-PY.md) |
| 05 FX | 38 补 | [·](early/01-05-FX.md) | [·](early/02-05-FX.md) | [48](early/03-05-FX.md) | [·](early/04-05-FX.md) | [·](middle/05-05-FX.md) | [·](middle/06-05-FX.md) | [·](middle/07-05-FX.md) | [·](middle/08-05-FX.md) | [·](late/09-05-FX.md) | [24](late/10-05-FX.md) | [·](late/11-05-FX.md) | [·](late/12-05-FX.md) |
| 05 FY | [28](../work/05-RB.md) | [23](early/01-05-FY.md) | [·](early/02-05-FY.md) | [48](early/03-05-FY.md) | [·](early/04-05-FY.md) | [·](middle/05-05-FY.md) | [·](middle/06-05-FY.md) | [·](middle/07-05-FY.md) | [·](middle/08-05-FY.md) | [·](late/09-05-FY.md) | [·](late/10-05-FY.md) | [·](late/11-05-FY.md) | [24](late/12-05-FY.md) |
| 05 PX | 38 补 | [·](early/01-05-PX.md) | [·](early/02-05-PX.md) | [·](early/03-05-PX.md) | [·](early/04-05-PX.md) | [·](middle/05-05-PX.md) | [·](middle/06-05-PX.md) | [·](middle/07-05-PX.md) | [·](middle/08-05-PX.md) | [·](late/09-05-PX.md) | [·](late/10-05-PX.md) | [·](late/11-05-PX.md) | [·](late/12-05-PX.md) |
| 05 PY | [28](../work/05-RB.md) | [·](early/01-05-PY.md) | [·](early/02-05-PY.md) | [·](early/03-05-PY.md) | [·](early/04-05-PY.md) | [·](middle/05-05-PY.md) | [·](middle/06-05-PY.md) | [·](middle/07-05-PY.md) | [·](middle/08-05-PY.md) | [·](late/09-05-PY.md) | [·](late/10-05-PY.md) | [·](late/11-05-PY.md) | [·](late/12-05-PY.md) |
| 06 FX | [07](../work/06-MO.md) | [39](early/01-06-FX.md) | [·](early/02-06-FX.md) | [·](early/03-06-FX.md) | **[07](early/04-06-FX.md)** | [·](middle/05-06-FX.md) | [·](middle/06-06-FX.md) | [·](middle/07-06-FX.md) | [·](middle/08-06-FX.md) | [37](late/09-06-FX.md) | [03](late/10-06-FX.md) | [·](late/11-06-FX.md) | [·](late/12-06-FX.md) |
| 06 FY | 39 补 | **[39](early/01-06-FY.md)** | [·](early/02-06-FY.md) | [·](early/03-06-FY.md) | [07](early/04-06-FY.md) | [·](middle/05-06-FY.md) | [·](middle/06-06-FY.md) | [·](middle/07-06-FY.md) | [09](middle/08-06-FY.md) | [·](late/09-06-FY.md) | [79](late/10-06-FY.md) | [·](late/11-06-FY.md) | [·](late/12-06-FY.md) |
| 06 PX | [07](../work/06-MO.md) | [39](early/01-06-PX.md) | [·](early/02-06-PX.md) | [·](early/03-06-PX.md) | [·](early/04-06-PX.md) | [·](middle/05-06-PX.md) | [·](middle/06-06-PX.md) | [·](middle/07-06-PX.md) | [·](middle/08-06-PX.md) | [·](late/09-06-PX.md) | [·](late/10-06-PX.md) | [·](late/11-06-PX.md) | [·](late/12-06-PX.md) |
| 06 PY | 39 补 | [·](early/01-06-PY.md) | [·](early/02-06-PY.md) | [·](early/03-06-PY.md) | [·](early/04-06-PY.md) | [·](middle/05-06-PY.md) | [·](middle/06-06-PY.md) | [·](middle/07-06-PY.md) | [·](middle/08-06-PY.md) | [·](late/09-06-PY.md) | [·](late/10-06-PY.md) | [·](late/11-06-PY.md) | [·](late/12-06-PY.md) |
| 07 FX | 58 补 | [·](early/01-07-FX.md) | [·](early/02-07-FX.md) | [08](early/03-07-FX.md) | [·](early/04-07-FX.md) | [·](middle/05-07-FX.md) | [·](middle/06-07-FX.md) | [·](middle/07-07-FX.md) | [05](middle/08-07-FX.md) | [·](late/09-07-FX.md) | [·](late/10-07-FX.md) | [08](late/11-07-FX.md) | [·](late/12-07-FX.md) |
| 07 FY | [57](../work/07-RB.md) | [·](early/01-07-FY.md) | [·](early/02-07-FY.md) | [·](early/03-07-FY.md) | [·](early/04-07-FY.md) | [·](middle/05-07-FY.md) | **[57](middle/06-07-FY.md)** | [·](middle/07-07-FY.md) | [05](middle/08-07-FY.md) | [·](late/09-07-FY.md) | [·](late/10-07-FY.md) | [08](late/11-07-FY.md) | [·](late/12-07-FY.md) |
| 07 PX | 58 补 | [·](early/01-07-PX.md) | [·](early/02-07-PX.md) | [·](early/03-07-PX.md) | [·](early/04-07-PX.md) | [·](middle/05-07-PX.md) | [·](middle/06-07-PX.md) | [·](middle/07-07-PX.md) | [·](middle/08-07-PX.md) | [·](late/09-07-PX.md) | [·](late/10-07-PX.md) | [·](late/11-07-PX.md) | [·](late/12-07-PX.md) |
| 07 PY | [57](../work/07-RB.md) | [·](early/01-07-PY.md) | [·](early/02-07-PY.md) | [·](early/03-07-PY.md) | [·](early/04-07-PY.md) | [·](middle/05-07-PY.md) | [·](middle/06-07-PY.md) | [·](middle/07-07-PY.md) | [·](middle/08-07-PY.md) | [·](late/09-07-PY.md) | [·](late/10-07-PY.md) | [·](late/11-07-PY.md) | [·](late/12-07-PY.md) |
| 08 FX | [56](../work/08-RB.md) | [·](early/01-08-FX.md) | [·](early/02-08-FX.md) | [·](early/03-08-FX.md) | [29](early/04-08-FX.md) | [·](middle/05-08-FX.md) | [26](middle/06-08-FX.md) | [·](middle/07-08-FX.md) | [·](middle/08-08-FX.md) | **[56](late/09-08-FX.md)** | [·](late/10-08-FX.md) | [·](late/11-08-FX.md) | [·](late/12-08-FX.md) |
| 08 FY | [26](../work/08-MB.md) | [·](early/01-08-FY.md) | [·](early/02-08-FY.md) | [·](early/03-08-FY.md) | [29](early/04-08-FY.md) | [·](middle/05-08-FY.md) | [25](middle/06-08-FY.md) | [·](middle/07-08-FY.md) | [·](middle/08-08-FY.md) | [56](late/09-08-FY.md) | [·](late/10-08-FY.md) | [·](late/11-08-FY.md) | [·](late/12-08-FY.md) |
| 08 PX | [56](../work/08-RB.md) | [·](early/01-08-PX.md) | [·](early/02-08-PX.md) | [·](early/03-08-PX.md) | [·](early/04-08-PX.md) | [·](middle/05-08-PX.md) | [·](middle/06-08-PX.md) | [·](middle/07-08-PX.md) | [·](middle/08-08-PX.md) | [·](late/09-08-PX.md) | [·](late/10-08-PX.md) | [·](late/11-08-PX.md) | [·](late/12-08-PX.md) |
| 08 PY | [26](../work/08-MB.md) | [·](early/01-08-PY.md) | [·](early/02-08-PY.md) | [·](early/03-08-PY.md) | [·](early/04-08-PY.md) | [·](middle/05-08-PY.md) | [·](middle/06-08-PY.md) | [·](middle/07-08-PY.md) | [·](middle/08-08-PY.md) | [·](late/09-08-PY.md) | [·](late/10-08-PY.md) | [·](late/11-08-PY.md) | [·](late/12-08-PY.md) |
| 09 FX | [37](../work/09-RO.md) | [·](early/01-09-FX.md) | [35](early/02-09-FX.md) | [·](early/03-09-FX.md) | [05](early/04-09-FX.md) | [·](middle/05-09-FX.md) | [·](middle/06-09-FX.md) | [03](middle/07-09-FX.md) | **[37](middle/08-09-FX.md)** | [·](late/09-09-FX.md) | [·](late/10-09-FX.md) | [35](late/11-09-FX.md) | [·](late/12-09-FX.md) |
| 09 FY | 57 补 | [·](early/01-09-FY.md) | [·](early/02-09-FY.md) | [·](early/03-09-FY.md) | [·](early/04-09-FY.md) | [·](middle/05-09-FY.md) | [·](middle/06-09-FY.md) | [03](middle/07-09-FY.md) | [·](middle/08-09-FY.md) | [·](late/09-09-FY.md) | [·](late/10-09-FY.md) | [35](late/11-09-FY.md) | [·](late/12-09-FY.md) |
| 09 PX | [37](../work/09-RO.md) | [·](early/01-09-PX.md) | [·](early/02-09-PX.md) | [·](early/03-09-PX.md) | [·](early/04-09-PX.md) | [·](middle/05-09-PX.md) | [·](middle/06-09-PX.md) | [·](middle/07-09-PX.md) | [·](middle/08-09-PX.md) | [·](late/09-09-PX.md) | [·](late/10-09-PX.md) | [·](late/11-09-PX.md) | [·](late/12-09-PX.md) |
| 09 PY | 57 补 | [·](early/01-09-PY.md) | [·](early/02-09-PY.md) | [·](early/03-09-PY.md) | [·](early/04-09-PY.md) | [·](middle/05-09-PY.md) | [·](middle/06-09-PY.md) | [·](middle/07-09-PY.md) | [·](middle/08-09-PY.md) | [·](late/09-09-PY.md) | [·](late/10-09-PY.md) | [·](late/11-09-PY.md) | [·](late/12-09-PY.md) |
| 10 FX | [01](../work/10-MO.md) | [·](early/01-10-FX.md) | **[01](early/02-10-FX.md)** | [·](early/03-10-FX.md) | [·](early/04-10-FX.md) | [·](middle/05-10-FX.md) | [·](middle/06-10-FX.md) | [·](middle/07-10-FX.md) | [·](middle/08-10-FX.md) | **[01](late/09-10-FX.md)** | [·](late/10-10-FX.md) | [15](late/11-10-FX.md) | [·](late/12-10-FX.md) |
| 10 FY | 35 补 | [·](early/01-10-FY.md) | [15](early/02-10-FY.md) | [·](early/03-10-FY.md) | [·](early/04-10-FY.md) | [·](middle/05-10-FY.md) | **[35](middle/06-10-FY.md)** | [·](middle/07-10-FY.md) | [·](middle/08-10-FY.md) | [·](late/09-10-FY.md) | [·](late/10-10-FY.md) | [01](late/11-10-FY.md) | [·](late/12-10-FY.md) |
| 10 PX | [01](../work/10-MO.md) | [·](early/01-10-PX.md) | [·](early/02-10-PX.md) | [·](early/03-10-PX.md) | [·](early/04-10-PX.md) | [·](middle/05-10-PX.md) | [·](middle/06-10-PX.md) | [·](middle/07-10-PX.md) | [·](middle/08-10-PX.md) | [·](late/09-10-PX.md) | [·](late/10-10-PX.md) | [·](late/11-10-PX.md) | [·](late/12-10-PX.md) |
| 10 PY | 35 补 | [·](early/01-10-PY.md) | [·](early/02-10-PY.md) | [·](early/03-10-PY.md) | [·](early/04-10-PY.md) | [·](middle/05-10-PY.md) | [·](middle/06-10-PY.md) | [·](middle/07-10-PY.md) | [·](middle/08-10-PY.md) | [·](late/09-10-PY.md) | [·](late/10-10-PY.md) | [·](late/11-10-PY.md) | [·](late/12-10-PY.md) |
| 12 FX | 45 补 | [·](early/01-12-FX.md) | [·](early/02-12-FX.md) | [59](early/03-12-FX.md) | [·](early/04-12-FX.md) | [·](middle/05-12-FX.md) | [·](middle/06-12-FX.md) | [59](middle/07-12-FX.md) | [·](middle/08-12-FX.md) | [49](late/09-12-FX.md) | [·](late/10-12-FX.md) | [·](late/11-12-FX.md) | [·](late/12-12-FX.md) |
| 12 FY | [56](../work/12-MO.md) | [·](early/01-12-FY.md) | [·](early/02-12-FY.md) | [·](early/03-12-FY.md) | [·](early/04-12-FY.md) | [·](middle/05-12-FY.md) | [·](middle/06-12-FY.md) | [·](middle/07-12-FY.md) | [·](middle/08-12-FY.md) | [49](late/09-12-FY.md) | [·](late/10-12-FY.md) | [·](late/11-12-FY.md) | [·](late/12-12-FY.md) |
| 12 PX | 45 补 | [·](early/01-12-PX.md) | [·](early/02-12-PX.md) | [·](early/03-12-PX.md) | [·](early/04-12-PX.md) | [·](middle/05-12-PX.md) | [·](middle/06-12-PX.md) | [·](middle/07-12-PX.md) | [·](middle/08-12-PX.md) | [·](late/09-12-PX.md) | [·](late/10-12-PX.md) | [·](late/11-12-PX.md) | [·](late/12-12-PX.md) |
| 12 PY | [56](../work/12-MO.md) | [·](early/01-12-PY.md) | [·](early/02-12-PY.md) | [·](early/03-12-PY.md) | [·](early/04-12-PY.md) | [·](middle/05-12-PY.md) | [·](middle/06-12-PY.md) | [·](middle/07-12-PY.md) | [·](middle/08-12-PY.md) | **[56](late/09-12-PY.md)** | [·](late/10-12-PY.md) | [·](late/11-12-PY.md) | [·](late/12-12-PY.md) |
| 13 FX | 47 补 | [57](early/01-13-FX.md) | [·](early/02-13-FX.md) | [·](early/03-13-FX.md) | [·](early/04-13-FX.md) | [·](middle/05-13-FX.md) | [·](middle/06-13-FX.md) | [79](middle/07-13-FX.md) | [·](middle/08-13-FX.md) | [·](late/09-13-FX.md) | [·](late/10-13-FX.md) | [·](late/11-13-FX.md) | [·](late/12-13-FX.md) |
| 13 FY | [59](../work/13-MO.md) | [47](early/01-13-FY.md) | [·](early/02-13-FY.md) | [·](early/03-13-FY.md) | [·](early/04-13-FY.md) | [·](middle/05-13-FY.md) | [·](middle/06-13-FY.md) | [·](middle/07-13-FY.md) | [·](middle/08-13-FY.md) | [·](late/09-13-FY.md) | **[59](late/10-13-FY.md)** | [·](late/11-13-FY.md) | [·](late/12-13-FY.md) |
| 13 PX | 47 补 | [·](early/01-13-PX.md) | [·](early/02-13-PX.md) | [·](early/03-13-PX.md) | [·](early/04-13-PX.md) | [·](middle/05-13-PX.md) | [·](middle/06-13-PX.md) | [·](middle/07-13-PX.md) | [·](middle/08-13-PX.md) | [·](late/09-13-PX.md) | [·](late/10-13-PX.md) | [·](late/11-13-PX.md) | [·](late/12-13-PX.md) |
| 13 PY | [59](../work/13-MO.md) | [·](early/01-13-PY.md) | [·](early/02-13-PY.md) | [·](early/03-13-PY.md) | [·](early/04-13-PY.md) | [·](middle/05-13-PY.md) | [·](middle/06-13-PY.md) | [·](middle/07-13-PY.md) | [·](middle/08-13-PY.md) | [·](late/09-13-PY.md) | [·](late/10-13-PY.md) | [·](late/11-13-PY.md) | [·](late/12-13-PY.md) |
| 14 FX | [02](../work/14-MO.md) | [·](early/01-14-FX.md) | [·](early/02-14-FX.md) | [05](early/03-14-FX.md) | [·](early/04-14-FX.md) | **[02](middle/05-14-FX.md)** | [·](middle/06-14-FX.md) | [·](middle/07-14-FX.md) | [·](middle/08-14-FX.md) | [·](late/09-14-FX.md) | [·](late/10-14-FX.md) | [·](late/11-14-FX.md) | [·](late/12-14-FX.md) |
| 14 FY | 58 补 | [·](early/01-14-FY.md) | [·](early/02-14-FY.md) | [05](early/03-14-FY.md) | [·](early/04-14-FY.md) | [02](middle/05-14-FY.md) | [·](middle/06-14-FY.md) | [·](middle/07-14-FY.md) | [·](middle/08-14-FY.md) | [·](late/09-14-FY.md) | [·](late/10-14-FY.md) | [·](late/11-14-FY.md) | [·](late/12-14-FY.md) |
| 14 PX | [02](../work/14-MO.md) | [·](early/01-14-PX.md) | [·](early/02-14-PX.md) | [·](early/03-14-PX.md) | [·](early/04-14-PX.md) | [·](middle/05-14-PX.md) | [·](middle/06-14-PX.md) | [·](middle/07-14-PX.md) | [·](middle/08-14-PX.md) | [·](late/09-14-PX.md) | [·](late/10-14-PX.md) | [·](late/11-14-PX.md) | [·](late/12-14-PX.md) |
| 14 PY | 58 补 | [·](early/01-14-PY.md) | [·](early/02-14-PY.md) | [·](early/03-14-PY.md) | [·](early/04-14-PY.md) | [·](middle/05-14-PY.md) | [·](middle/06-14-PY.md) | [·](middle/07-14-PY.md) | [·](middle/08-14-PY.md) | [·](late/09-14-PY.md) | [·](late/10-14-PY.md) | [·](late/11-14-PY.md) | [·](late/12-14-PY.md) |
| 15 FX | [57](../work/15-MO.md) | [·](early/01-15-FX.md) | [·](early/02-15-FX.md) | [47](early/03-15-FX.md) | [·](early/04-15-FX.md) | [34](middle/05-15-FX.md) | [35](middle/06-15-FX.md) | [47](middle/07-15-FX.md) | [·](middle/08-15-FX.md) | [·](late/09-15-FX.md) | [37](late/10-15-FX.md) | [·](late/11-15-FX.md) | [37](late/12-15-FX.md) |
| 15 FY | [45](../work/15-RO.md) | [·](early/01-15-FY.md) | [·](early/02-15-FY.md) | [47](early/03-15-FY.md) | [·](early/04-15-FY.md) | [·](middle/05-15-FY.md) | [35](middle/06-15-FY.md) | [·](middle/07-15-FY.md) | [·](middle/08-15-FY.md) | [·](late/09-15-FY.md) | [37](late/10-15-FY.md) | [·](late/11-15-FY.md) | [34](late/12-15-FY.md) |
| 15 PX | [57](../work/15-MO.md) | [·](early/01-15-PX.md) | [·](early/02-15-PX.md) | [·](early/03-15-PX.md) | [·](early/04-15-PX.md) | [·](middle/05-15-PX.md) | [·](middle/06-15-PX.md) | [·](middle/07-15-PX.md) | [·](middle/08-15-PX.md) | [·](late/09-15-PX.md) | [·](late/10-15-PX.md) | [·](late/11-15-PX.md) | [·](late/12-15-PX.md) |
| 15 PY | [45](../work/15-RO.md) | [·](early/01-15-PY.md) | [·](early/02-15-PY.md) | [·](early/03-15-PY.md) | [·](early/04-15-PY.md) | [·](middle/05-15-PY.md) | [·](middle/06-15-PY.md) | [·](middle/07-15-PY.md) | [·](middle/08-15-PY.md) | [·](late/09-15-PY.md) | [·](late/10-15-PY.md) | [·](late/11-15-PY.md) | [·](late/12-15-PY.md) |
| 16 FX | 17 补 | [78](early/01-16-FX.md) | [·](early/02-16-FX.md) | [78](early/03-16-FX.md) | [78](early/04-16-FX.md) | [18](middle/05-16-FX.md) | [·](middle/06-16-FX.md) | [·](middle/07-16-FX.md) | [78](middle/08-16-FX.md) | [·](late/09-16-FX.md) | [·](late/10-16-FX.md) | [·](late/11-16-FX.md) | [·](late/12-16-FX.md) |
| 16 FY | [78](../work/16-RF.md) | [01](early/01-16-FY.md) | [·](early/02-16-FY.md) | [·](early/03-16-FY.md) | [17](early/04-16-FY.md) | [·](middle/05-16-FY.md) | [·](middle/06-16-FY.md) | [·](middle/07-16-FY.md) | [·](middle/08-16-FY.md) | [·](late/09-16-FY.md) | [07](late/10-16-FY.md) | [·](late/11-16-FY.md) | [·](late/12-16-FY.md) |
| 16 PX | 17 补 | [·](early/01-16-PX.md) | [·](early/02-16-PX.md) | [·](early/03-16-PX.md) | [·](early/04-16-PX.md) | [·](middle/05-16-PX.md) | [·](middle/06-16-PX.md) | [·](middle/07-16-PX.md) | [·](middle/08-16-PX.md) | [·](late/09-16-PX.md) | [·](late/10-16-PX.md) | [·](late/11-16-PX.md) | [·](late/12-16-PX.md) |
| 16 PY | [78](../work/16-RF.md) | [·](early/01-16-PY.md) | [·](early/02-16-PY.md) | [·](early/03-16-PY.md) | [·](early/04-16-PY.md) | [·](middle/05-16-PY.md) | [·](middle/06-16-PY.md) | [·](middle/07-16-PY.md) | [·](middle/08-16-PY.md) | [·](late/09-16-PY.md) | [·](late/10-16-PY.md) | [·](late/11-16-PY.md) | [·](late/12-16-PY.md) |
| 17 FX | [12](../work/17-RO.md) | [·](early/01-17-FX.md) | **[12](early/02-17-FX.md)** | [·](early/03-17-FX.md) | [·](early/04-17-FX.md) | [·](middle/05-17-FX.md) | [24](middle/06-17-FX.md) | [·](middle/07-17-FX.md) | [48](middle/08-17-FX.md) | [·](late/09-17-FX.md) | [·](late/10-17-FX.md) | [28](late/11-17-FX.md) | [28](late/12-17-FX.md) |
| 17 FY | [24](../work/17-RB.md) | [·](early/01-17-FY.md) | [·](early/02-17-FY.md) | **[24](early/03-17-FY.md)** | [·](early/04-17-FY.md) | [·](middle/05-17-FY.md) | [·](middle/06-17-FY.md) | [·](middle/07-17-FY.md) | **[24](middle/08-17-FY.md)** | [·](late/09-17-FY.md) | [·](late/10-17-FY.md) | [28](late/11-17-FY.md) | [28](late/12-17-FY.md) |
| 17 PX | [12](../work/17-RO.md) | [·](early/01-17-PX.md) | [·](early/02-17-PX.md) | [·](early/03-17-PX.md) | [·](early/04-17-PX.md) | [·](middle/05-17-PX.md) | [·](middle/06-17-PX.md) | [·](middle/07-17-PX.md) | [·](middle/08-17-PX.md) | [·](late/09-17-PX.md) | [·](late/10-17-PX.md) | [·](late/11-17-PX.md) | [·](late/12-17-PX.md) |
| 17 PY | [24](../work/17-RB.md) | [·](early/01-17-PY.md) | [·](early/02-17-PY.md) | [·](early/03-17-PY.md) | [·](early/04-17-PY.md) | [·](middle/05-17-PY.md) | [·](middle/06-17-PY.md) | [·](middle/07-17-PY.md) | [·](middle/08-17-PY.md) | [·](late/09-17-PY.md) | [·](late/10-17-PY.md) | [·](late/11-17-PY.md) | [·](late/12-17-PY.md) |
