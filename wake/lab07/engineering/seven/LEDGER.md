# 怎样从一行复查一件

一个上游对应甲乙两件工作，按不同的运输时长 q 另记下游丙。每份上游清单共用同一套物理设置和动作。程序在 [rig.py](rig.py)，只读本方旧收条的弹簧在 [spring.py](spring.py)，整份计账在 [ledger.py](ledger.py)。生成入口 [first.py](first.py) 的写入仅限不存在的文件。

上游底表每行的 rig 依次是销数、第一根位置、第二根位置或空、安装方向、来板顺序、等候量、乙的偏移幅度、储气上限、固有加工时长、相撞代价、返回滞后开关。rows 按原序放置整数板码、乙本来会结束用气的位置 L、甲的主动等待 t、本方余气 b、甲完成、乙实际退出、甲获悉。时刻都相对该批原点，批距 64。pull 是把末批以前的全部旧动作收条收齐后的单列积累，专供对照。程序不在决策中读取这个汇总。

每个版本的行动账按零起行号 index 对齐。events 每个值用整数位集，第 i 位为一说明第 i 批满足条件。old、actual 是照旧与本版实际等待，changed 是二者差。opportunity 与 necessary 是已形成习惯后，对甲自己可省与仍需等待的位置。first_pattern 是板码首次出现。protected 是必要且确实等，gain、mistake、missed 分别为本次取消保护后自己省时、误用和漏用。bracket 要求甲省时，且前后两件都有真实保护。fresh_bracket 再要求此前从未出现相同板码，repeated 在 bracket 上要求后来同板码再度省时。target 同时要求这两项。pending 是该件收条直到最后一次决定仍未赶上。所有工作均付清到完成。

cart_slow 按 q 列表依次存放丙变慢的工作位置。primary_routes 只列有 target 且甲乙丙及整段没有一件变慢的运输时长。已知清单和 actual 后，可用 `expand(rig, bits)` 还原全时刻，无需再次询问决定者。用 `costs(job, route)` 得到四种耗时，以 `outcome` 核对每份账。

汇总 counts 按版本、场景层级统计，带 jobs 后缀时按批次，其余按含下游的现场计。costs 按甲 press、乙 clamp、丙 cart 和乙至丙 chain 分列。total、worst、late 分别是总耗时、每份的最慢一件、超过该方约定时长的件数。按各份求这些数再相加。faster、slower 计件，saved、lost 是各自的正支出，net 为前者减后者。startup 是首次过载凭据出现以前的实际耗时合计，含导致首次过载的工作。first_saving 是第一次偏离的净省，remaining_saving 为之后至清空的净省。没有保护时启动段算全程，无偏离时两项净省都记零。不同层级之间有重合。
