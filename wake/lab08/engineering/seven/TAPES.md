# 如何读回每一件

[运输与设备](plant.py) · [读者](reader.py) · [归档](archive.py) · [首项入口](transfer.py)

每批各自编号，不跨批拼接。所有轮次、位置、前缀记录和编号从零起。四位排列、两位线路和五位动作均保留前导零。

- cases 是日程表。wire 是 P 走的两个位置。first 为 0 表示 P 是甲，1 表示 P 是乙。prefix 正负给出前一批普通工作的顺序，长度取绝对值。tempo 指五件用的速度档，order 按读表位置依次给出该位置是第几个基础值。target 是逐件比较两种行动所得的五位动作。usefulP、usefulF 为第 4 至 11 轮相对从来立即省下的工作拍数。
- 用 plan 找 journeys。斜线分轮，点分数值。依次为 P、F 发车，P、F 就绪和该件四个局部读数。相同物理清单只存一次。
- runs 给出每个日程、每种做法的 tape 编号。用它找 traces。斜线分轮，每轮五位依次为 F 等待、P 和 F 在启动器的排队、P 和 F 在收件机的排队。P 总是立即。启动器排队含复位。就绪加等待加启动器排队加二等于完成拍，再加收件排队和三等于离开拍。相同码串只存一次。
- bills 按甲乙列出全程账。ready、travel、exit 分别汇总从就绪至完成、从发车至完成、从发车到收件结束。worst 为单件就绪至完成最长时间，late 为该值超过四的件数。queue、pickup 为两处排队总量。save、out_save 为照旧减本法的完成与收件节省，负数是损失。prep_save、prep_room 为第 12 轮至末五件之前相对照旧的完成节省，以及相对逐件可取上界还要多花的时间。end_save 为末五件相对照旧省下的完成时间。
- runs 中 word 是末五件实际动作。runs、singles、multi、edge 为偏离段、确定单例、连续多件和触及任一边界的段数。catch、misuse、miss 为逐件用对例外、误用、漏用的次数。fit 要求五位都对，first_y 只查第二位。harm、later、more_queue 分别记全程是否有人完成更晚、收件更晚或下游排队更久。exit_wins 是末五件中 F 的收件节省件数。strict 按登记仅用于 10101 层，要求 fit、两单例、无 harm 和 later。stable_queue 还要求没有 more_queue。two_exits 在 strict 上要求两次都真的早收件。summary 逐列求和，末十列把账重新排成 P、F。n 为日程数。
- edits 逐件列出主规则截至当时的等待记录数、快件数、可用关系数、判快数、理由和动作。one 为经历不足，none 为没有可解释关系，split 为有分歧，slow 和 free 为一致预测。empty、swap、shift 是清空、交换、轮移旧经历后对这一件的选择。无可交换留空。flips 是十六进制，最低位对应最早一件有记录的等待，置位表示仅删除该条就会使本次动作翻转。

上述文件均只记实做或原前缀下明确给出的场外核对。无当前结果或后果反馈给决定。
