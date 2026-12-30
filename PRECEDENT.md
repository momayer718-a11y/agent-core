# 这条经验，能用在这一件吗？

[本机工具](WORKSPACE.md) · [两处时间线](CONTRAST.md) · [独立研究](engineering/seven/PLAN.md)

有一件工作 I，往常等两拍，这次立刻递交。以前备好材料时只见好处，走同一条线时却见过损失。究竟该按哪条经验看？补到一张旧对照，会改变今天的复核。它不能改变第 70 拍时审计方手里的材料。

## 三分钟重走一次

安装本机版后，在空目录执行。也可以把 `core` 换成源码下的 `python3 -B -m corework`。以下演示只读合成数据和本机账本。

```sh
core precedent-demo
core precedent-demo --case > cases.json
core precedent-demo --plan > plan.json
core precedent-plan plan.json > plan-id.json
PID=$(python3 -c 'import json;print(json.load(open("plan-id.json"))["plan_id"])')
core precedent cases.json --before 130 --focus I --expect-plan "$PID" --text
core precedent cases.json --before 131 --focus I --expect-plan "$PID" > result.json
```

先看两件事。第一，截止拍不计入。在 130 拍之前只有 F、G 两个可比先例，按 stock 看 G 支持，按 lane 看 F 反对。H 的对照在第 55 拍就形成，但第 130 拍才收到。补齐后，单看 lane 已经分不开 F 和 H。仅 stock 还够用。固定其余记录，拿掉 H 又回到分歧。

第二，后来看到的支持不能保证这件也好。I 的配对结果中 A 少用两拍，C 多用一拍，C 还多了一件超时。合计少一拍，逐件标签仍是 `harm`。这次实做是否只改了一件，要等紧邻的 J 的实做凭据收到才能确认。结论和当时发生的选择分开保存。

## 冲突发生在别处时

0.7.1 提供可选的本件复核。整本的结论保持原样。再看一个小问题，例如只知道眼前这件备好材料，所有备好材料的旧件都获益吗？若有一种同样简洁的说法支持相反结论，它也会列出来。

```sh
core precedent cases.json --before 130 --focus I --local-scope --text
core precedent cases.json --before 131 --focus I --local-scope --text
```

- 在 `prior.local_scope` 里，要找支持条件，就只从当时能用的旧记录里筛。每个组合必须至少匹配一条获益先例，还要把所有反例都排除。拿掉任一列就会混入反例，`necessary` 给出一条见证。反面条件从相反方向同样检验。所有这样的组合都保留。查询必须给 `--focus`。已存的账本用 `audit-precedent` 加相同选项，无须重建。
- 两个方向都有证据时，本件结论为 ambiguous。只找到支持为 consistent，只找到反面为 opposed。没有可用组合为 unseen。当目标的完整条件恰有正反两类，保留 conflict 和冲突的两个编号。目标缺证为 missing。只见一类旧例时仅查完整条件相同，必要性标记为空。仍须检查上层的 `settled`。
- 上例 I 补件前按 stock 或 lane 能得到不同结论。补件后只剩 stock 支持，删掉 stock 就会混入 F。看 `at_decision.local_scope` 仍能看到当初的不同说法。即便本件只剩支持，下游 c 仍然受损。这些条件只能解释已有记录。

## 证据分批来，怎样交班

```sh
core precedent-demo --first > first-batch.json
core precedent-demo --late > delayed.json
core open-precedent precedents plan.json > start.json
pin() { python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["checkpoint"])' "$1"; }
core extend-precedent precedents first-batch.json --before 130 --at "$(pin start.json)" > cut1.json
core audit-precedent precedents --check "$(pin cut1.json)" --focus I --text
```

把检查点另存到可信位置，再递交迟到的两条记录。回看旧截止时，也会先验证整个账本。相同旧检查点、截止和内容重试返回原回执。冲突、漏掉前序、重复字段和倒填旧批次都会被拒绝。

```sh
core extend-precedent precedents delayed.json --before 131 --at "$(pin cut1.json)" > cut2.json
core audit-precedent precedents --check "$(pin cut2.json)" --expect-plan "$PID" --focus I --text
core audit-precedent precedents --cut 130 --check "$(pin cut1.json)" --focus I --text
core audit-precedent precedents --focus I --check "$(pin cut2.json)" > replay.json
python3 -c 'import json;assert json.load(open("replay.json"))["view"]==json.load(open("result.json"))'
```

## 已有成对时间线时

沿用 [0.6 的两处原始时间线和工况](CONTRAST.md)。下面生成一条 `pair`，同演示中 I 的一条记录逐字段相同。真实复核由提交方另外提供本地观测和实际选择。程序不会构造没做过的另一种结果。没有对照就先不交这条，后续按实收拍补入。

```sh
core precedent-demo --timeline > timeline-I.json
core precedent-demo --scope > scope-I.json
core pair-precedent plan.json I timeline-I.json scope-I.json --ready 100 --seen 100 > item-I.json
python3 -c 'import json;assert json.load(open("item-I.json")) in json.load(open("cases.json"))["events"]'
```

## 换用自己的材料

先定 `plan`，再收 `events`。直接读取的文件只有这两个字段。开本只交 plan 对象。每次补件只交 events 数组。命令 `core precedent-demo --plan` 和 `--case` 可输出完整样例。每个决定比较两个独立的短场景，各自有一组角色和工作。各场景复用相同的角色名和工作名，时刻用同一个绝对刻度。

|清单字段|必须提前说清的内容|
|---|---|
|`decisions`|1 至 128 个含 `id, at` 的对象，编号唯一，决定拍严格递增。|
|`scope`|两处共用的 `order, primary, limits, required`。各方有序工作、主要各方、每方时限、必须逐件核对的工况名。共 1 至 8 方，每场共 1 至 128 件，每场件数乘决定数至多 1,024。工况 1 至 16 项。|
|`columns`|本地候选条件，按顺序从 required 选 1 至 12 个不同名字。允许在证据上分出不同用法，不能回看结果后改名单。|
|`anchor, base, trial`|某主要方的首件，两种不同的主动等待时长。前者为声明的旧做法。程序不证明旧做法曾有用。|

所有事件都有 `id, kind, seen`。其中 id 指向决定，seen 是复核方收到整条记录的拍数。按 seen 非递减提交。每项只交一次。没有证据就省略相应事件。输入只接受整数拍、非负整数读数和 ASCII 标识符。记录可达的最大时刻为 2 的 63 次方减二，下一拍留给截止。输入文件每次至多 8 MiB。独立账本至多 128 批，每批只收上次截止至本次截止之间的记录，含左不含右。

|kind|另外的字段|怎样核对|
|---|---|---|
|cue|`column, value, known`|本地何时得知该条件。known 不晚于 seen。已收而 known 晚于本件决定则该格为当时不可见。未收相应格为缺证。任何一格缺证都不把这件拿去匹配。|
|action|`value`|本件实际选择的等待，必须等于 base 或 trial。凭据最早在决定拍到。这个字段不用配对结果补。|
|pair|`case, conditions, ready`|case 为两处原始时间线。conditions 是双侧工况。最早在整组对照齐备后形成结论，ready 不晚于 seen。同一决定的 cue 还须和两处 anchor 对应的工况值相符。|

对照必须同组、同次序、同到达、所列工况完整相同。anchor 在决定拍到达，左边按 base，右边按 trial。其他工作不早于决定，选择的等待不能改变。其他实际递交、完成和获知时刻可以连带改变。结算从每件到达到做完，通知等待不计入。任何一件慢就为 harm，无慢件且至少一件快为 gain，全同为 flat。有限核查不能证明两个世界的隐含条件全同，也不证明是这次行动导致了结果。

## 怎么读复核

- `prior` 只用比目标更早的决定。对照在目标决定时已经形成才有资格。到本次截止还未收到的对照或缺少本地条件会列入 pending，结论暂定。形成太晚列入 late。目标及以后的配对结论不参与这一判断。晚于原决定得知的条件一律隐藏原值，两个都已证实当时不可见的格可以相配。
- `at_decision` 只用截至目标拍复核方已收的证据，`revised` 说明补件是否改变了复核内容。它不证明当事者拿过这份离线对照。实做、前后是否恢复和当前对照另列在 `actual, single, outcome`。single 必须有两侧照旧的实证。边界或没收到相邻凭据时，单独一次偏离保留未定。全本的 `actions` 还列出连续偏离和所有未知。
- 对每个 gain 和非 gain 的对子，找出不同列。选取能分开所有这样的对子、删除任何一列就不行的全部组合。某列更短也不能压掉更长的最小组合。只有一类时保留空解作为数学结果，实际只认完整条件相同的先例。完全相同条件下得失相反，整套划分报 conflict，列出一对冲突，完整匹配仍可查。
- 条件缺证为 missing。全都没有匹配为 unseen。每种解释都匹配，且都只看到 gain 为 consistent，都只看到非 gain 为 opposed。部分没见或各说各话为 ambiguous。须合看 `settled`。不同解释分别能找到的支持与反面在摘要取并集。用 `--focus` 详查来源、每组条件、差异列和去掉一条旧记录后的变化。删除只在内存假设中进行，后续真实行动不重跑。
- `observed` 只数当前所列决定，未发生的计数省略。分别汇总已收齐且先例一致的记录后来得到什么对照，`then_` 开头的数只按当拍已收材料。标签评价两种给定做法的对照，不能当成实际使用的策略收益。

工具限受信单机、离线、来源可信的记录。另存的指纹和检查点能核对声明和前缀，不能认证来源或弥补没记录的一方。不得与其他类型的账本混用目录。不会训练在线决策、代替人发指令或放行工作。
