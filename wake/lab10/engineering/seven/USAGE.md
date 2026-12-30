# 从单件开始查整批得失

只需 [casebill.py](casebill.py)，Python 3.11 以上标准库。

```python
from casebill import cost

rows = [
    {"id": "a1", "side": "a", "base": 15, "trial": 2, "limit": 2},
    {"id": "b1", "side": "b", "base": 1, "trial": 2, "limit": 1},
]
bill = cost(rows)
```

```json
{
  "label": "harm",
  "change": -12,
  "slower": ["b1"],
  "faster": ["a1"],
  "sides": {
    "a": {"change": -13, "worst": -13, "late": -1},
    "b": {"change": 1, "worst": 1, "late": 1}
  }
}
```

整批省 12 拍，b1 却多花一拍并超时。因此标 harm。即使同一方一快一慢正好抵消，仍然保留慢件。gain 须有更快且无更慢，flat 表示全部相同或空表。两份名单按输入顺序。

- 差额均取 trial 减 base。每方 worst 是该方新耗时的最大值减去旧耗时的最大值，两次可来自不同的件。每件只在耗时严格超过自己的 limit 时算一次超时，late 是此方两边件数差。
- 输入为普通列表。每行恰有示例中的五个普通字符串键。id 全表唯一，side 可以重复。两项均全串匹配 ASCII `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`。其余三项为 0 到 2 的 63 次方减一的普通整数。拒绝子类、布尔、缺项和多项。非法抛 ValueError。总和不限于输入上限。
- 只计给定的配对。两种条件是否可比、记录是否完整、能否采取行动需另行判断。函数不修改输入，没有外部操作。

`python3.14 -B -m unittest test_casebill` 运行接口测试。`python3.14 -B audit_casebill.py` 从每件占用的拍重新计数，覆盖零到三件的全部方别划分。零至两件的耗时和时限取 0 至 3，三件取 0 至 2，共 106,672 份。
