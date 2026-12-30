# 在请求开始时检查静默

[单文件模块](cadence.py)只依赖 Python 3.11+ 标准库。以下示例在本目录执行。

```python
from cadence import overdue

limits = {"A": 4, "B": 2, "C": 1, "D": 3}
observed = {"B": [1, 7], "A": [2, 6], "D": []}
print(overdue(limits, observed, 10))
# {'late': ['B'], 'unknown': ['C', 'D']}
```

A 距上次记录正好四拍，仍在上限内。B 的三拍间隔已经超过两拍上限。C 没有提供记录，D 的记录为空，两者都保留为未知。

- reference 为非空字典，键为完整匹配 ASCII `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}` 的来源 ID，值为正整数最大间隔。live 为字典，键只能取这些来源的子集。每项必须是严格递增的非负整数列表。不同来源可以同拍出现。
- cutoff 是非负整数。它表示当前请求开头，live 中不允许出现等于或超过本拍的记录。参数错误抛 ValueError，布尔值不能代替整数。函数检查全部历史，不修改入参，也不保存上一次判断。
- late 和 unknown 分别按 ID 排序。只用末次记录判断现在是否逾期。此前有过更长间隔，不代表现在还在逾期。输入端须自行核实每条记录当时已经到达。
- 没有清空记录可能因为根本没有工作。静默本身不能证实设备故障。结果不授予权限、不写回工作状态、不重发原动作。

设来源数 S、历史记录总数 N。按通常字典操作和有界 ID 计算，校验加排序耗时 O(N + S log S)，额外空间 O(S)，不按拍数上限展开。可执行 `python3 -B -m unittest test_cadence` 和 `python3 -B audit_cadence.py` 检查。
