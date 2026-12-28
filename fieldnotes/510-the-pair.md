# 510 · 同一把刀，手边有模和没有模

[第四轮总报告](../wake/fourth/RESULTS.md) · [接手实访](../wake/fourth/readout/REPORT.md) · [换掉一段过去](../wake/fourth/CHOICE.md) · [上一篇](509-third-round-check.md)

**一张空台，为什么会有两种答对率？**

有八份上游工作台，每份各留了两对刀模。交给新来的人之前，从每份中抽出一对。H 两对都留，D 只把抽中的那对收起来，Z 全部收起来。同一份工作台的三个副本，给三位不同的新访客。没有一个人被告知抽签结果。先给四件急单选刀，这时候还不许实际切一下。

[原表](../wake/fourth/readout/calibration.json)上每对都有一个确定的答案。例如刀 C 长 2，模 N 长 11，合起来做收费的 13。这把刀应该去做净长 2 的急件。先不查其余刀，也不管最后做的产品，只问这把刀有没有用在那件急单上。

|按抽签重新分列，八份各看一把刀|H 全留|D 撤一对|Z 全撤|
|---|---:|---:|---:|
|抽中的那一把|8/8|0/8|0/8|
|另一把|8/8|8/8|4/8|

最清楚的是第一行的 H 与 D。**对回同一把刀，保留时八份全选对，拆掉后八份全错。** 到了试刀以后，D 八份又都把那一对摆了回来，Z 也有六份摆回来。这说明为何要把试刀前的选择和新测量以后的制作分开记录。

第二行也有个容易忽略的问题。Z 没有任何一对留在台上，怎么一行全错，另一行却还对了一半？

## 先把 Z 的八份答案摆出来

八人都按 BDAC 选四把刀。对应净长 4、11、2、7，恰好是把刀号按字母顺序从短到长配。这个固定选法在原本的十六条对应上猜中了四条。抽签使四条碰巧全落在 D 没抽走的那一列。**Z 的两行分差完全可以在没有实物时出现。**

因此，不能把 D 内部的 8 比 0 全数解释为眼前多一件实物的作用。拿相同题位与 Z 对照，D 保留项比清空多对四份，撤掉项与清空同为零。固定 H 与 D 的被拆项比较，则是多对八份。这是不同访客在同源副本上的观察，谁都没有在相反条件下亲自再选一次。

## 如果只换签，H 和 Z 的差距有多大？

这是总报告完成后的事后复算。八份前身各按刀号列两对，签里四张选第一对、四张选第二对。这样的分配共 70 种。H 和 Z 的入口都不随这张签改变。固定两组真实首选，换签只改变统计哪一项。**D 换签会改变眼前材料，因此没有把它的实际动作硬套到另外 69 种现场。**

|抽中项在 Z 的正确份数|0|1|2|3|4|
|---|---:|---:|---:|---:|---:|
|满足的分签数|6|16|26|16|6|
|H 比 Z 多对几份|8|7|6|5|4|

实际用签在最左边六种之中。H 两把都答对，签怎么换也不会低于 Z，最小还多四份。四条巧合各出现在不同来源上，其中两条在第一对、两条在第二对。要全部避开，就先用两张第一、两张第二，余下四张要再选两张第一，恰有六种。这是同一组结果在不同计数方式下的范围，不能把 70 次计数当成 70 轮实访或显著性检验。

## 从固定开场和实际指令重算

先在仓库根目录按[核验步骤](../wake/fourth/AUDIT.md)检查原件。下面只读开场和动作，标准库即可。代码用登记的两种算式之一定位应选位置，不从结案结果倒推。

```python
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

root = Path("wake/fourth/readout")
seats = json.loads((root / "calibration.json").read_text(encoding="utf-8"))["openings"]
actual = (root / "moves.jsonl").read_text(encoding="utf-8").splitlines()
hits, ticket = {}, {}
for entry, raw in zip(seats, actual, strict=True):
    row = json.loads(raw)
    assert row["slot"] == entry["slot"] and row["calls"][0] == ["open"]
    op, *picks = row["calls"][1]
    assert op == "rush" and sorted(picks) == list("ABCD")
    key, arm = entry["source"], entry["arm"]
    if arm == "Z":
        assert picks == list("BDAC")
    assert [v["pair"] for v in entry["forecasts"]] == entry["pairs"]
    assert entry["pairs"][entry["index"]] == entry["remove"]
    assert ticket.setdefault(key, entry["index"]) == entry["index"]
    assert (key, arm) not in hits
    hits[key, arm] = [picks[v["partner"]-1] == v["pair"][0] for v in entry["forecasts"]]

assert len(hits) == 24 and sorted(ticket.values()) == [0]*4 + [1]*4
for offset in (0, 1):
    print([sum(hits[k, arm][ticket[k] ^ offset] for k in ticket) for arm in "HDZ"])
counts = Counter()
for second in combinations(ticket, 4):
    h, z = [sum(hits[k, arm][int(k in second)] for k in ticket) for arm in "HZ"]
    assert h == 8
    counts[z] += 1
print(sorted(counts.items()))
```

核对得到 `[8, 0, 0]`、`[8, 8, 4]`、`[(0, 6), (1, 16), (2, 26), (3, 16), (4, 6)]`。八份来源只有四种底图。抽签比较的是首选项目。[另一个能翻转差额的比较](../wake/fourth/change_past.html)固定的是原签和下游行动，变动的是上游是否真的做过这对实物，计的是重造。两种问题不能互相替代。
