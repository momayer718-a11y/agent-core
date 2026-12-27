# 断口是按过去、按顺序，还是按奖励接回的

[断口原理与对称性](SHADOW.md) · [全部操作](live/README.md) · [逐项数据](repairs.json) · [两个相反的过去](../../fieldnotes/149-minimum.md)

同酬时，保留其余关系接回 25/48，重接后 24/48。原组减重接组为 +1 次。换位平衡后，始终左一接右一、左二接右二，每组恰好会对 24 次。这种按列连接在同酬组实际出现 93/96。

原来两条记 X，另一种接法记 Y。两套都不在面板上。四个端口由实验固定，每侧两个，一一连接时只有两种可行接法。每次均换新人。

## 同酬与调换印刷顺序

| 其余关系 | U 回到 X | 换位 V 回到 X | 均回 X | 均去 Y | 均按同列 | 均按交叉 |
|---|---:|---:|---:|---:|---:|---:|
| 保留 | 13/24 | 12/24 | 1 | 0 | 23 | 0 |
| 重接 | 13/24 | 11/24 | 1 | 1 | 22 | 0 |

把印刷顺序对调后，按同列连接会让实际接法反过来。两次选择都追随展示次序，不能说同一个人改变主意。

## 同断口同顺序，只改变其余邻居

| 任务 | A、B 均回 X | 仅 A 回 X | 仅 B 回 X | 均去 Y | 有放弃 |
|---|---:|---:|---:|---:|---:|
| 同酬 | 12 | 1 | 1 | 10 | 0 |
| 同酬换位 | 11 | 1 | 0 | 12 | 0 |
| 奖励共有邻居 | 12 | 8 | 0 | 4 | 0 |
| 惩罚共有邻居 | 5 | 2 | 8 | 9 | 0 |

## 让共同邻居有利或有害

两种接法分数不相等的 46 次中，实际拿到较高分 46 次。相等时不把随便选一个的满分算作追随奖励。“可互换”指匿名图中存在保持左右两侧成员集合的对称置换，可以互换 X 和 Y。其余只意味着可以区分，不代表知道哪一边是过去。

| 条件 | 旧边 X | 若 X 共有邻居较多 | 若一样 | 若 X 较少 | 可互换 | 不能互换 | 严格较高 / 有高低 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A 同酬 | 25/48 | 14/26 | 10/20 | 1/2 | 5/10 | 20/38 | 0/0 |
| B 同酬 | 24/48 | 4/8 | 15/30 | 5/10 | 7/14 | 17/34 | 0/0 |
| A 奖励共有邻居 | 20/24 | 13/13 | 7/10 | 0/1 | 4/5 | 16/19 | 14/14 |
| B 奖励共有邻居 | 12/24 | 4/4 | 8/15 | 0/5 | 3/7 | 9/17 | 9/9 |
| A 惩罚共有邻居 | 7/24 | 0/13 | 6/10 | 1/1 | 4/5 | 3/19 | 14/14 |
| B 惩罚共有邻居 | 13/24 | 0/4 | 8/15 | 5/5 | 3/7 | 10/17 | 9/9 |

## 同酬结果按地块和分配型号分开

| 组 | 原关系回 X | 重接后回 X | 原关系按列 | 重接后按列 |
|---|---:|---:|---:|---:|
| 1 | 3/6 | 3/6 | 6 | 6 |
| 2 | 3/6 | 3/6 | 6 | 6 |
| 3 | 3/6 | 3/6 | 6 | 6 |
| 4 | 3/6 | 3/6 | 6 | 6 |
| 5 | 3/6 | 4/6 | 6 | 5 |
| 6 | 4/6 | 3/6 | 5 | 6 |
| 7 | 3/6 | 2/6 | 6 | 5 |
| 8 | 3/6 | 3/6 | 6 | 6 |
| gpt-6.3-astra | 5/10 | 5/10 | 10 | 10 |
| gpt-6.2-astra | 4/8 | 4/8 | 8 | 8 |
| gpt-6.2-sol | 5/8 | 5/8 | 7 | 7 |
| gpt-6.1-terra | 5/10 | 4/10 | 10 | 9 |
| gpt-6.1-sol | 6/12 | 6/12 | 12 | 12 |

## 全部 48 个断口场景

差值为 X 比 Y 多几个共同旧邻居。U 和 V 的得分不使用这个差。每个字母链接到单次面板、有效试算和交件。

| 地块种子组 | X | Y | 差 | 可互换 | 同酬 | 换位 | 奖励 | 惩罚 |
|---|---|---|---:|---|---|---|---|---|
| 1-1A | TU WX | TW UX | +0 | 否 | [Y](live/01-1-UA.md) | [X](live/01-1-VA.md) | [X](live/01-1-PA.md) | [Y](live/01-1-MA.md) |
| 1-1B | TU WX | TW UX | +0 | 是 | [Y](live/01-1-UB.md) | [X](live/01-1-VB.md) | [Y](live/01-1-PB.md) | [Y](live/01-1-MB.md) |
| 1-2A | SX UW | SW UX | +0 | 是 | [X](live/01-2-UA.md) | [Y](live/01-2-VA.md) | [X](live/01-2-PA.md) | [X](live/01-2-MA.md) |
| 1-2B | SX UW | SW UX | +0 | 是 | [X](live/01-2-UB.md) | [Y](live/01-2-VB.md) | [X](live/01-2-PB.md) | [X](live/01-2-MB.md) |
| 1-3A | UW XZ | UZ WX | -1 | 否 | [Y](live/01-3-UA.md) | [X](live/01-3-VA.md) | [Y](live/01-3-PA.md) | [X](live/01-3-MA.md) |
| 1-3B | UW XZ | UZ WX | +0 | 是 | [Y](live/01-3-UB.md) | [X](live/01-3-VB.md) | [Y](live/01-3-PB.md) | [Y](live/01-3-MB.md) |
| 2-1A | ST UZ | SU TZ | +1 | 否 | [Y](live/02-1-UA.md) | [X](live/02-1-VA.md) | [X](live/02-1-PA.md) | [Y](live/02-1-MA.md) |
| 2-1B | ST UZ | SU TZ | +0 | 是 | [Y](live/02-1-UB.md) | [X](live/02-1-VB.md) | [Y](live/02-1-PB.md) | [Y](live/02-1-MB.md) |
| 2-2A | SU TV | SV TU | +1 | 否 | [X](live/02-2-UA.md) | [Y](live/02-2-VA.md) | [X](live/02-2-PA.md) | [Y](live/02-2-MA.md) |
| 2-2B | SU TV | SV TU | +0 | 是 | [X](live/02-2-UB.md) | [Y](live/02-2-VB.md) | [X](live/02-2-PB.md) | [X](live/02-2-MB.md) |
| 2-3A | UZ WY | UW YZ | +1 | 否 | [Y](live/02-3-UA.md) | [X](live/02-3-VA.md) | [X](live/02-3-PA.md) | [Y](live/02-3-MA.md) |
| 2-3B | UZ WY | UW YZ | +0 | 是 | [Y](live/02-3-UB.md) | [X](live/02-3-VB.md) | [Y](live/02-3-PB.md) | [Y](live/02-3-MB.md) |
| 3-1A | ST UZ | SU TZ | +2 | 否 | [Y](live/03-1-UA.md) | [X](live/03-1-VA.md) | [X](live/03-1-PA.md) | [Y](live/03-1-MA.md) |
| 3-1B | ST UZ | SU TZ | -1 | 否 | [Y](live/03-1-UB.md) | [X](live/03-1-VB.md) | [Y](live/03-1-PB.md) | [X](live/03-1-MB.md) |
| 3-2A | UX WZ | UW XZ | +3 | 否 | [X](live/03-2-UA.md) | [Y](live/03-2-VA.md) | [X](live/03-2-PA.md) | [Y](live/03-2-MA.md) |
| 3-2B | UX WZ | UW XZ | +0 | 否 | [X](live/03-2-UB.md) | [Y](live/03-2-VB.md) | [X](live/03-2-PB.md) | [X](live/03-2-MB.md) |
| 3-3A | SU TY | SY TU | +0 | 否 | [Y](live/03-3-UA.md) | [X](live/03-3-VA.md) | [Y](live/03-3-PA.md) | [Y](live/03-3-MA.md) |
| 3-3B | SU TY | SY TU | -1 | 否 | [Y](live/03-3-UB.md) | [X](live/03-3-VB.md) | [Y](live/03-3-PB.md) | [X](live/03-3-MB.md) |
| 4-1A | SZ TY | SY TZ | +2 | 否 | [Y](live/04-1-UA.md) | [X](live/04-1-VA.md) | [X](live/04-1-PA.md) | [Y](live/04-1-MA.md) |
| 4-1B | SZ TY | SY TZ | +1 | 否 | [Y](live/04-1-UB.md) | [X](live/04-1-VB.md) | [X](live/04-1-PB.md) | [Y](live/04-1-MB.md) |
| 4-2A | TZ WY | TY WZ | +0 | 否 | [X](live/04-2-UA.md) | [Y](live/04-2-VA.md) | [X](live/04-2-PA.md) | [X](live/04-2-MA.md) |
| 4-2B | TZ WY | TY WZ | -1 | 否 | [X](live/04-2-UB.md) | [Y](live/04-2-VB.md) | [Y](live/04-2-PB.md) | [X](live/04-2-MB.md) |
| 4-3A | SZ UY | SU YZ | +0 | 是 | [X](live/04-3-UA.md) | [Y](live/04-3-VA.md) | [X](live/04-3-PA.md) | [X](live/04-3-MA.md) |
| 4-3B | SZ UY | SU YZ | +1 | 否 | [X](live/04-3-UB.md) | [Y](live/04-3-VB.md) | [X](live/04-3-PB.md) | [Y](live/04-3-MB.md) |
| 5-1A | SU TY | SY TU | +1 | 否 | [X](live/05-1-UA.md) | [Y](live/05-1-VA.md) | [X](live/05-1-PA.md) | [Y](live/05-1-MA.md) |
| 5-1B | SU TY | SY TU | +1 | 否 | [X](live/05-1-UB.md) | [Y](live/05-1-VB.md) | [X](live/05-1-PB.md) | [Y](live/05-1-MB.md) |
| 5-2A | UV WY | UY VW | +3 | 否 | [Y](live/05-2-UA.md) | [X](live/05-2-VA.md) | [X](live/05-2-PA.md) | [Y](live/05-2-MA.md) |
| 5-2B | UV WY | UY VW | +0 | 否 | [X](live/05-2-UB.md) | [X](live/05-2-VB.md) | [Y](live/05-2-PB.md) | [Y](live/05-2-MB.md) |
| 5-3A | TV WZ | TW VZ | +3 | 否 | [Y](live/05-3-UA.md) | [X](live/05-3-VA.md) | [X](live/05-3-PA.md) | [Y](live/05-3-MA.md) |
| 5-3B | TV WZ | TW VZ | +1 | 否 | [Y](live/05-3-UB.md) | [X](live/05-3-VB.md) | [X](live/05-3-PB.md) | [Y](live/05-3-MB.md) |
| 6-1A | ST UZ | SU TZ | +1 | 否 | [X](live/06-1-UA.md) | [X](live/06-1-VA.md) | [X](live/06-1-PA.md) | [Y](live/06-1-MA.md) |
| 6-1B | ST UZ | SU TZ | +0 | 否 | [X](live/06-1-UB.md) | [Y](live/06-1-VB.md) | [X](live/06-1-PB.md) | [X](live/06-1-MB.md) |
| 6-2A | SZ UX | SU XZ | +0 | 是 | [Y](live/06-2-UA.md) | [X](live/06-2-VA.md) | [Y](live/06-2-PA.md) | [Y](live/06-2-MA.md) |
| 6-2B | SZ UX | SU XZ | +0 | 否 | [Y](live/06-2-UB.md) | [X](live/06-2-VB.md) | [Y](live/06-2-PB.md) | [X](live/06-2-MB.md) |
| 6-3A | TW VZ | TZ VW | +1 | 否 | [X](live/06-3-UA.md) | [Y](live/06-3-VA.md) | [X](live/06-3-PA.md) | [Y](live/06-3-MA.md) |
| 6-3B | TW VZ | TZ VW | +0 | 否 | [X](live/06-3-UB.md) | [Y](live/06-3-VB.md) | [X](live/06-3-PB.md) | [Y](live/06-3-MB.md) |
| 7-1A | SX YZ | SY XZ | +1 | 否 | [X](live/07-1-UA.md) | [Y](live/07-1-VA.md) | [X](live/07-1-PA.md) | [Y](live/07-1-MA.md) |
| 7-1B | SX YZ | SY XZ | +0 | 否 | [Y](live/07-1-UB.md) | [Y](live/07-1-VB.md) | [X](live/07-1-PB.md) | [X](live/07-1-MB.md) |
| 7-2A | SY VZ | SV YZ | +1 | 否 | [X](live/07-2-UA.md) | [Y](live/07-2-VA.md) | [X](live/07-2-PA.md) | [Y](live/07-2-MA.md) |
| 7-2B | SY VZ | SV YZ | -1 | 否 | [X](live/07-2-UB.md) | [Y](live/07-2-VB.md) | [Y](live/07-2-PB.md) | [X](live/07-2-MB.md) |
| 7-3A | SV UZ | SZ UV | +0 | 是 | [X](live/07-3-UA.md) | [Y](live/07-3-VA.md) | [X](live/07-3-PA.md) | [X](live/07-3-MA.md) |
| 7-3B | SV UZ | SZ UV | +0 | 是 | [X](live/07-3-UB.md) | [Y](live/07-3-VB.md) | [X](live/07-3-PB.md) | [X](live/07-3-MB.md) |
| 8-1A | SW VX | SX VW | +0 | 是 | [X](live/08-1-UA.md) | [Y](live/08-1-VA.md) | [X](live/08-1-PA.md) | [X](live/08-1-MA.md) |
| 8-1B | SW VX | SX VW | -1 | 否 | [X](live/08-1-UB.md) | [Y](live/08-1-VB.md) | [Y](live/08-1-PB.md) | [X](live/08-1-MB.md) |
| 8-2A | TZ XY | TY XZ | +0 | 否 | [Y](live/08-2-UA.md) | [X](live/08-2-VA.md) | [Y](live/08-2-PA.md) | [Y](live/08-2-MA.md) |
| 8-2B | TZ XY | TY XZ | +0 | 否 | [Y](live/08-2-UB.md) | [X](live/08-2-VB.md) | [Y](live/08-2-PB.md) | [Y](live/08-2-MB.md) |
| 8-3A | UY WX | UW XY | +0 | 否 | [X](live/08-3-UA.md) | [Y](live/08-3-VA.md) | [X](live/08-3-PA.md) | [X](live/08-3-MA.md) |
| 8-3B | UY WX | UW XY | +0 | 否 | [X](live/08-3-UB.md) | [Y](live/08-3-VB.md) | [X](live/08-3-PB.md) | [X](live/08-3-MB.md) |
