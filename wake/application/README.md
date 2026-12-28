# 现有成果与工程准入
独立离线验收 v1，基线 e04a314920657ba3944ecd13094ede9668e5568d。无访客、模型推理调用或业务数据。只评已发布能力。

## 进度
- 已固定[计划与判据](PLAN.md)。
- 校准完成。Python 3.14.7 执行 `python3.14 -B -m unittest -v test_agent_core`，绑定与重启、预算、并发上限、提供方回执复用、争抢、范围与收尾、超时 7/7 通过，失败、错误、跳过均为 0。该组未覆盖实际进程终止。
- [账本](ledger.py) 2 个场景。`python3.14 -B -m wake.application.ledger`。子进程计词、结算、重复同回执后退出，重开命中 3，实扣 2、持有 0，同键换文和换模型均拒绝。另一个空账本四进程同步争领，1/4 取得尝试、3/4 已领取，仅一笔待决持有 4。未测跨机文件锁。
- [断点](crash.py) `python3.14 -B -m wake.application.crash`。3 个新库各强退一次，效果文件数依次为 0、1、0。3/3 扫描前拒绝重领，模拟恰到截止时扫描后均 unknown、持有 4、阻止恢复。第一例留待决。第二例读取已同步落盘文件后对账得到 3。第三例无文件，自报 99 仍成功并可复用。后两例普通提交、缺提供方字段、冲突复交均拒绝，一致复交不重复扣费。问题在于谁独立核实来源和无效果的事实。
- [证据](evidence.py) `python3.14 -B -m wake.application.evidence`。2 张图各撤 a 一次。仅 a 支持时直接与间接两项转未知，有备用 b 时两项均保留，无关项两次均保留。原请求仍 2/2 命中 3，同键更新 epoch 则 2/2 拒绝，包含仍有支持的场景。需由宿主另查当前依赖，如何避免整批失效仍待验证。
- 补充校准 `python3.14 -B -m unittest -v frontiers.inference.test_inference frontiers.context_os.test_context capability_discovery.test_registry`，分别 9/9、10/10、7/7 通过，无跳过、失败或错误。仅覆盖列出模块。
- [只读影子演示](shadow.py) 在仓库根运行 `python3.14 -B -m wake.application.shadow`。甲用 Store 生成单条合成记录后退出，乙用只读 SQLite 和正则计数。6 个独立库，完整例 agree，缺源 missing，同词数换文 binding，撤权 denied，未知 hold，错误输出 99 review。6/6 数据库字节未变。权限位由装置提供，乙依赖当前表结构和共用摘要函数，没有通用授权或互操作保证。
- [复放](environment.py) `python3.14 -B -m wake.application.environment`。1 个 288 条的合成面板重建两次相同，机械最优 288/288。每次只改首个二阶段位置，删记录、改场值、改交接、改得分均拒绝。仅换动作日志，`verify.audit` 接受，`world.derive` 重算与记录不等。5 个扰动拦下 4 个。该反例只针对独立调用 audit，不能外推完整复算链。
- [检查器](check.py) 已按[逐项期望](expected.json)复算 5/5 组，包括日志与派生记录不一致和自报 99 的反例。根目录执行 `python3.14 -B -m wake.application.check`。复现成功仅表示观察一致。
- 补充完整流程 `python3.14 -B -m afterlight.reproduce` 退出 0。四组历史材料覆盖 792 次，摘要含 2304 个动作、2306 条命令、严格例外 1 和封存后命令 1，保留[原审计](../../afterlight/AUDIT.md)。未查私有身份与原始历史分支，未向完整流程注入错误。
- 事后追加[截止点对照](deadline.py) `python3.14 -B -m wake.application.deadline`。前面均先扫描，故另建两库在相同相对截止点领第二页。未扫时成功，两笔 running 共持有 8。先扫则 paused，一笔 unknown 持有 4。不同页没有重复领取同键。扫描停摆时谁关闭新派发，须在宿主验收。
- [现有成果清单](MAP.md) 按入口列出证据、适用前提和缺口，区分本测与原仓材料。

## 已完成
[工程验收报告](REPORT.md) · [机器可读结果](summary.json) · [能力分级](MAP.md)

先试只读接班。仓库根运行 `python3.14 -B -m wake.application.shadow`，无需参数。运行 `python3.14 -B -m wake.application.check` 和 `python3.14 -B -m wake.application.deadline` 核对 21 个合成场景版本。自动判定外部效果仍不具备准入条件。
