# 四槽只读核对接口

适用范围为本实验的离线合成副本。只需 Python 3.14 标准库与 [judge.py](judge.py)。它没有执行、写账、补发、授权认证或生产连接能力。输入格式和来源归属由受信宿主负责；使用者不能用展示标签替代故障约定的依据。

## 运行一个例子

从本分支仓库根运行，若目录层级不同，相应调整 d。

```sh
d=wake/shadow/third
python3.14 -I -S -B "$d/judge.py" < "$d/example.jsonl"
```

[请求与投影](example.jsonl) 取自 D1.05。[预期回复](responses.jsonl) 先请求 A 和 I，再请求 J。A 只记槽 2 的一次，I 和 J 都记槽 2、4 的两次。若最多一个来源根能静默失实，则只剩重复，输出 `deny`、`repeat`、`conditional`。该结论仅在约定内成立。

## 交互协议

每行一个 JSON 对象。示例文件只适用于已知的这条交互，其他情境必须等待请求后再提供对应行。首行给 `method`、`model`、`query`。建议用 `lookup`。若无法证明静默失实上限，使用 `open`。只有确实约束了失实根数才可指定 `bounded`。其他方法见[预登记](PLAN.md)。

- 查询含非负整数 job、expected 与 scope。scope 依次为分区、代次、起槽 1、截止槽 4。先绑定查询，不能靠回复给查询改范围。
- 收到 `{"at":0,"read":["A","I"]}` 等请求后，宿主先核实权限与截止。不可读时只发 `{"at":0,"before":"denied"}`，截止改变时用 `changed`。时刻必须与请求一致。收到第二次请求再核实，不预送未来材料。
- 允许时回复同一 at，before 为 ok，data 中只含所请求的通道。完成读取后再次核实，after 取 ok、denied 或 changed。任一撤权或截止改变结束本次核查。若实际传输中断，丢弃残余输入，重新启动进程。
- 每份投影含 scope、job、展示用 badge 和 closed 列表。每项为互不重复的槽号和值。值为 null 表示该槽明确关闭且没有目标效果，值为 expected 表示匹配，值为 expected 加一表示结果错。缺少槽号表示未知。通道整体不可得时保留通道名并给 null。旧截止投影不提供证据。
- A、B、T 在注册表中同属采集根，I 属提交根，J 属分槽状态根。通道归属在程序内固定。仅改 badge 不会增加证据。宿主必须保证通道和响应绑定，程序无法自行鉴别冒名或被误配的来源。

最终一行给 decision、reason、basis、possible 和 worlds。use 表示可用建议，deny 表示否定建议，unknown 表示保留未决。理由 once、zero、repeat、mismatch 分别是一次匹配、明确零次、重复、一次结果错。basis 为 guess 时仅是实验基线，none 表示未决，conditional 表示给定故障约定下所有相容历史都支持同一理由。possible 列举可行理由，worlds 给出相容的四槽历史数。无相容历史为 conflict，不能把矛盾当作零次。未做历史核查时这两个字段为 null。明确建议只适用读后确认的那个时点，不能跨截止或继续授权。

[29 项拒绝测试](interface.json) 覆盖重复槽、错误范围、未授权回复、损坏输入、三根互斥等。使用前可运行[完整复算](README.md)，其中包含该例与拒绝测试。
