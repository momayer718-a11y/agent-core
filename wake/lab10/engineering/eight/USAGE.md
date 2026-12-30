# 哪种做法让哪件工作慢了

原样使用 [waitfront.py](waitfront.py)，仅需 Python 3.11 以上标准库。

```python
from waitfront import front

jobs = ["box", "cart"]
rows = [
    {"id": "box", "costs": [8, 3]},
    {"id": "new", "costs": [2, 4]},
    {"id": "alt", "costs": [2, 3]},
]
answer = front(jobs, rows)
```

只看前两行，new 让 box 少花 6 拍，cart 多花 1 拍，所以两者都保留。加入第三行，alt 对另两行各有一件更快且其余不慢，最终 `answer["front"]` 只有 `["alt"]`。动作也可以叫 box。

`answer["pairs"]` 仍有 6 项。第一项是 `{"base":"box","trial":"new","faster":["box"],"slower":["cart"]}`。按原始动作顺序取 base，再按原序取不同的 trial。两张工作列表都保留 jobs 原序，平手工作不列出。耗时逐项相同的两个动作不会支配彼此。调用者提供完整的可比条件，本函数不判断归因、不挑选或执行动作。

jobs 需非空，rows 可空，二者均为普通列表。行字典只有 id 与 costs 两项。每行 costs 是等长于 jobs 的普通列表，仅收 0 到 2 的 63 次方减一的普通整数。普通字符串 ID 以 ASCII 字母或数字起，后续可另用点、短横线、下划线，总长 1 到 64，每类中互异。拒绝布尔、类型子类、缺列和多余字段。非法输入抛 ValueError。若有 m 个动作、n 件工作，列出的有向对为 m(m−1) 个，最多逐对记录 n 件的差异。

```sh
python3.14 -B -m unittest test_waitfront
python3.14 -B audit_waitfront.py
```

[独立核对](audit_waitfront.py)把每个动作展开成工作与占用拍的集合，用真子集判断支配，用两次集合差还原涉及的件。1 至 3 件时耗时 0 至 2，动作数 0 至 3。另取 4 件时耗时 0 至 1，动作数 0 至 4。共 91,205 张表。
