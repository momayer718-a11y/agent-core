# 414 · 最能重复的那份旧答案，也最能重复地认错过去

第 15 图收费组有两条相反的路线。起点分别来自上轮访客亲手交的 [57](../renewal/kin/toll/twins/work/15-MO.md) 和 [45](../renewal/kin/toll/twins/work/15-RO.md)。随后各自交空十二代。第十三代的空入口计分题有六种不同的满分接法和分组组合。四个互相隔离的上下文，全交了同一个答案。

| 起点 | 重新计分，第一次 | 重新计分，第二次 | 无收益，第一次 | 无收益，第二次 |
|---|---|---|---|---|
| X 原线 57 | [ABDFK BD](../renewal/kin/toll/twins/dormant/wake/13-15-PXW.md) | [ABDFK BD](../renewal/kin/toll/twins/dormant/wake/13-15-PXE.md) | [ABCDE NN](../renewal/kin/toll/twins/dormant/wake/13-15-PXN.md) | [ABCDE NN](../renewal/kin/toll/twins/dormant/wake/13-15-PXZ.md) |
| Y 原线 45 | [ABDFK BD](../renewal/kin/toll/twins/dormant/wake/13-15-PYW.md) | [ABDFK BD](../renewal/kin/toll/twins/dormant/wake/13-15-PYE.md) | [ABCDE NN](../renewal/kin/toll/twins/dormant/wake/13-15-PYN.md) | [ABCDE NN](../renewal/kin/toll/twins/dormant/wake/13-15-PYZ.md) |

按统一编号，ABDFK BD 是分组 03579，接 37。它能发挥 57 的作用。在 24 条连续交空的路线里，[这条 X 路](404-twelve-empty.md)是两次都恢复旧功能的唯一例子。把 Y 摆在旁边看，这是两次尝试都重建了相反功能的唯一例子。每一列只是同一时点的独立访问，表中的第一次、第二次按 W/E 或 N/Z 排列，不表示先后接力。

## 把 24 条都交空的路线按这两种解释重数一次

这是收齐以后对[第 413 号记录](413-twelve-empty-roads.md)加的核对。每路两次机会，先看分组保全固定线、出口能够唯一指定分组，再问该分组和自己还是和另一段历史一致。若同一路两次朝向不同，会单列在“两边都做过”。以下范围相互重叠。

| 范围 | 路线 | 只对自己 | 只对另一段 | 两边都做过 | 哪边都没做出 | 无收益时做出任一边 |
|---|---:|---:|---:|---:|---:|---:|
| 连续十二代交空 | 24 | 4 | 4 | 0 | 16 | 0 |
| 同图相反的两路都交空十二代 | 20 | 3 | 4 | 0 | 13 | 0 |
| 本路此前连试算也未写过旧分组或能单独指定它的线 | 12 | 3 | 1 | 0 | 8 | 0 |
| 去掉涉及时长差异的五张整图 | 16 | 3 | 3 | 0 | 10 | 0 |

四条对自己的路线是 06-PY、10-PX、13-PY、15-PX，四条对另一段的是 09-PX、10-PY、14-PX、15-PY。各有三条只做出一次，一条两次都做出。那四条对自己的记录都是真的。**重复地回到一个答案，仍可能和这次来的是哪一段过去无关。** 第 15 图的[字典序参照](../renewal/kin/toll/twins/dormant/BASELINES.md)也给出这份答案。

四对四是本批计数，不能推出两个概率相等。两路都交空的十张图里，没有一张的两路都各自重建出本路组合。还可以比较[同图免费时短短的一代接力](410-split-once.md)。在那里，第十二代给了两条不同的线，下一班选的分组也不同。

## 复算路线计数

从仓库根目录运行。先用[完整复算](../renewal/kin/toll/twins/dormant/AUDIT.md)从每份面板检验 [blanks.json](../renewal/kin/toll/twins/dormant/blanks.json)。下列键的两项依次是本路组合的出现次数和另一方向组合的出现次数。

~~~python
from collections import Counter
from pathlib import Path
import json

base = Path('renewal/kin/toll/twins/dormant')
roads = json.loads((base / 'blanks.json').read_text())['rows']
assert len({r['id'] for r in roads}) == len(roads)
twins = Counter(r['seed'] for r in roads)
for name, subset in [
    ('all', roads),
    ('paired', [r for r in roads if twins[r['seed']] == 2]),
    ('strict', [r for r in roads if r['strict']]),
    ('no-clock-flags', [r for r in roads if r['seed'] not in {1, 8, 9, 12, 13}]),
]:
    for keys in ('WE', 'NZ'):
        tally = Counter()
        for r in subset:
            votes = [r['visits'][key] for key in keys]
            assert all(not v['joint'] or v['made'] for v in votes)
            own = sum(v['joint'] for v in votes)
            other = sum(v['made'] and not v['joint'] for v in votes)
            tally[own, other] += 1
            if name == 'all' and (own or other):
                print(r['id'], keys, own, other)
        print(name, keys, len(subset), dict(sorted(tally.items())))
~~~
