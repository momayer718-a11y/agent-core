# Agent Core 0.5.1 · 让一步，两边真的都少等了吗？

[工作区与安装](WORKSPACE.md) · [核对来源和等待](TRACE.md) · [八件工作为何这样安排](engineering/five/plain/REPORT.md)

本机离线复核。给同一份清单、同一段工作量和同一容量，比较原组与试行。收到最后一件凭据前保留未决。把入口外的等待、每一件的损失和每一方的超时都算进去。结果只用来复查。没有自动暂停、改排程、重发或放行功能。

## 先看八件工作

用 Python 3.11 或更高版本，在受信的本机 POSIX 环境安装本包后进入一个空的练习目录。以下各段按顺序执行。只想看演示，也可以在主线仓库根目录运行 `python3 -B -m corework balance-demo`。

```sh
core balance-demo
core balance-demo --case > paired.json
core balance paired.json --before 26 --text
core balance paired.json --before 28 --focus q5 --text
```

两边各把一件长活晚交两拍。两件短活各少等五拍，两件长活 q3 和 q5 各多等一拍。每方总耗时各降四拍，最慢和超时都没变坏。两组都在第 25 拍清空。但试行的 q5 凭据第 27 拍才到。第 26 拍前，即使门口已经没人在等，也不能靠漏掉这件活来报喜。

## 用自己的清单

下面是第二份独立示例。原组两件都在第 0 拍递交，却先空转了三拍。试行把乙的一件延后递交，空转消失。两人都有改善。

```sh
cat > two.json <<'END'
{
  "capacity": 1,
  "jobs": {"p": ["A",0,1,4], "q": ["B",0,1,4]},
  "ready": {"p":0, "q":0},
  "events": [
    {"arm":"trial","id":"p","times":[0,0,1],"seen":1},
    {"arm":"trial","id":"q","times":[1,1,2],"seen":2},
    {"arm":"base","id":"p","times":[0,3,4],"seen":4},
    {"arm":"base","id":"q","times":[0,4,5],"seen":5}
  ]
}
END
core balance two.json --before 6 --focus p --text
core balance two.json --before 6 > result.json
python3 -c 'import json; r=json.load(open("result.json")); print(r["verdict"],r["arms"]["trial"]["history"]["curve"][0])'
```

字段与时间都由提供记录的一方核实。

|字段|含义|
|---|---|
|`jobs`|键是全批唯一的作业名，值依次为所属方、原始到达拍、所需服务拍数、承诺总耗时上限。恰好两方，每方至少一件，合计最多 256 件。|
|`capacity`|两份做法各自独立使用的最大并发服务数，正整数。服务区间左闭右开，先结束再开始。|
|`ready`|可省略。每件最早可递交的拍，不能早于到达。省略时按到达即可递交算。即使有准备成本，计时仍从原到达开始。|
|`events`|按收到凭据的 `seen` 从早到晚排列。`arm` 取 `base` 或 `trial`，同组同件最多一次。`times` 依次是递交、开工、完成，最后两者之差等于服务拍数，满足到达 ≤ 准备就绪 ≤ 递交 ≤ 开工 < 完成 ≤ 收到。|
|`--before`|只用 `seen` 严格早于该拍的凭据。整份输入的格式、清单和工时先检查。完成拍和外部收到凭据的拍可以不同。|

名称限 1 到 64 个 ASCII 字符，数字或字母开头，可含点、短横线和下划线。时间为 0 到 2⁶³−1 的整数，服务至少一拍。凭据最迟须在 2⁶³−2 收到，以便还能写下一个更晚的截止拍。每个 JSON 文件最多 8 MiB，禁止重复键和浮点数。

## 读结果

- `state` 为 `incomplete` 时，`bounds` 分别列出缺件、未来才到达的工作和各方成本下界。缺凭据可能只是通知迟到，下界只给每件缺件算基本服务。若已见的服务有并发超限，优先返回 `over_capacity`，附第一次超容及同拍作业。`complete` 布尔位只说凭据是否齐全。这两种状态都不给得失判定。
- `state` 为 `complete` 时看 `verdict`。`joint` 要求双方总耗时各自严格下降，各方最慢一件和超时数都不增加。超过每件自己的承诺才算超时。`no_slower` 要求没有一件更慢，`clean_joint` 同时要求这两项。`net` 为原组减试行。`end_delta` 为试行减原组的最终清空时刻，**单独报告**，不计入 `joint`。
- `delta.delta` 按件给出试行减原组的总耗时，正数代表变慢。`delta.sides` 分开累计节省和损失，给出原始到达最早的受损作业编号，平手按作业名。`arms` 含每组逐件耗时、各方汇总、最终清空拍和三段时间。总耗时包含递交之前、递交到开工、开工到完成。
- `--focus` 只在成对记录齐全可比时给出所选作业到达时，本方已到达、已返还的作业。这里假定本地完成立即可见，同拍完成先于新决定。外部查账晚到不等于现场晚见。`history.curve` 对零至 16 件既往返还，分别检查一种很窄的说法。假如两方用同一条确定性规则，只看最近几次从到达到递交、到完成的两段耗时来选择立即或稍后递交，至少会有多少件解释不了？
- 按完成拍排，同拍按两段数值排。只考察到达时已经就绪的决定，之前的强制等待仍然属于本方经历。每种相同的过去中，等与走次数较小的一个就是至少解释不了的件数。`first` 给出一对相反证据。若零冲突，还要看有多少经历真的重复了。没有重复不能证明记忆有用。第二例两个首次行动的过去都空，却一人等、一人走，不能单凭这段历史解释。规则还可能参考工时、随机性、其他可见状态或身份。

## 交接和重放

固定清单与容量，检查点另存。先拿到 15 份凭据，再补一份。使用独立的空目录，不与工作账本、归属或预警记录混放。

```sh
python3 - <<'PY'
import json
from pathlib import Path
case = json.loads(Path("paired.json").read_text())
events = case.pop("events")
for name, value in (("jobs",case),("first15",events[:-1]),("last1",events[-1:])):
    Path(name + ".json").write_text(json.dumps(value))
PY
read_balance_pin() { python3 -c 'import json,sys; print(json.load(sys.stdin)["checkpoint"])'; }
core open-balance pair-book jobs.json > opened.json
core extend-balance pair-book first15.json --at "$(read_balance_pin < opened.json)" --before 26 > early.json
core extend-balance pair-book last1.json --at "$(read_balance_pin < early.json)" --before 28 > final.json
core audit-balance pair-book --check "$(read_balance_pin < final.json)" --focus q5 --text
core audit-balance pair-book --check "$(read_balance_pin < early.json)" --cut 26 --text
```

每本最多 128 个严格递增的截止拍。新凭据在上一次截止拍至本次截止拍之间收到，含左端，不含右端。上次检查点、截止拍和输入完全相同可以安全重试，返回原回执并标记已重放。内容不同、检查点过旧或其他进程先写入，应停下重读。回读先核验全本，然后仅呈现指定截面。`--check` 接受该截面或更早的外存检查点。应独立保管最后收到的检查点才能发现整体回退。工具不能确认真实物理工况、凭据真实性、是否有清单外工作、排程是否遵守同一规则或谁真正造成结果。

正常核对返回 0，未齐和超容也按数据状态返回 0。输入或存储错误退出 2。不能用退出码授权。Python 入口为 `corework.balance.balance(case, before, *, focus=None)` 和 `corework.balancebook` 的 `open_balance`、`extend_balance`、`inspect_balance`。`execution_authorized` 始终为假。

## 两次运行的外部条件真的相同吗

0.5.1 增加了 `core pair-balance`。当两次运行各有自己的输入记录时，先检查可比性。即使总工作量相同，一次同拍先后对调也可能改变谁获益。[两名写者的原始对照](https://github.com/momayer718-a11y/agent-core/blob/77da2080463d95f49ff9de9b79742095ed9416d8/wake/application/engineering/five/FIELD.md)中，错配组的合计节省一拍未变，却报错了受益方。

沿用上面的 two.json。下面把两次输入分开。假设启动前已经独立记录了每件若同拍时谁先行，以及恢复开销。试行中即使没有相撞，这一项也不能靠猜。把试行的先后凭据推迟，再看它到达后两种不同的值会怎样改变结论。

```sh
python3 - <<'PY'
from pathlib import Path
import json
data = json.loads(Path("two.json").read_text())
packet = {"required":["order","reset"]}
for arm in ("base","trial"):
    row = {k:data[k] for k in ("jobs","ready","capacity")}
    row["events"] = [r for r in data["events"] if r["arm"] == arm]
    row["conditions"] = {"order":{k:[0,0] for k in data["jobs"]},
                         "reset":{k:[3,0] for k in data["jobs"]}}
    packet[arm] = row
for v, path in [(0,"matched.json"),(1,"changed.json")]:
    packet["trial"]["conditions"]["order"] = {k:[v,6] for k in data["jobs"]}
    Path(path).write_text(json.dumps(packet))
PY
core pair-balance matched.json --before 6 --text
core pair-balance matched.json --before 7 --focus p --text
core pair-balance changed.json --before 7 --text
```

- 最外层恰有 `required`、`base` 和 `trial`。先列 1 到 16 个需要核对的外部条件名，不能重复。每边各有完整的 `jobs`、`capacity`、`ready`、自己的 `events` 与 `conditions`。本命令要求明确填写每件的最早可递交拍。单份事件只可标自己的组名。
- 条件为“条件名 → 作业名 → [整数值, 收到拍]”。名称沿用作业名格式，值取 0 到 2⁶³−1，收到拍至多 2⁶³−2。取值含义由提供人事先统一。例中 0 表示 p 先、1 表示 q 先。未到、缺列、缺项或 null 都是缺证。相同值允许在不同拍收到。不得填写未声明的列或清单外作业。
- `pairing` 为 `different` 时清单、容量、准备或已知条件有差异。已知差异优先于缺证。为 `unknown` 时尚缺工况。两者都不给得失，`view` 为 null。条件计数以共有作业和所需条件的组合为单位。报告同时给出清单差异和首个缺项或不同项。
- `matched` 只说明列出的条件都核对相同。还要检查 `view.state` 是否为 `complete`，未齐和超容都没有得失判定。外层 `evidence` 绑定这一截止拍可见的条件、清单和凭据。没有把两次运行的实际机制、条件完整性或外部记录真实性变成已证事实。
- Python 入口为 `corework.pairing.pair_balance(data, before, *, focus=None)`。这是独立的只读比较。原有 `balance` 和核对本仍假定使用同一份清单，不会自动核验外因。各文件及工况证明由记录方分别保留。

### 批量找回对应的原组

如果保留了两边整批原始记录，但行序可能打乱，把最外层的 `base` 和 `trial` 各写成一组独立记录的数组。加 `--batch`，例如接上面的练习。

```sh
python3 - <<'PY'
from pathlib import Path
import json, copy
x = json.loads(Path("matched.json").read_text())
y = copy.deepcopy(x)
for arm in ("base","trial"):
    y[arm]["jobs"]["p"][3] = 5
batch = {"required":x["required"], "base":[x["base"],y["base"]], "trial":[y["trial"],x["trial"]]}
Path("runs.json").write_text(json.dumps(batch))
PY
core pair-balance runs.json --batch --before 7 --text
```

以清单、准备、容量、到截止前已收到的全部必需条件的值分组。不会看谁节省得多来挑基准。两边各最多 1,024 份，整批共至多 65,536 件，单文件仍受 8 MiB 限制。组内下标从 0 起。批量不接受 `--focus`。

- 单一匹配 `unique` 可以按下标回看。同一组有多个原组副本时，只有数量相等且它们可见的完成记录一致，才记为 `equivalent`。这只证明该比较不受副本交换影响，无法还原每份记录的唯一出处。
- 原组可见凭据不同记 `ambiguous`，两边份数不等记 `unbalanced`，都暂缓整组。遇到任一工况缺证，同一清单、容量和准备的所有候选均记 `unknown`，以免用尚未到的外因排除另一种配对。其他清单仍可独立判断。
- `summary.compared` 只数可配的试行份数，`complete` 才是比较得失的分母。未配、未收齐和超容分别保留。Python 入口为 `corework.pairing.rejoin_balance(data, before)`。
