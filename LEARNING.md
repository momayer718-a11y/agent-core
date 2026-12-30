# 把一段工作经验交给另一个程序

[从哪里来的数据](engineering/two/HOLDOUT.md) · [八组留出结果](engineering/two/LEARN.md) · [独立选列试验](engineering/two/forget/REPORT.md) · [换挡试验](engineering/two/drift/REPORT.md) · [交付证据与恢复](RECOVERY.md)

所有命令都在本机处理传入的 JSON。它们不读取工作日志，不改变计划，不调用模型，也不能批准接手。给出的建议需要独立核验。运行下面几段时保持同一个终端。

需要在下一项请求出现前检查经验时，可以把表交给[预警与复核工具](WARNING.md)。该工具使用另一份常态观察，在独立目录保留每一次事前决定。

## 为什么一条没出过错的规则也会答错

两台设备一台能装两件，一台能装三件。a 表示放入，b 表示取出。成功进出返回 y，否则返回 x。日常使用从未尝试过连续放入三件，两台设备留下的记录逐项相同。

```sh
lab=$(mktemp -d)
cat > "$lab/early.json" <<'JSON'
[
  {"run":"one","steps":[["a","y"],["b","y"]]},
  {"run":"two","steps":[["a","y"],["a","y"],["b","y"],["b","y"]]},
  {"run":"three","steps":[["a","y"],["a","y"],["b","y"],["a","y"],["b","y"],["b","y"]]}
]
JSON
printf '{"history":[["a","y"],["a","y"]],"query":"a"}\n' > "$lab/next.json"
python3 -B -m corework learn "$lab/early.json" > "$lab/table.json"
python3 -B -m corework forecast "$lab/table.json" "$lab/next.json"
```

表会建议 y，依据是 3 条运行都只读到过成功。现在给程序完整的两种设备解释，让它检查下一次返回是否唯一。这里的状态表由人给出。

```sh
cat > "$lab/worlds.json" <<'JSON'
{"starts":["b0","c0"],"model":{
  "b0":{"a":["y","b1"],"b":["x","b0"]},"b1":{"a":["y","b2"],"b":["y","b0"]},
  "b2":{"a":["x","b2"],"b":["y","b1"]},
  "c0":{"a":["y","c1"],"b":["x","c0"]},"c1":{"a":["y","c2"],"b":["y","c0"]},
  "c2":{"a":["y","c3"],"b":["y","c1"]},"c3":{"a":["x","c3"],"b":["y","c2"]}
}}
JSON
python3 -B -m corework forecast "$lab/table.json" "$lab/next.json" --assuming "$lab/worlds.json"
```

可能状态是 b2 和 c2，允许的返回是 x 和 y。看最外层的 `output`，这里为 `null`。内层 `observed` 保留旧表原本会给的答案，便于复查。如果给出的候选设备漏掉了真实设备，约束后也可能答错。即便已知模型单独可答，旧表拒答时二者合用仍会拒答。

## 看到新反例后，怎样停用旧建议

```sh
printf '[{"run":"later","steps":[["a","y"],["a","y"],["a","x"],["b","y"]]}]\n' > "$lab/new.json"
python3 -B -m corework monitor "$lab/table.json" "$lab/new.json"
python3 -B -m corework forecast "$lab/table.json" "$lab/next.json" --after "$lab/new.json"
```

新运行的第三次请求暴露出旧表的第一个错误。它仍被计为错答。传入 `--after` 后，所有出现过反例的请求都停止建议，其他请求继续按表查询。停用范围按请求编号划分，可能把仍有用的上下文一起停掉。程序不会暗中保存后续记录，每次查询应显式带上同一份或更新后的后续材料。这个办法依赖能够继续观察真实反馈，无法预知第一次换挡。

## 把运行交给表，哪些条件是人为给定的

|命令|输入和约定|
|---|---|
|`learn FILE`|完整运行数组。每行有唯一 run 和从真实起点开始的 steps。每拍是一对请求与返回。按当前请求、逐渐加长的历史寻找在已见记录中没有矛盾的最短条件。默认最多六拍，至少两次不同运行。可用 `--depth` 和 `--min-runs` 调整。|
|`select FILE --split N --pad a x`|另一种表。最近三拍的三个请求与三个返回共有 64 种列子集。前 N 条完整运行拟合，后续整条验证，依次偏好少错、多答、少列、较小掩码，最后合并建表。门槛是两次相同观察，可能在一次运行内。起点前缺位用指定请求与返回填充。|
|`forecast TABLE CASE`|CASE 只有 history、query 和可选的 start。仅在确知从起点记录时设为 true。历史中丢失的格子用 null，整拍丢失用 [null,null]，不可删掉一拍再拼接。连续历史表只读最后一个缺口之后的完整片段。选列表只要求需要的列可见。|
|`monitor TABLE FILE`|按时间顺序回看后续完整运行。每拍先建议再读反馈，对比固定表与冲突后按请求停答。保留首次相反反馈的位置。不训练新表。|
|`predict FILE`|将上例的 model、starts 与 history、query 放入同一对象。对封闭、确定的已知状态转换表逐拍推进，保留全部相容状态和下一步返回。两列都空表示记录无法由给出的设备产生。|
|`routes FILE --max-lag N`|按时间的非空数组，每拍有 active 资源编号数组和布尔 output。只在空起点、单一来源与固定延迟假设下查找全部解释。零解或多解都不自动改写依赖。|

```sh
python3 -B -m corework select "$lab/early.json" --split 2 --pad a x > "$lab/chosen.json"
python3 -B -m corework forecast "$lab/chosen.json" "$lab/next.json"
python3 -B -c 'import json,sys; a,b=[json.load(open(p)) for p in sys.argv[1:]]; print(json.dumps(dict(**a,**b)))' \
  "$lab/worlds.json" "$lab/next.json" > "$lab/possible.json"
python3 -B -m corework predict "$lab/possible.json"
printf '[{"active":["left","right"],"output":false},{"active":[],"output":true}]\n' > "$lab/timing.json"
python3 -B -m corework routes "$lab/timing.json" --max-lag 1
```

两处资源在记录里一直同步，所以都能解释晚一拍的输出。不能据此任选一个作为真实连线。

列掩码从低位到高位依次是前 1、2、3 拍的请求，再是前 1、2、3 拍的实际响应。训练和查询只接受普通 JSON 及短标识，不接受可执行程序。模型、表和后续记录的来源与适用范围仍由宿主核实。不要使用隐私数据。输入 JSON 每份最多 8 MiB，应优先使用小型、经过复核的本机材料。
