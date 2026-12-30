# 只偏离了一件吗

[habitspan.py](habitspan.py) 只依赖 Python 3.11 以上标准库。输入已经按决定顺序排好，每行自己给出申明的旧时长。它不会推断哪个时长合适。

    from habitspan import spans

    print(spans([
        {"id": "a", "base": 1, "actual": 1},
        {"id": "b", "base": 2, "actual": 0},
        {"id": "c", "base": 1, "actual": 1},
        {"id": "d", "base": 1, "actual": None},
        {"id": "e", "base": 1, "actual": 3},
    ]))

结果中 normal 是 a、c，unknown 是 d。runs 的两段如下。

|ids|before|after|single|
|---|---|---|---|
|b|normal|normal|True|
|e|unknown|edge|False|

缺证截断，既不并段也不跳过空缺寻找更远的邻居。边界表示观察到此结束。只有前后两件都实做照旧，才有单件偏离的肯定证据。False 还包括证据不足，不能据此认定永久改变。相邻的增加和减少属于同一个连续段。输出均按输入顺序，无共享可变结果。

只收普通列表和每行恰有 id、base、actual 的普通字典，键为普通字符串。id 是唯一普通字符串，ASCII 全串 [A-Za-z0-9][A-Za-z0-9_.-]{0,63}。时长是 0 至 2 的 63 次方减一的普通整数，actual 另可为 None。空表返回三个空列表。非法输入抛 ValueError。只走一遍，使用集合查重，平均时间和空间均为 O(n)。

## 验收

    python3.14 -B -m unittest test_habitspan
    python3.14 -B audit_span.py

[15 项单测](test_habitspan.py)在 3.11、3.12、3.14 通过。空包原样取入模块、只改测试导入，在优化模式也通过。[独立正则核对](audit_span.py)逐条对照长度 0 至 10 的全部 88,573 条三态串，每条查两种相反时长和逆序，共 265,719 次。另核三条各 24,000 件的长列。[逐长计数](words.csv)中 runs 与 singles 只计原方向一次。表尾依次是全改、照旧与缺证交替、照旧和缺证隔开的多段。[两个新进程](fresh.csv)各自反向或正向核对有效和无效输入。
