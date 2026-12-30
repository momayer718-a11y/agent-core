# 复算和读数说明

[报告](REPORT.md) · [计划](PLAN.md) · [工程接口](ASOF.md) · [校验入口](verify.py)

在只包含本目录的独立副本里运行 `python3.14 -B verify.py`。保留断言，无需网络、依赖安装或其他目录。入口先核对 [SHA256SUMS.txt](SHA256SUMS.txt)，再在内存中重建每份表、例子、图和交接输入。校验结束再次比对。摘要用于发现本组文件的缺失或变化，版本归属另由发布的提交确定。

## 查询与观察

开发用 dev，留出用 test。所有表均为 UTF-8。部分字段是可带前导零的序列，读取时保留字符串。设备名 tank、wheel、window 依次为平衡槽、转轮、短时占用。工位号从 0 起，轮次从 1 起。编号只在同设备、同阶段内使用。

- [开发训练](dev_training.json)与[留出训练](test_training.json)中每个工位依次给出旧 X 串、起自第 3 轮的旧 Y 串、旧查询结果。规则含 proposal、offsets、table。对输入按 offsets 顺序排，第一位作最低位，得到查表下标。表来自旧工作。设备常数、实际更新和干预只在[造数侧](machines.py)。
- [开发整表判断](dev_marks.csv)与[留出整表判断](test_marks.csv)每行对应一种传感流 slot。word 是[登记](PLAN.md)中从 0 起的输入字编号。profile 按计划八种送达依次为 clear、edge、late、overtake、anchors、half、weave、silent。mode 为 clean、once、twice。target 为 −1 表示无干预，j 为首次翻转的轮次。整表判断的六列各含 24 个字符。每轮先记请求前，再记当场。每个字符是十进制 0 至 7，按二进制从低到高第 i 位为 1 表示暂停工位 i。
- [开发运行](dev_runs.csv)与[留出运行](test_runs.csv)按 slot 复用同一整表判断。hidden 是暗换，共用相应正常流。perm 为按字典序列出的三工位排列编号，从 0 起，分别替换请求字里的 a、b、c。outcomes 以点分隔，十二次实际结果都保留，含暂停时本来也会产生的结果。feedback 为 13 个工位掩码，依次表示按反馈停用的基线在每轮开始和全程结束时的判断。
- [开发时序](dev_log.csv)和[留出时序](test_log.csv)均由[执行程序](trial.py)串行生成，每个设备独立重置。fit 记录训练与冻结结果，start 记录接手进程的初始输入与方法名。pre、spot 包括截止、这批新增的已到行、判断和反馈基线，只有 spot 提供当轮的请求排列。reveal 是本轮实际结果。每条记录将轮次、阶段名和内容按键排序、不带多余空格序列化为 JSON，bytes 给出字节数。前一摘要的原始字节与本条内容连接后算 SHA-256，起点为 32 个零字节。独立程序按公开设计重建全部内容并逐项比对。可复查的重放记录不能证明外部系统一定按这些时刻运行。

## 方法和得分

keep 一直沿用旧表，feedback 只在得到某工位错误反馈后停用。rank 忽略发生时标，按送达次序重编号。latest 只核对当前最新 Y 和已有 X。row 允许所有 Y，但逐行要求所需 X 齐全。partial 接受不完整行，只有该行孤立无解时才停。joint 要求所有行的缺位能共同补齐。[接手进程](monitor.py)只用已到证据，后三种时标对齐的方法都允许迟到行参与核对。backfill 事后运行，把所有最终送达的读数改按发生时刻投入 joint，是不可用于在线决策的负对照。

[开发](dev_scores.csv)与[留出](test_scores.csv)按设备、送达、干预、方法分组。[计分程序](measure.py)对每次首错都使用被冻结的原判断。表内计数满足以下关系。

- runs = clean + bad_runs。clean 是全程没有错答，包含部分受过干预的运行，和 mode 里的 clean 不同。
- bad_runs = early + spot + after + never。四列表示首错工位首次暂停的相对时机。即使只在最后一次反馈后暂停，也算 after。lead 只对 early 求和，取首错轮次减首次暂停轮次。[开发分布](dev_lead.csv)和[留出分布](test_lead.csv)列出每个提前整轮数下的提前次数。
- correct = retained + cost，wrong = left + saved，held = saved + cost。clean_held 是所有全程无错运行中暂停的查询数。未答 unanswered 和结果未回 pending 均为 0，由主程序和独立核对确认。本组没有把读数缺失当成结果缺失。
- matched_first、matched_saved、matched_cost 是对十二种起点的固定区间对照求和。除以 12 才能和对应方法比较。每条运行若暂停 H 笔，则每个查询在十二个区间里恰好被覆盖 H 次。对照不使用错误位置选择区间。

[开发成对差异](dev_pairs.csv)与[留出成对差异](test_pairs.csv)中，fake_early 计回填才算作提前的次数。inflated_runs、inflated_rounds 仅计两者原本都提前而回填又多算整轮的情况。三列 over 表示前者提前而后者没有提前。earlier_partial 和 earlier_joint 还包括都提前但前者先暂停的情况。joint_only_early 是联合提前而完整行判断直到结束都没标出。例子中的 alarm_index 从 0 起，偶数为请求前，奇数为当场，24 只可能是最后反馈之后，空值表示未标或没有首错。

## 机制与交接面

[反证表](witnesses.csv)以 ?、0、1 表示未知和两个已见值，最后四列是最晚一格的到达拍数。[时刻表](times.csv)只对不相容观察加总 arrival_sum。earlier_ticks 是回填多算的拍数合计，严格截止需在到达拍数上加一。[宽度表](widths.csv)的 size1 至 size6 是对应格数的极小反证个数。

[交接状态表](states.csv)区分 X 全见时的 complete 和允许缺失时的 classes，另列最少固定消息位数及逐位摘要的组数。[逐次交接](transfer.csv)的 runs 按接手类而非原 X 观察计，updates 计实际逐次到达，prefixes 含每条的初始判断。rejected 只计最终无解的条数。详见[证明与示例](CAPACITY.md)。
