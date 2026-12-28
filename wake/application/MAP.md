# 哪些成果可以带走

口径取自[执行契约](../../LEDGER.md)、[研究地图](../../RESEARCH.md)、[路线图](../../ROADMAP.md)和本版各目录。A 可在受信单机离线用，B 仅建议有防护的影子验证，C 可复用实验和反例，D 能力缺失或仅设计。级别按所述用途划分。标有「本测」的是这次运行的范围，其他行只引原仓证据。各路径相对仓库根。

|级别与用途|代码入口|证据与价值|前提和缺口|
|---|---|---|---|
|A 固定范围和资源|agent_core.py Store.create/change/get/claim|本测公开测试及四进程争抢。工作键和额度一起占用|本机 SQLite 与可信调度。角色字符串不鉴权，finish 不证明业务齐全|
|A 恢复已知结果|Store.settle/claim、demo.py|本测重启复用与拒绝漂移。可减少重复计算|完整输入和模型绑定。撤回状态需另外传递|
|A 未决清单，D 自动认定效果|Store.sweep/pending/settle|本测三次强退。可隔离未决，伪结果也能登记|宿主安排扫描、查外账与停旧写者。没有自动无效果裁决|
|B 交接检查|discovery/handoff.py、document.py、revalidate.py、crashes.py|discovery/README.md 的正文反例和本测 shadow.py 的独立计词|需当前原文与独立真值。锚点齐不能推出语义一致|
|B 进程故障演练|rehearsal/operator_host.py、replica.py、lifetime.py|rehearsal/README.md 的同副本不同未来，适合恢复演练|需控制写者寿命，单独恢复数据库不够|
|B 证据与范围|frontiers/inference/engine.py、context_os/broker.py|本测撤回与公开测试，复查替代依据和隔离读取|显式图和可信覆盖声明。未连接账本与实际权限系统|
|C 决策与执行原型|research/experiments.py、frontiers/kernel/lab.py|research/README.md、frontiers/README.md 有信息价值及挂起补证对照|动作、损失和验收规则由实验提供|
|C 调度与组合|frontiers/reproduce.py 及 expected.json|allocation、compiler、flow、coordination 比较询问、扫描、等待和匹配。composition、refinement、specialization、attribution 检查合并、拆分、特化和归因|模拟成本、覆盖和动作为前提，不能预测真实吞吐或责任|
|B 能力目录核查|capability_discovery/registry.py、challenge.py、handoff.py|本测 test_registry 七项；REGISTRY.md 记录撤回与旧句柄边界|依赖需显式登记。还需复查替代项和隔离陌生代码|
|C 工具发明与传递|invention/study.py、inheritance/reproduce.py、generations/replay.py|各 README 的新问题与检查器退化案例，可做缺件回归集|特定任务和宿主。沿用工具不保证正确|
|C 环境选择与干预|worlds/replay.py、shoal/verify.py、mosaic/rawcheck.py、contact/verify.py、commons/verify.py、regrowth/crosscheck.py|各目录 README 或 FINDINGS 记录置换、选择偏差、迁移失败、接触、公共桌面和去说明对照|保留题面、样本构成和访问机会，不能推断自主组织|
|C 作用传递|loam/check.py、canopy/world.py、renewal/kin/toll/twins/dormant/crosscheck.py|五代采集、六种干预和 renewal 中 pilot、breath、kin、toll、twins、dormant 的系列对照，区分延续与重建|固定规律可重造相同结果，不能凭终态认祖|
|A 特定面板复算，C 身份解释|afterlight/world.py、verify.py、reproduce.py|本测合成重建及单字段扰动。RECOGNITION.md、prism 与 relay 提供等价历史、顺序与接力对照|要从原动作重建，单查派生表不足。无通用环境协议|
|C 审阅索引，D 未运行设计|atlas/README.md、fieldnotes/README.md、silt/world.py、residue/world.py|可定位算式、失败和后续设计|索引不提供私有原始回执。设计不计入样本|
|D 生产互操作|ROADMAP.md 待验收条目|可直接转成未来验收清单|缺版本化交换契约、独立授权、跨机排他、外账查证和受控恢复证据|

五个拟议方向没有在这里计为已交付。影子读取和故障注入属于本轮装置，未加入主程序。
