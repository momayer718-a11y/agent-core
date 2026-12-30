# 如何复查一件例外

[结论与边界](REPORT.md) · [事前计划](PLAN.md) · [开封前登记](HOLD.md) · [留出结果](TRANSFER.md)

整个目录仅依赖 Python 标准库。轮次从零起。下列命令都在本期目录执行，不创建数据文件。

```sh
python3.14 -B verify.py
python3.14 -B explain.py
python3.14 -B explain.py --mode K --route C1 --case 011_100_000_1_1 --at 37
python3.14 -B explain.py --mode K --route C1 --case 011_100_001_1_1 --at 37
python3.14 -B -m unittest test_maskvote
```

[复核入口](verify.py) 核对 [全部文件摘要](SHA256.txt) 和 [开封前方法摘要](FROZEN.txt)。再跑模块测试和列举、内存重建两批记录、逐字节比对、独立时钟与各项核查。完整复算要比单件示例久。清单是完整性核对，来源和历史另按提交顺序查。生成脚本带有新建数据的入口，不需要手动运行。

[单件解释](explain.py) 按 [独立时钟](clockwork.py) 重建。默认是开发组 D1 的 Y。X、Y、Z 分别选择该策略实际轨迹中的首个严格单件，若没有会明示。K 要给出考察窗内普通件的轮次，它问的是若只改这一件，即使无人建议改也可复算。keep 与 release 两列分别给出照旧与例外两种情况下该轮开始时的 C、D 主动等待。四列费用均为例外减照旧。now 是当件，pre 为随后尚未进入循环的工作，cycle 打印完整一圈。后续固定 A 等待只用于归因。

## 找到原始记录

`dev_` 为开发，`hold_` 为留出。现场名依次是 b、c、d、备料移位 s、提前相位 h，用下划线连接。前三串描述 B、C、D 各自节律，位数 L 决定分母。考察窗分别为第 36 至 50 轮、第 46 至 65 轮。按 b 值拆分轨迹和单件表。同一任务在不同策略、不同接法及附加变体下多次比较。

- `x_串.csv` 含全程立即 I、记住等待 K、只看本件间隔 N、从未提前的 K 对照 R、首门版 X、从 X 首次例外起永久立即的 P、逐轮投票和考察窗指标。first 为首个严格单件，空为没有。strict 是严格单件数量。
- `y_串.csv` 含前后排队版 Y、相应的 P、投票和旧等待是否确有益 old。XK、YK 是保持 K 行为时两版给的投票。Xv、Yv 及相应投票对应改变第二道备料相位的变体。这几项只存考察窗，其余轨迹从第零轮起。
- `z_串.csv` 为相似三件版 Z。refs 与 shadow_refs 分别按实际和 K 两种历史，逐条存有后续决定可用的短间隔经历。零表示未找到参照，其余低七位为参照起始轮加一，最高位表示警示。actions 与 shadow 只列考察窗，每个十进制数码依次用 0 表示无提议，1 表示允许，2 表示否决。
- 留出中 T 开头的轨迹值用 [字典](receipts.py) 在 `hold_words_*.csv` 查原串。可如下恢复对应表，两个批次用相同表头。

```python
from pathlib import Path
from receipts import expand
from clockwork import read

tables = expand({p.name[5:]: p.read_bytes() for p in Path(".").glob("hold_*.csv")})
row = next(read(tables, "x_0000.csv"))
print(row["case"], row["route"], list(bytes.fromhex(row["X"])))
```

全程轨迹每轮两个十六进制字符。逐位权重 64、32、16、8、4、2、1 对应 A 主动等、首门准备、回程排队、C 主动等、C 排队、D 主动等、D 排队。后四位只供核对。A 总耗时为两道备料加 4、回程延迟、主动等待、两倍首门准备、回程排队。B 为 1 加首门准备，C 和 D 分别为 3 和 2 加自己的主动等和排队。

投票每轮也占两位十六进制字符。权重 1、2、4 是原提议、删除最新经历后的提议、循环错配后果后的提议。8、16、32、64 分别表示选取空集、只看 u、只看 v、同时看 u 和 v，可以多选。128 表示完整组合在最近经历中缺席。投票需要默认已经建立、当前间隔不短才有机会执行。

## 配对后果与汇总

`fixed_串.csv` 对 K 的所有普通时机逐件重放。固定 b、c、d、h、接法、轮次后，s 只影响 A 两侧同增同减的备料费用，故实物表不重复存 s。判断是否允许仍须按各个 s 读投票。`single_串.csv` 和 `z_pulses.csv` 则按真实首件重放，每个输入每种策略最多一条。

- now 是当件差额。merge 从下一件算一，指两边下游等待位首次同时相同的时点，负一为永不会合。transient 为不含当件的过渡轮数，period 为连同输入相位一起重复的周期。pre 计当件和过渡，loop 只计之后一整个周期。费用差额为取消减保留，单位为拍。
- actions 对 C、D 依次取权重 2、1，表示周期内出现主动等待差。times 按 A、B、C、D 依次取 8、4、2、1，表示周期内出现耗时差。worse 用同样位序，涵盖当件、过渡和循环，只要变慢过就置位。按位判断不等于看净总量。
- first、second、z_decisions 表汇总实际选择。all 是全体，old 是旧等待让 A、B 各自总量少且最慢不增的输入。second 中 old_X 给出 X 的同一子集。各 bills 表中比较名末尾为新方案减基准。up 和 down 数总量增减的输入，slower 和 faster 数逐件慢快，peak_sum 先逐输入取峰值再相加。不同分组不可累加。
- filter、z_screen 按共同 K 历史计数。safe 仅表示下游没有每圈净增加。isolated、z_isolated 与 duration 查实际首件。ambiguity 查相同 A 历史的相反标签，minimum 为每组较少一类之和。novel 是改相位的附加比较。law、certificate、residual 是 [分析者的推论](ANALOGUE.md)，其中 residual 只列符合回程凭据但 D 仍有周期净损失的首例，只有表头即没有命中。
- [开封后的交叉核对](overlap.py) 在两批的 X 和 Y 上依次要求旧等待有益、实际存在首个严格单件、离开并在第一次普通重逢时复用且删换经历敏感、两次各自当件都合适、只改首件的重放中上游从不慢、下游周期受损。列按此前全部条件的交集计数。first_risk 与 first_other 用两个点附上首件及重用轮次，后者保留上游条件且无该持续风险。属开封后描述，未替换事前主比较。

- [交集表](intersection_4.csv) 和 [分节律表](rhythms_4.csv) 后缀 4 表示留出，3 表示开发。rhythms 中 other 行合并所列 b、c 以外的输入，other 数值列是没有持续风险的机会数。same_job_K 各列只查 Y 的实际首件有持续风险时，同轮改用 K 历史的结果。ok 为当件 A 更快且 B 不慢。
- [回程机制](ECHO.md) 的 [逐输入表](echo.csv) 只含 D1 下 b 为 1111、c 为 0000 的 120 个输入。single_D 是 K 的各个普通时机分别只改当件时每周期 D 的增量。Z_actual_D 是整段实际 Z 相对 K 的考察窗总增量。两者不能相加。[成熟参照](contacts.csv) 按实际 Z 拦截次数和本窗新转为可用的四条提前经历中参照与警示的数量分组。
