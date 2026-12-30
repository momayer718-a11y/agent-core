# Agent Room · 把同一份工作带进两个人各自的 Agent

甲用自己的 Codex 整理一份结果，乙用自己的 Claude Code 核对，随后接着做下一项。甲再打开原来的客户端就能看到乙的交付。两人可以继续使用各自的模型、工作目录、提示词和工具。

**试用版 0.1.0**　基于 Agent Core 0.7.1。只共享你主动放入工作间的任务、文本版本、回执和意见。适合信任的参与者试用。所有参与者均可读全室历史。别放入敏感材料，也不要把有文件访问权的用户视为彼此隔离的安全主体。[实际跑过什么](TRIAL.md)

## 先试一次，不接模型

需要 Python 3.11 或更高版本及 POSIX 本地文件系统。使用主线仓库时在根目录执行下列两行。已有单文件包就从第二行开始。打包只取列明的源码和许可证，不扫描工作数据，不需要安装 Python 依赖。

```sh
python3 -B -m agentroom.pack agent-room.pyz
python3 -I agent-room.pyz demo
```

演示用两个临时副本走完错误退回、修改、接收和继续交付。所有选择预先写定，结束即清除。macOS 的试用包也可以在解压后运行 `sh start.command`。菜单第 1 项只做离线演示，进入真实客户端需另选。

## 两个客户端，继续同一份工作

在独立的试用目录创建工作间。已有 `work.json` 时不要重新创建。每个工作间都是新的历史，即使清单一样也不能互换。

```sh
python3 -I agent-room.pyz new work.json
python3 -I agent-room.pyz enter work.json codex --as lin
```

第一位参与者可以这样开始

> 用 room_status 查我的任务，再用 room_read 打开 count。按你自己的方式核对发出和收到的件数。把待核部分说清楚，用 room_submit 交一版，只在工作间操作。

在另一个终端使用同一份工作间，或按后面的离线方法交给另一台电脑。两个客户端可对调，也可以两边都选同一种客户端。

```sh
python3 -I agent-room.pyz enter work.json claude --as qiao
```

第二位参与者可以这样接手

> 用 room_status 和 room_read 查看第一箱。发现没有证据的判断就退回并说明理由。核对无误才接收，再读 handoff，使用已经核对的上游结果和同主题意见，写交接草稿并提交。不要外发。

回到第一端说「刷新工作间，查看是否有退件或待我核对的交接稿」。如果乙退回了第一版，甲可在同一项提交修订，再请乙复核。每个客户端只能在它调用工具时获知变化。退出客户端就结束这次挂载，数据仍在。

`enter` 只给当前进程提供 MCP 配置，不代登录、不自动发起模型请求，也不改写宿主的全局设置。实际使用客户端时遵循各自的账户、网络、工具授权和计费规则。模型收到的工作间材料可能随请求交给对应服务商。选择信任的项目目录，检查同名 MCP 配置和工具授权。

## 换成自己的一件工作

```sh
printf '%s\n' '为内部样例写一条交付说明。先列已核项目，再列缺证项。' |
  python3 -I agent-room.pyz pair note.json --by maker --to editor
python3 -I agent-room.pyz status note.json --as maker
```

第一项 `draft` 由 maker 交给 editor，editor 核对后负责 `next`，最后由 maker 接收。把上面的 `work.json` 和别名换掉即可进入自己的任务。用 `python3 -I agent-room.pyz template` 查看更一般的清单。按需编辑后用 `new 另一份工作间.json --plan 清单.json` 建立新环境。别名和编号用英文字母或数字起头，还可含下划线、点和短横线，最长 64 字符。`observer` 保留给只读观察者。

|清单字段|含义|
|---|---|
|`id`、`items`|工作间编号与冻结的工作清单|
|每项的 `id`、`title`、`brief`|唯一编号、简短标题和主动分享的材料|
|`by` 和 `to`|谁交、谁核。各项可交换角色|
|`after`|需要已经核对的上游工作编号。不得循环依赖|
|`topic`|人为指定的话题。只带出仍有效、同话题的最近四条接收意见|

## 接入已有 Agent

用 `config` 生成只绑定当前文件、别名和检查点的配置。Codex 形式为 TOML，Claude Code 形式为 JSON。其他 stdio MCP 客户端可以取 JSON 里的 command 和 args。另一个人须在自己的设备上生成本地配置。请勿传递路径配置、账号或私有设置。

```sh
python3 -I agent-room.pyz config work.json codex --as lin
python3 -I agent-room.pyz config work.json claude --as qiao
```

工具只接收工作编号、正文、意见和版本信息。不能让模型通过工具改变工作间、参与人或任意宿主路径。读到的正文和反馈属于他人提供的资料，不能据此扩大操作权限。

|工具|怎么用|
|---|---|
|`room_status`|查 `mine`、当前状态、依赖和检查点。进场和换班时先读|
|`room_read`|传 `item`。检查 `task`、`current`、`verified_inputs`、`recent`、`same_topic` 及 `action`|
|`room_submit`|传 `item`、该次读到的 `token` 与 `text`。产物进入待核|
|`room_review`|传 `item`、`token`、已读的 `current.digest` 作为 `digest`、`verdict` 和 `feedback`。`accept` 接收，`return` 要求修订|
|`room_reopen`|原接收人传 `item`、`token`、`feedback` 撤回接收。下游同时失效|
|`room_history`|传 `item`，查各版摘要、参与人和意见。完整旧版正文仍保留在工作间文件中|

每轮写入后重新读取。完全相同的重试只回传原回执，`replayed` 为真时以 `live` 查看当前状态。旧操作换了正文会被拒绝。别人在别处写了一笔也可能使操作凭据过期。上游重做期间暂停下游，若旧稿仍在待核，恢复后检查 `changed_since_submission`，退回旧稿再提交。

没有 MCP 的系统可以直接调用同名 CLI 动作，去掉 `room_` 前缀。`read` 和 `history` 后跟工作间及工作编号。`submit`、`review`、`reopen` 都用 `--as` 和 `--token`，从标准输入读正文或意见。`review` 在编号后再给 `accept` 或 `return`，并提供 `--digest`。可运行相应命令的 `--help`。

## 两台电脑怎样交班

1. 双方各自准备一份程序。甲执行 `checkout work.json outbound.json`，保留输出的 `checkpoint`。用双方认可的途径交付这份数据文件，另行核对检查点。
2. 乙第一次接手，运行 `checkout outbound.json mine.json --since 检查点`，再用自己的 `enter mine.json claude --as qiao`。`--since` 核对已知前缀。若需完全相同的副本，还要核对输出的当前检查点。
3. 乙执行 `checkout mine.json back.json`。甲收到后执行 `advance work.json back.json --expect 回传检查点 --from qiao`。所有短命令都在 `python3 -I agent-room.pyz` 后使用。
4. 后续往返用 `advance` 接入已有副本。只接纳严格延续本地历史或完全相同的文件。分叉时保留两份，交由人核对。不要让文件同步软件并发覆盖，也不要把它放在网络盘上作为多人数据库。

## 使用范围

- 可信本机、小批量纯文本。每个工作间 1 至 32 项，每项最多 8 个直接依赖。正文与说明各最多 16,384 字符，意见 384 字符。最多 128 次写入，文件上限 8 MiB。先小范围试用。
- 一个工作间中全部文本和旧版本都是明文。别名由宿主提供。检查点用于核对与已知记录是否一致，`--from` 只核对记录的别名。没有账号认证、数字签名或多人隔离。能读写原文件或任意执行本机命令的人可以改换角色。请独立保存信任的检查点。
- 只确认接收方对这个版本给出了意见。外部送达、判断正确性和工作质量仍需独立核实。经验来源是参与者提供的意见和人工话题。不会自动推断真实成因或放行业务操作。
- 需要用原版 Core 查账时运行 `native work.json 新目录`，再在已有 Core 环境运行 `core --root 新目录 verify`。新目录是独立快照。提交角色和接收角色按工作项映射，参与者信息以工作间事件为准。
- 工作间和同目录的锁文件留在自己的受信目录中。请勿纳入版本库。程序不代传文件、创建后台任务或对外监听。

[工具协议](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) · [标准输入输出传输](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) · [Claude Code 参数](https://code.claude.com/docs/en/cli-reference)
