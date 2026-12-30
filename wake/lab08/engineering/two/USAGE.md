# 同一票据的接续

将 [renewal.py](renewal.py) 单独放入包即可。Python 3.11 及以上，标准库。直接试用时在本目录运行以下代码。

```python
from renewal import anchor

a = "a" * 64
history = [
    {"seq": 4, "epoch": 2, "state": "verified", "evidence": a},
    {"seq": 7, "epoch": 2, "state": "unknown", "evidence": None},
]
print(anchor(history))  # None
late = {"seq": 11, "epoch": 2, "state": "verified", "evidence": a}
print(anchor(history + [late]))  # 4
barrier = {"seq": 8, "epoch": 2, "state": "conflict", "evidence": a}
print(anchor(history + [barrier, late]))  # 11
```

## 调用前后

- 宿主负责限定同一项目、同一票据，核实授权、可信的结束凭据、实际效果身份及观察是否完整。中间出现明确冲突要保留。更换授权代须增加 epoch。缺页用 unknown 表示，不能把冲突改写成缺页。摘要相同本身不能证明投给了谁、作用了几次或有没有换对象。
- 按观察时间提供原生列表，每行都是恰含上述四个字段的字典。seq 和 epoch 是正整数，排除布尔值。seq 严格递增，可跳号。epoch 不得倒退。状态只取示例中的三种。摘要必须是恰好 64 个小写十六进制字符，未验证时可传 None。解析原始文本时需在生成字典前识别重复字段。
- 格式有误抛 ValueError，连已失效的前段也检查。不要吞掉异常后跳过坏行。空或末次未验证返回 None，此时应暂缓复用。返回数字表示最近一段相同验证的起始观察序号。即使另起一段也不说明应当重发。函数没有副作用，不尝试修订票据、执行交付或判断身份。

## 依据与复核

从左至右处理后，候选恰是本代最近一次冲突之后的最后一个验证摘要及其连续段首。换代或冲突清空候选。缺页不改同代候选，哪怕附带别的摘要。已验证摘要发生变化时新建候选。末次状态单独决定能否给出段首。一次扫描，除输入外只留固定个数的引用。

运行 `python3.14 -B -m unittest test_renewal` 和 `python3.14 -B audit_history.py`。从末行反向查找边界的独立办法检查了 [559,241 个合法短历史](histories.csv)，其中 10,736 个应接续更早的验证。[六组进程重开](restart.csv)中，首个读取者报告缺证或冲突后以非零状态退出。两次新进程只读补充后的行，各自重新计算。此处只测序号可恢复性，端到端的落盘和交付次数须由宿主另测。
