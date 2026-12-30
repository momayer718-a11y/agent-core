# 两条线都在动，哪条能解释外面的取用？

[本机命令](WORKSPACE.md) · [首错前预警](WARNING.md) · [这次研究怎样检验实际影响](engineering/four/STUDY.md)

两台工位同时加工，取用处只报有人拿走了一件。工位会报什么时候腾出了位置。即使两条线都按时返还过，一次返还也只能用来解释一件。Agent Core 0.4 列出所有符合这条规则的来源，保留无法分辨的情况。它只提供核对材料。**仪表接错、一次腾空对应多件、延迟范围变化时，即使只剩一个候选也可能指错。**

在主分支根目录运行 `python3 -B -m corework trace-demo`。也可以按[安装说明](WORKSPACE.md)安装 `core`，用下面的命令重现。均无需网络。演示在临时目录里创建和清理自己的记录。

```sh
core trace-demo
```

## 先看一批，再逐件追问

设两条线通常在取用之后 1 到 2 拍返还。第 1、2 拍各取一件。A 在第 2、3 拍返还，B 只在第 3 拍返还。A 的第一份通知晚到了两拍。以下命令在同一个 shell 依次执行，示例文件留在新建的临时目录，方便重查。

```sh
work=$(mktemp -d)
cd "$work"
cat > case.json <<'END'
{
  "windows": {"A":[1,2], "B":[1,2]},
  "events": [
    {"op":"take",    "id":"p1","tick":1,"seen":1},
    {"op":"take",    "id":"p2","tick":2,"seen":2},
    {"op":"release", "id":"a2","tick":3,"seen":3,"source":"A"},
    {"op":"release", "id":"b1","tick":3,"seen":3,"source":"B"},
    {"op":"close",   "id":"c3","tick":3,"seen":3},
    {"op":"release", "id":"a1","tick":2,"seen":4,"source":"A"},
    {"op":"seal",    "id":"sA","tick":4,"seen":4,"source":"A"},
    {"op":"seal",    "id":"sB","tick":4,"seen":4,"source":"B"},
    {"op":"close",   "id":"c5","tick":5,"seen":5}
  ]
}
END
core trace case.json --before 4 --text
core trace case.json --before 6 --focus p1 --text
```

截止到第 4 拍开始，看不到晚到的通知，不能用未来的证据补写过去。到第 6 拍开始，B 的一次返还虽然同时落在两段范围里，却不能分给两件。整批只走一条线时，只剩 A。允许逐件换线时，也可以让 p1 用 b1，p2 用 a2。去掉 `--text` 可以看到逐件可用的返还、未齐的范围、具体分配和缺口。

|读数|能据此做的判断|
|---|---|
|`fixed`|核对所有取用都由同一条线支撑的假设。`examples` 给每个候选一份完整分配。`rejected` 给排除理由。|
|`mixed.items`|每件独立列出至少出现在一份完整分配中的候选。跨行任意拼接可能重复占用返还。|
|`mixed.one` 和 `mixed.alternatives`|前者给一份完整例子。指定 `--focus` 后，后者为该件的每个可能来源各给一份完整例子。|
|`shortage`|这组取用合计只接得到更少的不同返还。允许换线仍矛盾时，具体给出这组取用与可用数量。|
|`open.waiting`、`open.late`|前者的期限还未过，后者已过期但记录未齐。尚可补来的返还在例子里记为 `null`，不能当作收据。|

`empty` 表示尚未看见取用。`conflict` 表示即使补齐未到记录，已看到的取用也无法满足约定。其余情况下，记录未齐一律给 `incomplete`。只有取用完整到截止前一拍、每个来源也都覆盖每次取用的最晚返还拍，才会给 `unique` 或 `multiple`。不同完整分配也可能指向同一来源。

## 交班时保留原来的判断

每次只追加新收到的行。下面把同一份材料按送达时间拆成两批。把回执留在归属目录之外。接手时核对单独保存的检查点，可以查出完整记录被换成了旧副本。

```sh
python3 - <<'PY'
import json
from pathlib import Path
case = json.loads(Path("case.json").read_text())
for name, value in (("rules", {"windows":case["windows"]}),
                    ("first", case["events"][:5]), ("later", case["events"][5:])):
    Path(name + ".json").write_text(json.dumps(value))
PY
pin() { python3 -c 'import json,sys; print(json.load(sys.stdin)["checkpoint"])'; }
core open-trace book rules.json > init.json
core extend-trace book first.json --at "$(pin < init.json)" --before 4 > cut4.json
core extend-trace book later.json --at "$(pin < cut4.json)" --before 6 > cut6.json
core audit-trace book --check "$(pin < cut4.json)" --cut 4 --text
core audit-trace book --check "$(pin < cut6.json)" --focus p1 --text
```

第三次取用后，只有 B 腾出了位置。旧证据没有消失，但整批只走一条线的假设被推翻了。

```sh
cat > last.json <<'END'
[
  {"op":"take",    "id":"p3","tick":6,"seen":6},
  {"op":"release", "id":"b2","tick":7,"seen":7,"source":"B"},
  {"op":"seal",    "id":"sA8","tick":8,"seen":8,"source":"A"},
  {"op":"seal",    "id":"sB8","tick":8,"seen":8,"source":"B"},
  {"op":"close",   "id":"c8","tick":8,"seen":8}
]
END
core extend-trace book last.json --at "$(pin < cut6.json)" --before 9 > cut9.json
core audit-trace book --check "$(pin < cut9.json)" --text
core audit-trace book --check "$(pin < cut6.json)" --cut 6 --text
```

`timeline` 分开记录首次只剩一个候选、首次收齐且只剩一个、首次没有任何固定来源的截止拍。这些时间只精确到实际登记的截止拍。`audit-trace` 会重建并核对全本，然后只展示指定的旧截面。`--check` 接受所选历史内的检查点，更晚或异本的检查点会报错。把回执保存在同一本可改写的目录里不能防篡改。检查点不能证明传感器真实。

## 返还表本身晚亮几拍，会影响结论吗？

从 0.4.1 起，可用 `--max-lag` 另查整批固定来源假设。比如两条线通常都在取用后 4 到 7 拍腾空。第 59 拍取走一件，左表第 69 拍亮，右表第 64 拍亮。原先只剩右线。如果左表可能晚亮 3 拍，真实腾空就可能在第 66 拍。左线重新成为候选。

```sh
cat > lamps.json <<'END'
{
  "windows":{"L":[4,7],"R":[4,7]},
  "events":[
    {"op":"take","id":"part","tick":59,"seen":59},
    {"op":"release","id":"r","tick":64,"seen":64,"source":"R"},
    {"op":"release","id":"l","tick":69,"seen":69,"source":"L"},
    {"op":"seal","id":"sl","tick":84,"seen":84,"source":"L"},
    {"op":"seal","id":"sr","tick":84,"seen":84,"source":"R"},
    {"op":"close","id":"end","tick":84,"seen":84}
  ]
}
END
core trace lamps.json --before 85 --max-lag 8 --text
core audit-trace book --check "$(pin < cut6.json)" --cut 6 --max-lag 2 --text
```

- 这次把 `release.tick` 当作表亮的时刻。每份返还从实际发生到表亮可各自多等 0 至指定拍数，表亮后到收到通知还可继续等。`seal` 只保证已收齐相应时刻前亮起的表。取用时刻仍按原记录。若取用处也排队、发生过换线或传感器错接，下面的判断可能出错。
- 原判断及其检查点不动，额外输出 `lag_check`。`by_source` 按来源给出整批能够成立所需的最小延迟上限和一套配对。`possible_return_tick`、`possible_lag` 是使解释成立的假定。`observed` 为假表示连表的读数都未收到。`first_addition` 是新来源第一次变得可行所需的上限，在指定范围内无此情况时为空。
- `survives` 仅在原固定来源唯一，放宽后时段仍然收齐且来源还是唯一时为真。原来矛盾、放宽后才有某个解释时也不自动采纳。这里每份返还可各自推迟，未要求所有表慢相同的拍数。不要从最小拍数倒推某块表真的延迟过。
- 命令只读。Python 的 `trace` 和 `inspect_trace` 也接受关键字 `max_lag`。省略时保持 0.4.0 的回读，旧本无需升级。

## 货已经交出，领用者过一会儿才拿到

从 0.4.2 起，`--exit-lag` 允许内部交货比外部取用早一段时间。它可以与 `--max-lag` 同时使用。外面第 130 拍拿到货，右表第 132 拍亮。以前最快四拍才会腾出位置，直接相减只有两拍。若货在内部第 128 拍就交出，出门等了两拍，右边又成为可能。

```sh
cat > doorway.json <<'END'
{
  "windows":{"L":[4,7],"R":[4,7]},
  "events":[
    {"op":"take","id":"part","tick":130,"seen":130},
    {"op":"release","id":"r","tick":132,"seen":132,"source":"R"},
    {"op":"release","id":"l","tick":136,"seen":136,"source":"L"},
    {"op":"seal","id":"sl","tick":149,"seen":149,"source":"L"},
    {"op":"seal","id":"sr","tick":149,"seen":149,"source":"R"},
    {"op":"close","id":"end","tick":149,"seen":149}
  ]
}
END
core trace doorway.json --before 150 --max-lag 8 --exit-lag 2 --text
core audit-trace book --check "$(pin < cut6.json)" --cut 6 --exit-lag 1 --text
```

两处等待可逐件独立变化。`windows` 此时指从内部交货到实际返还的范围。`take.tick` 仍是外面拿到的时刻。`release.tick` 仍是表亮的时刻。两个事件的先后次序现在可能反过来。仪表晚亮、通知晚送和货在出口等是三件不同的事。两项上限都必须由使用者依据现场决定。

指定出口等待时，应查看 **`exit_check`**。它同时计入两个上限，未指定 `--max-lag` 时表的额外滞后按零算。`lag_check` 若存在，仍只回答表晚亮这一项。`exit_check.by_source` 里有最小出口等待上限 `min_exit_wait` 和逐件可行的内部交货、实际返还时刻。它们是可能解释。`exit_check.survives` 仅在原固定来源唯一、联合复核区间收齐且仍唯一时为真。复核不写本，不判断真正影响，不检查真实设备是否遵循同一条队列。

两个 Python 入口都接受关键字 `exit_lag`。大于实际观察时长的上限也不能让内部交货早于第零拍。可以保留旧判断，另查[两个真实时刻之间遗漏的步骤](engineering/four/REPORT.md)。

## 输入约定与边界

- `take` 为取用，`release` 为一次可独占的返还。`source` 只用于 `release` 和 `seal`。`close` 声明取用已收齐到该行的 `tick`，`seal` 对指定来源的返还作同样声明，都含末拍。声明必须来自能确认覆盖范围的环节。没有依据时省略声明，程序保留未决。
- 按首次收到的 `seen` 非递减提交，同拍按列表顺序处理。发生拍 `tick` 不晚于 `seen`。截止拍 `before` **不含**该拍收到的事件。时间和延迟为非负 63 位整数，时间加延迟不得溢出。整段输入都会做格式检查。已经宣布齐全的范围不能再补写。已知数据错了应另开一份，保留原记录。
- `windows` 按来源列最短和最长延迟，都含端点。允许无关返还、同拍多次返还、不同取用采用不同的分配。尚未证实收齐的时段允许任意份尚未见到的返还。工具没有假定单拍吞吐上限或设备位数。
- 来源名和全表唯一的事件名各限 1 至 64 个 ASCII 字符，字母或数字起头，后续可含点、短横线和下划线。一次最多 16 个来源，4,096 行记录，截止前 128 次取用及 512 次返还。每本最多 128 个截止拍。只适合小规模离线核对。
- 单独使用受信本机空目录。保存 `trace.sqlite`，不与工作账本或预警本混用。新截止拍严格递增，追加事件的 `seen` 必须落在上次截止拍起至本次截止拍之前。原检查点、原截止拍、原输入可以安全重试，返回当时的回执。不同内容冲突时先核对历史。重试标记只说明调用开始读取时是否已有该项，不表示外部动作可重做。数据库或历史有疑问时停写，保留现场。
- 输入错误或读取失败的命令退出码为 2。矛盾、未决和多个解释都是有效的核对结果，命令正常返回。看 `fixed.state` 和 `mixed.feasible`，不能用退出码决定业务动作。命令只读写显式指定的本机文件，不触发外部工作。
- Python 入口为 `corework.trace.trace(case, before, focus=None, max_lag=None, exit_lag=None)`，其中 `focus`、`max_lag` 和 `exit_lag` 只能按关键字提供。`corework.tracebook` 提供 `open_trace`、`extend_trace` 和 `inspect_trace`。事件结构与上述 JSON 相同。所有结果只供建议，`execution_authorized` 始终为假。
