# 决定之前，我能看见什么？

[项目首页](README.md) · [安装与工作区](WORKSPACE.md) · [同批得失](BALANCE.md) · [本期问题](engineering/six/PLAN.md)

两份工作记录里，第五件分别等两拍和立即。第四件其实早了一拍做完。这能解释第五件的动作吗？先查当事者何时知道结果，再查复核者何时拿到了凭据。

## 用一分钟看两个例子

在主分支根目录可以直接运行 `python3 -B -m corework contrast-demo`。以下命令使用安装后的 `core`，在空的本机试用目录依次执行。只需要 Python 3.11 以上的标准库和受信的 POSIX 目录。

```sh
core contrast-demo
core contrast-demo --unheard
```

两处的 A4 在第 39 拍到，都主动等两拍，第 41 拍递交。左边第 44 拍完工，右边第 43 拍完工。A5 都在第 52 拍决定。两次演示只有获知时刻不同，右边 A4 的获知凭据都到第 65 拍才交给审计方。

|本方何时知道 A4 结果|第 52 拍本方能否分辨|晚到凭据收齐后的结论|
|---|---|---|
|完成就知道|能|A5 是首个经历有别的决定，也是首个主动等待有别的决定|
|两处都到第 55 拍才知道|不能|经历逐件相同，只有行动不同，固定规则至少解释不了 1 个决定|

即使第一例中本方能区分，两份记录也无法证明决策用到了 A4。第二例仍可能有未登记的线索、内部状态或随机选择。

## 复查一件和它的来路

```sh
core contrast-demo --case > histories.json
core contrast histories.json --before 65 --focus A5 --text
core contrast histories.json --before 66 --focus A5 --text
core contrast histories.json --before 66 --focus A5 > checked.json
```

`--before 65` 只用收件拍严格小于 65 的凭据。第一次可以确认 A5 主动等待已经分开，但缺一张凭据，无法确认 A 在 A5 决定时经历是否有别。第二次可以重建。A4 自己做决定时还看不到它后来的完工。两处 A 的总耗时分别为 21、18 拍，B 各 10 拍。B 的到货从第四件起也变了，不能据此把三拍节省归功于某个策略。

`--focus` 选一件，附带本方旧工作的次序、两处当时可见的表格、收齐拍和供核对的原始凭据。`--text` 打印交接清单。默认输出完整 JSON。退出码 0 表示复核完成，包含未决的情形。非法输入或检查点冲突等报错返回 2。建议或判读不允许执行任何业务操作。

## 保存旧结论，再接一张收条

```sh
core contrast-demo --manifest > order.json
core contrast-demo --first > early.json
core contrast-demo --late > late.json
core open-contrast review order.json > init.json
contrast_checkpoint() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["checkpoint"])' "$1"; }
core extend-contrast review early.json --before 65 --at "$(contrast_checkpoint init.json)" > prior.json
core audit-contrast review --check "$(contrast_checkpoint prior.json)" --text
```

把每次回执单独保管，交给下一班。旧检查点应保留在核对目录以外。

```sh
core extend-contrast review late.json --before 66 --at "$(contrast_checkpoint prior.json)" > next.json
core audit-contrast review --check "$(contrast_checkpoint next.json)" --focus A5 --text
core audit-contrast review --cut 65 --check "$(contrast_checkpoint prior.json)" --focus A5 --text
```

- `open-contrast` 只收 `order`。独立目录最多登记 128 次截止，允许空批。新截止要严格增加，新凭据的收件时间要在上次截止及以后、本次截止之前。上一班漏记的旧收件不能事后倒填进这一册。确有原始凭据时可按真实收件顺序另建一册，保留原册和说明。
- 写入后丢回执，原检查点、原截止和原批内容原序重试，拿回原回执及 `replayed=true`。其他写者已抢先登记，先复查再决定处理方式。`--check` 验证检查点属于所选截面或更早，若要严格核对同一版，另比对返回的 `checkpoint`。`--cut` 仅接受已登记的截止。旧截面也先验整本，后段损坏不会静默忽略。没有外存的较新检查点就无法识别所有回退。检查点不能认证来源。
- 单次比较和保存记录都不接外部系统。目录与工作账本、`balance` 等分开。不要把示例回执、输入或其他文件放进专用目录。使用受信单机，避免不可信写者和同时更换目录。

## 两方省时，第三方有没有吃亏

0.6.1 增加可选的 `--scope`。适用于原始到货相同、要把几方的代价合起来核对的记录。两处本来就有不同到货时，仍可用不带此选项的 `contrast` 看经历差别。没有受检范围时，每方只统计两处已配齐的子集。

```sh
core scope-demo
core scope-demo --case > three.json
core scope-demo --scope > required.json
core scope-id required.json > coverage.json
scope_mark=$(python3 -c 'import json; print(json.load(open("coverage.json"))["scope_id"])')
core contrast three.json --before 9 --scope required.json --expect-scope "$scope_mark" --text
core contrast three.json --before 10 --scope required.json --expect-scope "$scope_mark" --text
```

A 原来等两拍才交，C 能先办完。右边 A 立即递交，和 C 同拍，按例子里固定的次序 A 先做。A 省两拍，B 没变，C 多三拍且超时一件。三方总计反而多花一拍。截止 9 前 B 的结果还没到，程序暂不合计。

### 先定范围，再收证据

另存一个 JSON 文件，包含以下五个字段。沿用决定时间线的编号、时间单位和严格截止。可直接查看示例 `required.json`。

|字段|填写方式|
|---|---|
|`order`|预期的全批清单，含所有需要查的下游。与记录中的各方、工作和次序逐项对照|
|`primary`|主要关心的一方或几方名称，非空且不重复。未列入这一组的其他方另外计算|
|`limits`|为每一方给定非负整数时限。原始到达到完成的时长严格超过它算超时|
|`required`|需要对齐的 1 至 16 个条件名，格式同工作名，不能重复|
|`conditions`|含 `left` 和 `right` 两张表。每张按条件名、工作名依次索引，每格为非负整数值与审计收件拍组成的数组。遗漏或空值记缺证|

例如 `"service":{"a":[3,0]}` 表示工作 a 的声明服务量为 3，审计方在第 0 拍收到。每项条件须覆盖清单中每件工作。请独立提供会影响比较的工况，不能从结论反推条件。初次固定范围时 `conditions` 可以是 `{"left":{},"right":{}}`。

`scope-id` 给出清单、重点分组、时限和条件名称的指纹。提前在范围文件以外保存，用 `--expect-scope` 核对。后来的条件读数不会改动这个指纹，实际可见读数进入本次复核的 `evidence`。少列一方又同步改动清单，要靠外存指纹才能发现。指纹不证明范围无遗漏或声明真实。

直接读取与 `audit-contrast` 均可加这两个选项。`audit-contrast` 把范围结果放在 `scope`，另给出的范围文件不会写入原册，也不由原检查点背书。复核旧判断须同时保留当时的范围文件。原册不能防止后来提供的条件被倒填时间。

- `different` 表示已见成员、工作次序、到达或外因不一致。`unknown` 表示仍缺必要条件，`incomplete` 表示时间凭据未齐。这三种情况都不提供 `summary` 和 `view`。输入或指纹无效才以错误状态退出。要定位单件缺证可再用普通的 `contrast` 查看原记录。
- `matched` 仅表示按输入可核对。`summary.by_side` 的 `left`、`right`、`change` 依次列总耗时、最慢单件、超时件数，变化为右减左。任一项增加即列入 `harmed`。即使三项都未增加，也要查 `slower` 逐件变慢名单。
- `primary`、`others`、`all` 分别核对关注各方、其余各方和全部。没有另列其他方时 `others` 为空，无法评价范围之外的影响。`--text --focus ID` 在条件齐备后还会显示这件的历史。

[为什么增加这项检查](engineering/six/SCOPE.md)

## 输入的两个部分

`order` 把工作按各方自己的到达次序列出，例如 `{"A":["A1","A2"],"B":["B1"]}`。左右两份记录声明使用同一批标识和同一方内次序。1 至 8 方，合计 1 至 128 件。方名和工作名用 1 至 64 个 ASCII 字母、数字、下划线、点或短横线，首字符为字母或数字。工作名全局唯一。各方到达严格递增，跨方可同拍。

`events` 是按审计收件拍非降序排列的数组。一条形如 `{"arm":"right","id":"A4","kind":"known","value":43,"seen":65}`。`arm` 填 `left` 或 `right`。每个位置每个字段只报一次，可缺。禁止多余字段、重复键、浮点、负值及布尔冒充数字。文件上限 8 MiB。拍为非负整数，最大截止为 2 的 63 次方减 1，收件与实际时刻严格小于此数。

|字段|value 的含义|最早能交给审计的拍|
|---|---|---|
|arrive|本方原始到达，兼本件作决定的时刻|到达|
|wait|当时主动决定等的时长，允许 0|到达|
|send|实际递交时刻|递交|
|done|实际完成时刻|完成|
|known|本方收到结果且知晓完成时刻|获知|

满足 `arrive + wait <= send < done <= known`。即便部分缺件，已报的顺序也必须物理上可能。程序校验包括截止之后的整份输入，合法后段不参与早期判定和证据指纹。时间单位与两个审计钟须可比，真实标识配对、收条真实性和条件一致性由使用者另核。若要查整批工况是否可比，先看 [pair-balance](BALANCE.md)。

## 读懂结果

- `external.value` 和 `external.receipt` 分别给出审计方**最先对出**数值不同、收件时刻不同的字段。同拍全列。以左右该字段都到齐的拍计。空值只表示已配对字段里没看见差别。`missing` 逐臂列缺证。`complete` 表示全部凭据已收到。
- `sides` 分方列出。`rows` 每件的 `local`、`action`、`returns` 为两处**相同与否**，`true` 相同、`false` 不同、`null` 未决。前两者分别比较本方整段可见经历和本件主动等待时长。`returns` 留下每件旧工作的递交后耗时，尚未获知则留空。判断提前用当前间隔与此前最近至多五个间隔的中位数相比，`median2` 为中位数的两倍。提示提前不参与选择。
- `local_at` 按保守标准须两处本件到达和所有旧件五字段收齐。`action_at` 只看本件两份主动等待凭据。`seen` 是两者都能复核的拍。`proved_at` 再考虑此前是否全能核定。未找到差别时，只有整段确认相同才给出核定拍。`first` 是已见首个不同的从零起下标，`gap` 为首个缺口。若前面有缺口，`state` 仍为 `unknown`。`relation` 比较该方在清单中的首次分歧顺序。
- `focus.sources[].frame` 每行依次为旧工作到现在的年龄、当时决定等待、递交距到达、完成距到达、获知距到达。本件决定同拍先读旧递交与返还。未递交就看不到递交用时，未获知就看不到完成和获知两个用时。整张表为 `null` 表示审计缺证。已有表格中的 `null` 表示本方当时确实看不到。`receipts` 列出本截止前审计所得的原值和收件拍，可能含当事者作决定时还看不到的结果。`difference` 按旧件次序及列次序列第一格差别。
- `fixed_rule` 只计已能还原的单个决定，分本方完整经历与只看返还两种口径。每组经历完全相同的选择中，件数减最常出现的那种等待次数，再求和得到 `minimum`。若为正，单靠该输入的固定规则无法解释所有已见选择。为零也不证明实际采用了某条规则。
- `costs` 仅纳入两处五字段都齐的工作。`jobs` 及 `total` 依次为主动等待、另花的准备或排队、递交至完成、完成至获知、到达至完成。第四项不计入第五项。`change` 为右减左，`slower_right` 和 `faster_right` 列逐件变化。样本不齐时，最慢与清空也仅指已配对的子集，空集总和记零。

仅凭行动不同无法断定发现了某种联系。研究中还要另做替换一条经历、抹去先例、临时缺席等对照，见[同史反例](engineering/six/SECOND.md)。
