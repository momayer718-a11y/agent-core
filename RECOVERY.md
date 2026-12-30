# 分段接收与恢复

[工作区入门](WORKSPACE.md) · [从记录学习的工具](LEARNING.md) · [双线计划](engineering/two/PLAN.md)

拿到一份工作区，先运行 `core --root DIR recover`。它会列出最先应该核对的项目、缺少哪一个来源的哪几条、哪些项目受牵连，以及还能独立开始什么。要逐项查看原交付的版本和票据，用 `core --root DIR show ID`。整体验收使用 `verify`，全部可复用才返回 0。

## 在新目录走一遍

在仓库根目录用 Python 3.11+，或者安装后直接使用 `core`。下面的演示会在临时副本里走完迟到、丢失、补回和复核。没有网络请求，也不会运行清单里的产物。

```sh
python3 -B -m corework demo --sealed
```

以下命令沿用同一终端。第一份记录已经到了，另一份还在路上。用两个目录模拟工作方和接收方。为便于阅读，例子固定了无人并发写入时的日志序号。

```sh
area=$(mktemp -d)
work="$area/work"
mkdir "$area/inbox"
python3 -B -m corework example --sealed > "$area/plan.json"
python3 -B -m corework --root "$work" init "$area/plan.json"
printf 'input\n' > "$work/source.txt"
ticket=$(python3 -B -m corework --root "$work" resume draft)
printf 'article\n' > "$work/draft.txt"
python3 -B -m corework --root "$work" submit draft --ticket "$ticket" --as writer --key draft1
```

接收方从自己手里的材料形成两条观察。这里的来源与总数是为了演示而设定的条件。两条观察对应同一次实际操作，所以使用相同的效果编号。结束清单可以先到，也可以最后到。

```sh
printf 'article\n' > "$area/inbox/article"
printf '{"desk-log":1,"archive-log":1}\n' > "$area/inbox/totals.json"
python3 -B -m corework seal "$area/inbox/totals.json" --workspace edition2 --origin reader \
  --ticket "$ticket" > "$area/end.json"
for source in desk-log archive-log
do
  python3 -B -m corework part "$area/inbox/article" --workspace edition2 --ticket "$ticket" \
    --origin reader --item draft --revision 1 --target desk --effect received17 \
    --source "$source" --position 1 > "$area/$source.json"
done
python3 -B -m corework --root "$work" collect draft "$area/end.json" --as reader --at 2 --key close1
python3 -B -m corework --root "$work" collect draft "$area/desk-log.json" --as reader --at 3 --key part1
python3 -B -m corework --root "$work" recover
```

此时应看到 `archive-log` 缺第 1 条，图表可以继续，合并报告仍需等待。接收方补回的是另一份已经存在的证据。无需再提交文章。

```sh
python3 -B -m corework --root "$work" collect draft "$area/archive-log.json" --as reader --at 4 --key part2
python3 -B -m corework --root "$work" review draft --as reader --at 5 --key confirm1
python3 -B -m corework --root "$work" recover --json
python3 -B -m corework --root "$work" show draft
```

现在只有 `draft` 可复用。图表尚未提交，因此整份计划没有完成。实际交接时先读取当前 `seq`，把它作为 `--at` 使用。若其他人已经写入，重新查看现场。将 `checkpoint` 另存于受信位置，接手时用 `core --root DIR --since CHECKPOINT recover` 排除历史缺失或分叉。

## 工作区怎样判断

|看到的事实|应当怎么做|
|---|---|
|没有独立的结束清单|找接收方确认全部来源的最终范围。不可把当前最大位置当成终点。|
|位置缺失，例如第 2 至 4 条|只找这些位置的原记录。其他来源的同一作用读数不能代填缺口。|
|完整记录里的实际效果编号唯一|仍需 `review`。核对版本、目标、文件字节、票据和权限后，再按当前 `verify` 判断。|
|同一票据有两个效果编号，或者不同票据共用了一个|保留冲突交由接收方查明。重复读同一票的同一效果不会新增一次交付。|
|收件核验已通过，输入却变了|已过期的项目和依赖它的结果需要重查。若收件效果仍未知，不能借换版绕过暂停。|
|旧的已核验证据丢失|先只读找回，勿重发。若已登记未知，用新操作键收录找回的原记录，再按原票复核。|
|计划中一项有上游阻塞|先处理 `roots` 列出的起点。上游通过后刷新，下一层自身的问题可能才暴露。|

`recover` 和 `status` 是当前采样。它们不写历史。需要把失联或冲突留给下一班时，应由接收方执行一次 `review`。未知和冲突会写一条事实，命令返回 1。参数错误、现场序号过期等返回 2。相同操作键和相同命令只读回旧回执，不能用它作为当前通过证明，也不会自动补装丢失的文件。

## 适用约定

- 第二版计划固定每项 `sources`，不可混用第一版的单一回执文件。各来源编号独立，位置从 1 开始，结束总数允许 0 至 2⁶³−1。所有来源都报零仍然没有效果证据。结束清单只有接收方可以登记，必须独立于当前能看到的记录。已登记范围不能事后缩小。位置按已见条目计算，不按终点展开。
- 每个 `part` 使用接收方实际持有的字节。接收方提供真实的、在整个工作区内一项实际效果只对应一张票的稳定编号。若只能保证在某个系统内唯一，宿主必须先将来源系统纳入编号。两个观察源记录同一次操作时仍使用同一编号。来源命名、角色字串和本地摘要都不能凭空证明这种对应。
- 只有同票、同一核验授权代次、完整证据内容一致、期间没有已登记冲突，才允许找回原来的上游通过记录。否则下游不能继承原核验。一次读到损坏文件后若登记了冲突，即使后来修复也会切断原记录。已登记的互相矛盾的结束数、越界、错投、多次实际作用或跨票占用不能靠删除文件解除。需独立对账，保留原历史。工具没有自动删除冲突或自动重发的入口。
- `collect` 只保存接收方资料。块以规范 JSON 的摘要命名，放在 `receipts/ID/版本号/` 下。先原子创建不可覆盖的块，再按预期日志序号登记索引。只有文件和索引都在、读回内容符合时才计入覆盖。进程若在两步之间退出，孤立块不计数。核实日志后可重试原样登记。若登记已完成而响应丢失，旧键只重读。尚未登记的新资料不能自动被发现，宿主需保证所有相关接收记录纳入这份范围。
- 仅适合受信 POSIX 本机目录，要求普通文件、硬链接与目录同步。正文与 SQLite 日志均为明文。宿主负责身份、目录权限、各来源的独立完整性，以及避免在读取中改写文件或替换目录。读取命令不会扫工作区以外的业务系统。可以识别安装器在硬链接后退出遗留的同目录临时名，其他硬链接、符号链接和异物不能当成有效证明。进程退出测试不涵盖断电、磁盘损坏或恶意管理员。

## 与旧版共存

版本 1 的计划、`receipt`、检查点和执行账本保留原语义，不会自动转换。对旧工作区也可使用 `recover` 定位依赖起点，旧计划没有位置清单，不能补推缺失区间。计划的版本号与 Python 包的版本号是两件事。新建分段计划用 `example --sealed`，在不同目录初始化。
