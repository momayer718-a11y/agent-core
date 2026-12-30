# 在请求到达前，先看哪些经验需要暂停

在主线仓库根目录使用 Python 3.11 或更高版本。运行时只用标准库。安装后可把 `python3 -B -m corework` 换成 `core`。

```sh
python3 -B -m corework warning-demo
```

例子里两根指针过去总是一起动。这次各自落在正常范围内，却一个指向 7，一个指向 5。程序先标出受影响的 west，仍可参考 east。随后才揭晓请求和结果。它没有把这次不一致写成业务规则。

**这是一份独立的建议记录。** 只用于受信单机上的小规模离线核对。旧表可能本来就错，超出常态也可能仍然正确。没有警报不保证安全。程序不执行请求，不授予权限，不修改工作区提交、核验、复用或收件记录。

## 先看仪表，不告诉它下一项请求

保持同一个终端。准备两种请求、一份经验表和一段正常的同步观察。每行注明刚才完成的请求，仪表编号没有写明归属。第一行在所有请求之前。样本没有提供故障或恢复标签。

```sh
lab=$(mktemp -d)
cat > "$lab/past.json" <<'JSON'
[{"run":"day1","steps":[["west","ok"],["east","ok"]]},
 {"run":"day2","steps":[["east","ok"],["west","ok"]]}]
JSON
python3 -B -m corework learn "$lab/past.json" > "$lab/table.json"
python3 -B - "$lab" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
values = {"a": 20, "b": 20}
rows = [{"tick":0,"query":None,"values":values.copy()}]
for n in (9,14,10,17,8,18):
    for query,key in (("west","a"),("east","b")):
        values[key]=n
        rows.append({"tick":len(rows),"query":query,"values":values.copy()})
(root/"normal.json").write_text(json.dumps({"samples":rows}))
for t,n in enumerate((3,8,14)):
    data = [{"source":k,"tick":t,"seen":t,"value":v} for k,v in (("a",n),("b",14))]
    (root/f"new{t+1}.json").write_text(json.dumps(data))
PY
python3 -B -m corework profile "$lab/normal.json" --confirm-return
python3 -B -m corework watch "$lab/normal.json" "$lab/new1.json" --before 1
python3 -B -m corework watch "$lab/normal.json" "$lab/new2.json" --before 2
```

west 之后只有 a 发生大变化，east 之后则是 b。程序把两者分别归组。第一次 a 降到 3，低于过去最低的 8。第二次它回升到 8。只看眼前的 `watch` 这时会解除警报。历史里 a 每次往上走，最低都能回到 14。下面启用这个附加检查。

## 把每次当时能知道的事留给接手者

`open-book` 固定表、常态材料和选项。每次 `prepare` 只给新到的读数。等这一步写入并返回之后，才用 `advise` 给出请求。以下函数保留每一步回执，从刚收到的回执中取检查点。

```sh
book="$lab/book"
python3 -B -m corework open-book "$book" "$lab/table.json" "$lab/normal.json" --confirm-return > "$lab/open.json"
book_head() {
  python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["checkpoint"])' "$1"
}
python3 -B -m corework prepare "$book" "$lab/new1.json" --tick 1 --at "$(book_head "$lab/open.json")" > "$lab/frame1.json"
python3 -B -m corework advise "$book" j1 east --at "$(book_head "$lab/frame1.json")" > "$lab/first.json"
python3 -B -m corework prepare "$book" "$lab/new2.json" --tick 2 --at "$(book_head "$lab/first.json")" > "$lab/frame2.json"
python3 -B -m corework audit-book "$book" --text
python3 -B -m corework advise "$book" j2 west --at "$(book_head "$lab/frame2.json")" > "$lab/second.json"
cat "$lab/second.json"
```

第 2 拍 west 仍在等待正常回升。外层 `output` 为 `null`，`event.proposal` 是旧表原本会给的 ok。第 1 拍的 east 仍给出 ok。这份记录承认旧建议存在，之后才能核对如果没有暂缓会怎样。

## 反馈先后颠倒怎么办

```sh
python3 -B -m corework feedback "$book" j2 late --tick 2 --at "$(book_head "$lab/second.json")" > "$lab/second-result.json"
python3 -B -m corework audit-book "$book" --text
python3 -B -m corework feedback "$book" j1 ok --tick 3 --at "$(book_head "$lab/second-result.json")" > "$lab/first-result.json"
python3 -B -m corework audit-book "$book" --check "$(book_head "$lab/frame2.json")" --text
```

收到 j2 时，j1 的结果尚未送到。首次出错仍可能在第 1 项或第 2 项。收到 j1 后，才知道旧表首错在第 2 项，且事前已暂停。若 j1 的结果也是 late，首错就会变成第 1 项且没有提前发现。反例一旦到达，受影响的那类请求在这本记录中持续停用。即使读数恢复，已经知道的反例也不会被消除。

## 如果已经知道所有可能的装置

```sh
cat > "$lab/model.json" <<'JSON'
{"model":{"a":{"go":["ok","b"]},"b":{"go":["ok","c"]},"c":{"go":["end","c"]}},
 "starts":["a","b"],"history":[]}
JSON
python3 -B -m corework horizon "$lab/model.json"
```

最短产生分歧的词 `word` 为两次 go。当前一次结果一致，第二次可能不同。模型、可能初始状态与历史的含义和[历史查询](LEARNING.md)相同。只在给定闭合确定模型下成立。若没有相容状态，`compatible` 为 false。程序不会把矛盾解释成所有未来都一致，也不会发出试探。

## 输入与处置边界

|入口或字段|含义|
|---|---|
|常态 samples|至少三张完整同列面板，tick 严格递增。自动归组要求至少两种请求，各至少出现两次。某通道在一种请求后的最小绝对变化大于其他请求后的最大变化，才归给该请求。没有归属的通道单列。缺乏观察依据的请求暂停。|
|单值与差值|每个分组内检查单个读数和所有成对差值的闭区间。归属和范围来自样本，算法由人给定。错误归组、错单位、负载变化或改变接线都可能使预警失效。|
|显式替代依据|也可以直接给出 samples、groups、ways、targets。此时 samples 每行仅含 tick、values。例子见下文。|
|实时读数|每行只有 source、tick、seen、value。tick 是采集拍，seen 是首次可用的拍，且 seen 不早于 tick。只用 seen 严格小于检查拍的记录。每来源最新拍若值冲突则拒绝。超过常态最大采样间隔、整列缺失或一组不同步都不能当成正常。|
|暂缓|hold 表示有异常或已知反例。unknown 表示支持不足，也不输出建议。pass 只表示仍有依据可以参考。即使如此，旧表本身无答案时仍不答。|
|确认回归|只在自动归组的记录启用。相同值跳过，常态升降必须交替，各至少三次，上升落点全部高于下降落点。低位越界后等到正常上升的最低位置，高位反向处理。只在每次准备时更新，对暂时缺失的记录不解除。差值仍独立检查。|
|固定记录|独立新目录只存一段连续运行。经验表可由 learn 或 select 生成。确知从初始状态开始时，open-book 可带 --start。旧反馈空缺原样保留。开始另一段历史或更换版本须另开目录，不要把两本记录直接拼起来。|
|时间顺序|准备拍必须晚于已登记的所有事件。新读数的 seen 从前一准备拍开始，到新准备拍之前，首次从 0 起。即使没有新数据也要给空数组。一份准备只供一次作答。作答后允许同拍追加反馈，禁止倒填到过去。反馈的 tick 是实际收录拍。|
|核对与重试|每个请求 ID 全程唯一。写入需携带上一次回执的 checkpoint。原参数、原检查点重试只回放旧回执，不能把其输出当作新决定。竞争写入被拒后先重读。用 audit-book --check 验证外部保留的检查点仍在历史中。未独立保存检查点时，无法识别整个目录回退到一份内部一致的早期副本。|
|首错与成本|audit-book 默认 JSON。score.first 给出所有仍可能的首错行号，从 1 开始。may_be_clean 表示仍可能全对。first_error.verdict 只有在首错位置确定且当时明确预警时才是 flagged。saved、cost 按已确认的旧表答案统计。未决导致的暂缓也计入开销，不等于主动认出了风险。|

显式替代依据示例。两条独立依据满足任意一条即可保留。ways 中每个内层数组必须全部满足，多组可以相互替代。叶节点的空数组没有上游。组合后的依赖必须无环。这里的依赖由使用者给出。

```json
{"samples":[{"tick":0,"values":{"x":1,"y":2}},{"tick":1,"values":{"x":2,"y":3}},{"tick":2,"values":{"x":3,"y":4}}],
 "groups":{"a":["x"],"b":["y"]},"ways":{"a":[],"b":[],"report":[["a"],["b"]]},"targets":["report"]}
```

每份 JSON 最多 8 MiB。标识为 1 至 64 个 ASCII 字符，首字符为字母或数字，其余还能使用点、短横线和下划线。拍号使用非负 63 位整数，读数使用有符号 64 位整数。常态最多 128 个通道，每组最多 32 个，最多 256 组。

建议目录内的 `advice.sqlite` 是本机明文。不要把隐私、业务数据或凭据放进去。日志复查会从头重放，适合短记录。检查点用于比较历史，不证明主机诚实。只有宿主在准备完成前确实没有提供下一项请求、没有提前泄露结果、完整保留采集时序，记录顺序才能支持时间上的解释。实际执行、效果核对与权限仍按[工作清单](WORKSPACE.md)和[分段接收](RECOVERY.md)分别处理。

[研究设计](engineering/three/MATRIX.md) · [第一次失败及改进判据](engineering/three/CONTROL.md) · [第二次冻结](engineering/three/NOTES.md)
