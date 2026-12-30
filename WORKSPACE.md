# Agent Core 0.7.1 · 换人以后，哪些工作还能接着做？

一份工作清单、一个本机 SQLite 文件，加上接收方自己核对的记录。换一个程序、模型或操作者，可以直接查看还能沿用的结果、该重查的内容和禁止重发的项目。用户继续使用各自的工具。

**适用范围**　受信任的单机工作区、公开或合成材料、离线复查。程序写入本机工作日志、明确登记的证据块和另行指定的建议记录。它不会执行清单中的文件、调用模型、连接网络、向接收方发送产物或自动放行业务。角色标识由宿主认证。文件内容、回执来源的独立性和覆盖范围仍由使用者核实。

**只对一件破例时**，先运行 `python3 -B -m corework precedent-demo`。用[先例复核](PRECEDENT.md)查决定前已经形成的对照、当时还没有的材料和后来补到的反例。固定工况与比较范围后，可核实紧邻工作是否照旧，并查哪件付出了代价。加 `--focus` 指定一件和 `--local-scope`，可在保留整本冲突的同时，另查与它直接相关的证据。

**想看当事者何时能分辨两处经历时**，运行 `python3 -B -m corework contrast-demo`。用[决定时的经历](CONTRAST.md)逐项对照本方得知结果、选择和审计收件时间。可在独立目录补入迟到凭据，回看上次判断。不同动作的先后无法单独证明因果。检查下游负担时先用 `core scope-id` 保存完整范围指纹，再给 `contrast` 或 `audit-contrast` 加 `--scope` 和 `--expect-scope`。

**要比较一次调度改动的得失时**，运行 `python3 -B -m corework balance-demo`。用[双方耗时核对](BALANCE.md)对照同一批工作的两份完成记录，从原始到达算起，保留每方最慢耗时、超时数和每一件变慢的工作。核对本另存，不执行调度。若两种做法各自带有一份条件记录，可用 `core pair-balance` 先对照同拍先后、恢复开销等外因。差异和缺证都会暂缓比较。

**要查哪条线支撑了外部取用时**，运行 `python3 -B -m corework trace-demo`。用[取用和返还](TRACE.md)核对时间和占用关系，比较整批走同一条线与逐件换线的解释。归属记录单独存放，不能从候选直接推出外部效果。

**想在第一次错答前发现风险时**，用 [预警与复核](WARNING.md) 先看哪些请求需要暂缓。运行 `python3 -B -m corework warning-demo` 体验一次先登记、再知道请求、最后才收到反馈的过程。建议目录与工作账本相互独立。

**遇到缺页或中断时**，运行 `core --root DIR recover` 查看具体的来源、位置和依赖起点。[分段接收与恢复](RECOVERY.md)提供第二版计划的完整示例。运行 `python3 -B -m corework demo --sealed` 可直接走一遍。第一版工作区仍按下述方式使用。

**只想检验经验能否迁移时**，使用 [学习与预测命令](LEARNING.md)。它们有独立的输入，建议不会改变接手权限。

## 先试一分钟

在主分支仓库根目录使用 Python 3.11 或更高版本，运行时只需要标准库和 POSIX 文件接口。直接运行不必安装。

```sh
python3 -B -m corework demo
```

演示会建立临时工作区，重新打开它，接收三份文件，再改动一份输入。草稿和汇总需要重查，图表仍可复用。拿走图表的回执后，图表转为效果未知。临时目录随演示结束清理。

若需在其他目录使用，在独立虚拟环境运行 `python3 -m pip install .`。安装后可将以下命令的 `python3 -B -m corework` 换成 `core`。打包需要 setuptools，运行时没有第三方依赖。

## 完成一次交接

下面的两份文件由演示者在不同目录中写出。真实接入时应从获准的独立接收侧取证。请在仓库根目录按顺序运行，保留同一个终端。

```sh
demo_dir=$(mktemp -d)
work="$demo_dir/work"
python3 -B -m corework example > "$demo_dir/plan.json"
python3 -B -m corework --root "$work" init "$demo_dir/plan.json"
printf 'one\n' > "$work/source.txt"
python3 -B -m corework --root "$work" handoff
```

工作开始前先取得票据。票据绑定计划版本、工作项、输入内容、上游已核版本、权限代次和失效记录。用自己的工具完成工作后记录产物。

```sh
ticket=$(python3 -B -m corework --root "$work" resume draft)
printf 'edition one\n' > "$work/draft.txt"
python3 -B -m corework --root "$work" submit draft --as writer --key write1 --ticket "$ticket"
python3 -B -m corework --root "$work" handoff
```

接收方根据实际收到的文件、目的地和随交付携带的票据生成观察记录。此处只演示收到一次的情形。重复到达时，应把同版全部观察列入同一个 records 数组，不能挑选其中一份。

```sh
printf 'edition one\n' > "$demo_dir/received.txt"
mkdir -p "$work/receipts/draft"
python3 -B -m corework receipt "$demo_dir/received.txt" --item draft --revision 1 \
  --workspace edition1 --ticket "$ticket" --target desk --origin reader > "$work/receipts/draft/1.json"
python3 -B -m corework --root "$work" review draft --as reader --at 2 --key check1
python3 -B -m corework --root "$work" handoff
python3 -B -m corework --root "$work" impact draft
printf 'two\n' > "$work/source.txt"
python3 -B -m corework --root "$work" handoff
```

每份计划的首条记录序号为 1。这里交付后是 2，核验后是 3。若有其他人写入过，先看 `status` 返回的 seq。接收吻合只确认这次收件。整批能否继续使用，还要看当前的 `verify`。

## 读懂工作区

|命令|返回或更改什么|
|---|---|
|`status`、`handoff --json`|按原计划列出每项状态、原因、版本、当前检查点、已交付票据和可接手票据。中文视图用 `handoff`。|
|`recover`、`recover --json`|显示当前最先处理的阻塞和独立可继续项。第二版还显示每个来源的缺失区间。|
|`show ID`|从已冻结的计划找回这一项的输入、依赖产物、授权代次、交付编号和收件位置，无需查前一位的对话。|
|`resume`、`resume ID`|列出下一步和待核项目，或仅返回指定项目的票据。没有可用票据时拒绝。不会重做动作。|
|`submit ID --as W --ticket T --key K`|记录本地产物摘要。输入、授权或上游已经变化时拒绝旧票据。|
|`part FILE ...`、`seal FILE ...`、`collect ID FILE ...`|第二版计划按接收方文件生成记录，按单独给出的总数生成结束清单，由 collect 在工作区登记。详见[分段接收](RECOVERY.md)。|
|`receipt FILE ...`、`review ID --as R --at N --key K`|前者只向标准输出写接收观察。后者按固定位置复核当前版本，并把观察结论记入日志。|
|`verify`|只读复查全部计划项，全部可复用返回 0，未齐返回 1。|
|`impact A B`|假设 A、B 变化，给出受影响项、无关项和每个受影响项的一条最短原因链。|
|`invalidate A --as O --at N --key K --reason 依据撤回`|追加失效记录，影响 A 及依赖它的结果。不会删除文件、撤销实际交付或解除未决。|
|`revoke A submit ...`、`grant A submit ...`|关闭或按新一代重新开放某项提交权，也可指定 review。省略部分与 invalidate 的四个选项相同。|
|`replay --at N`|回看截至 N 的历史，不执行历史指令，也不把当时的验收当作当前许可。省略 --at 查看全部。|
|`ledger BATCH STAGE --revision 1 --page 0`|按工作编号对照旧执行账本的一个切片，另可用 --file 指定库。只查执行覆盖，逻辑正确性和收件另核。|

`--root` 省略时使用当前目录。遇到回执丢失，应先用原来的 key 和完全相同的命令查询同一笔操作。replayed 为 true 表示复述旧结果。无论旧回执如何，重新读取当前状态才可判断现在能做什么。key 只对日志记录去重，跨库执行仍有重复风险。

|分组|含义|
|---|---|
|next|未交的 todo 或已失效的 stale，上游已齐全。可在本机重查或重算，不能视作重发许可。|
|review|已有 submitted 产物，接收方需要核实。|
|reusable|本项与全部祖先均为 verified，当前快照可用。|
|hold|效果未知 unknown、证据冲突 conflict、受阻 blocked 或上游尚未齐备。先查原交付，不重试。|

review 遇到缺证返回 1 并记 unknown，错投、同项重复、错版本、错来源或坏观察记 conflict。补齐独立证据后用新 key 和最新 seq 对**原版本**重新核验。若始终查不到，保留未决。此版没有自动补交或强行清除未决的入口。ledger 覆盖不全也返回 1。参数、数据或权限错误通常返回 2。

## 宿主需要提供什么

- 运行 `example` 查看完整计划。默认 version 为 1。分段模式用 `example --sealed`，version 为 2，每项另有独立来源列表 sources。每批使用唯一 id，owner、worker、receiver 必须不同。每项含 id、title、depends、inputs、artifact、target。输入和输出均为工作区内的普通单文件。上游产物用 depends 指向工作编号。拒绝环、漏引用、重名产物、目录穿越、符号链接和多硬链接文件。
- 必须存在的文件放入 inputs。可选的 watch 数组声明“没有这份文件”也是依据的情况。只有父目录可读且最后一段确实不存在时才记录缺席。文件补回或撤走都会使原依据失效。涉及工具、规则或模型变化时，把版本记录也列作输入。计划冻结后若改变任务结构应另建工作区。
- 编号采用 1 到 64 个 ASCII 字符，首位字母或数字，余下还可用点、下划线和连字符。票据和文件摘要均为小写 SHA-256 十六进制。第一版接收证据位于 `receipts/ID/版本号.json`，含 workspace、ticket、records。每条记录含 id、target、revision、digest、origin。宿主负责锁定接收位置、覆盖范围和独立来源。给同一来源换名字无法建立独立性。
- 以当前宿主的访问控制保护工作目录。数据库 corework.sqlite 使用本机明文。命令行的 --as 和 origin 是宿主交来的声明，不能验证一个人的身份。不要把含隐私的工作区、路径、凭据或原始输入放入仓库。不要在多人可写目录、网络盘或不受信任的工作区运行。
- 将 status 中的 checkpoint 保存在独立可信的位置。换机或恢复副本时用 `core --root DIR --since CHECKPOINT verify` 核对历史前缀。旧库缺少已经看过的撤权记录或出现分叉时会拒绝。未见过的变更、与检查点一起回滚的副本和恶意宿主不在保证范围内。
- 日志追加时在同一事务核对序号，状态检查结束前重读日志。文件系统和外部效果仍无法一起原子提交。应在稳定快照上核对，真实生效前由接收系统核验权限、版本和幂等标识。两次读取之间变化后恢复的文件未必能被发现，可用 invalidate 明确记录撤回。

## 环境可以主动指出什么

|命令|适用范围|
|---|---|
|`explain ID`|比较多次本地提交，指出仅一个可见输入变化且产物改变的两版。file1、watch1、dep1 按各列表顺序编号。|
|`compare FILE`|输入数组，每行是 run、inputs 和 output。inputs 把输入 ID 映射到不透明版本 ID，output 是输出版本 ID。只在同一组已记录输入下比较。|
|`suggest FILE`|输入数组，每行是唯一的 run、读取或变动的资源编号数组 reads 和随后变化的工作编号数组 changed。保留没有读写的时刻。返回共同出现数、同步资源数和可比背景中的变化方向。若记录属于同一段时间连续的过程，可加 --previous，按数组顺序将同一批输出分别对照当拍和前一拍的输入，标出两种解释始终同步的候选。不要跨停机、缺拍或多条过程拼接。|
|`discover FILE CAPABILITY`|输入能力数组，每项含版本 id、capability、依赖版本列表 requires、布尔值 active 与 tested。只返回本身及所有上游可用的候选。不会安装、执行或切换正在工作的实例。|

以上只给调查线索。固定规律、正确时间对齐和完整输入是解释差异的前提。未看见差异不代表可以删除依赖。若相同输入已产生两种输出，compare 和 explain 会报告矛盾并撤回本次全部成对建议。详见[穷举与反例](engineering/one/ENVIRONMENT.md)。

## 开发与复查

```sh
python3 -B -m unittest discover -s tests -t .
python3 -B -m unittest test_agent_core
python3 -B engineering/one/study.py --check
```

在拥有八条研究分支历史的完整仓库中，运行 `python3 -B engineering/one/dogfood.py --check`。它只在临时目录中回放，核对第十三阶段的八份 Git 目录、汇总和一个合成的漏派批次。原执行接口见[单机账本](LEDGER.md)。
