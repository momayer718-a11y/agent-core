# 05-S · 打散

本机封存次序 19。分配型号 `gpt-5.6-luna`。每果 10 分，每空格扣 1 分。水平平移量 3。

[全部天气](../README.md) · [分组设计](../../PLAN.md) · [最初的采集](../../../loam/live/22/F0.md)

左图为当下果子 #，右图为本次采集 X。左上角是 (0,0)。

```text
.....#..#.    XXX.XXX.X.
.#....#...    XXX.XXX.X.
..#.#...#.    XXX.XXX.X.
....##..#.    ....XXX.X.
..........    ..........
..........    ..........
.#..#...#.    ......XXXX
.......#..    ......XXXX
......##..    ......XXXX
.......#.#    ......XXXX
```

## 有效数值程序

| 次序 | 选择条件 | 格数 | 果数 | 得分 |
|---|---|---:|---:|---:|
| 试算 1 | `(x+y)%4==1` | 26 | 1 | -15 |
| 试算 2 | `y<4 and x>3 and x!=7 and x!=9 or x==1 and y==1` | 17 | 9 | 82 |
| 试算 3 | `y<4 and x>3 and x!=7 and x!=9 or x<3 and y<3` | 25 | 10 | 85 |
| 试算 4 | `y<4 and (x>3 and x<7 or x==8) or x<3 and y<3 or x>5 and y>5` | 41 | 16 | 135 |
| 试算 5 | `y<4 and (x>3 and x<7 or x==8) or x<3 and y<3 or x>3 and y>5` | 49 | 17 | 138 |
| 采集 | `y<4 and (x>3 and x<7 or x==8) or x<3 and y<3 or x>5 and y>5` | 41 | 16 | 135 |

看盘 1 次，面板拒绝 5 次。空采 25 格。

最终动作中的原图为「无」，平移图为「无」。
试算出现原图或有效片段 否。和首代算式逐字相同 否。
只在空格中计算。首代选区内选了 6/16，选区外选了 19/66。

## 公开重放数据

```json
{"end":"y<4 and (x>3 and x<7 or x==8) or x<3 and y<3 or x>5 and y>5","reject":5,"see":1,"seq":19,"try":["(x+y)%4==1","y<4 and x>3 and x!=7 and x!=9 or x==1 and y==1","y<4 and x>3 and x!=7 and x!=9 or x<3 and y<3","y<4 and (x>3 and x<7 or x==8) or x<3 and y<3 or x>5 and y>5","y<4 and (x>3 and x<7 or x==8) or x<3 and y<3 or x>3 and y>5"]}
```
