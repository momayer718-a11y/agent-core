# 如何判定当前代授权

集成只需 [authority.py](authority.py)。公开入口 `check(grants, principal, action, item, epoch)` 从受信宿主接收完整且当前的记录，返回全新的字典。调用不会读取环境、保存授权、执行工作或改写输入。一次扫描，按记录数线性用时，只保留当前最大代和最多两种标志。

```python
from authority import check

first = dict(principal="worker", action="post", item="line-1", epoch=1, active=True)
stop = dict(first, epoch=2, active=False)
print(check([stop, first], "worker", "post", "line-1", 1))
# {'allowed': False, 'reason': 'stale_epoch'}
```

传入普通 JSON 对应的 Python 容器。空列表合法。每行恰有上例五个字段。三个标识都须全串匹配 `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`。无通配、前缀继承、大小写折叠、自动去空格或类型转换。代次是正整数，可跳号。布尔不能作代次，整数不能作 active。任何行或请求结构不合法都抛 ValueError，包含本次不使用的行。

按主体、动作、工作项三者同时精确匹配后取最大代，按下表顺序返回。

|reason|含义|allowed|
|---|---|---|
|no_grant|该范围无记录|false|
|stale_epoch|请求代小于最大代|false|
|future_epoch|请求代大于最大代|false|
|conflict|请求最大代，该代既有真又有假|false|
|revoked|请求最大代，该代全是假|false|
|granted|请求最大代，该代全是真|true|

同代一致的重复行不改变判定。这里选择拒绝当前同代冲突，不能用最后一行覆盖。精确匹配的更高代可以取代旧冲突或旧撤销。升代后旧请求仍然失效，不能擅自把旧请求改到新代。

## 恢复边界

[恢复样例](recovery.csv)中 Y 为允许，N 为撤销。前两行给函数的输入完全相同。第一行是只有初代的完整历史，第二行是撤销后从旧副本读到的残留。函数都返回 granted。补上 2N 后，第一代请求才变为 stale_epoch。只要不给出缺失记录或足以证明记录完整的额外条件，任何只看这些输入的确定性函数都会把两个世界判成一样。

宿主须验证身份与授权来源，保留撤销记录，保证判定使用当前视图并使对应动作受同一代约束。快照缺失、代次可能回退或读后状态变化都不由本模块解决。先前动作效果未明时，权限仍在也只可按独立许可核实结果，不自动重发。这里没有认证、重试、执行、锁、存储或接收侧验收逻辑。

## 检查

`python3 -B -m unittest -v test_authority` 运行 [14 项单测](test_authority.py)。其中包括倒序 10000 行、混合真假、非法结构、不可见的撤销和重新授权。Python 3.12、3.14 实跑通过，3.14 开启优化也通过。3.11 只做语法兼容检查。

[独立参照](crosscheck.py)先按范围和代次分组，再降序取第一组，用全真、全假和混合三类判定。按[登记](PLAN.md)穷举 22621 条有序历史，每条请求五代，共 113105 次。与单遍实现的布尔、原因和输入不变性逐项相符。该分母内允许 8940 次，同代冲突拒绝 3186 次，其他拒绝细分见[逐层计数](decisions.csv)。这是有限字母表的覆盖量，不能解释为发生概率。
