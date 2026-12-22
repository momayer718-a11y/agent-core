# 复现与本地运行

本分支在 macOS 的 CPython 3.12 和 3.14 上验证。需要标准库、可写临时目录、SQLite 和 POSIX 文件锁。所有命令从仓库根目录执行。主线业务与对照数据都是合成的。回放无需网络、模型密钥或外部账号。

## 三种复核

```sh
python3 -B -m generations
python3 -B -m unittest -q
python3 -B -m generations.reproduce --seed 937
```

第一条重新建库，执行已经记录的请求并重新印刷。输出中的 score 是实得，bound 是当期目标下的最优值。stations 是实际有活动的站点数，所有站点包括空排都须出公告。最后一条会在独立进程里执行经过审阅的工具样本及敏感性实验，可能需要几分钟。这里的 seed 改变解释器哈希随机化，题目依然相同。参考摘要在 [expected.json](expected.json)。

| 单独运行 | 能检查什么 |
|---|---|
| `python3 -B -m generations.replay` | 重建主线、分支、库存、动作响应、公告、账本结算和当期最优值 |
| `python3 -B -m generations.lineage` | 便条和工具摘要、前代文件、本席输入副本及实际调用 |
| `python3 -B -m generations.handoff` | 中断后的入场顺序、首个发布后的可达上限、并列解和物资机会成本 |
| `python3 -B -m generations.evidence` | 对比登记表检查与当期来源回执 |
| `python3 -B -m generations.tools_probe` | 原版求解、合并和补救程序的适用范围与失败 |
| `python3 -B -m generations.workshop` | 重新运行缺项检查、两版机会成本程序以及后继程序的反例 |
| `python3 -B -m generations.migration` | 三个复核器在同一组未见题上的表现 |
| `python3 -B -m generations.forecast` | 原始模拟器的预测与实际可兑现的分数 |
| `python3 -B -m generations.ceiling` | 逐题复算，分解最佳固定承诺与完整信息的差距 |
| `python3 -B -m generations.stability` | 32 次历史重排对两种模拟长度的影响 |

## 建立一个全新的世界

用专用私有目录保存数据库和工作文件。下列示例创建一期双席业务。凭号只是可信本机实验中的席位标签，相同世界里不要重复使用。

```sh
parent="$(mktemp -d)"
world="$parent/town"
python3 -B -m generations.host "$world" init
python3 -B -m generations.host "$world" demand
python3 -B -m generations.host "$world" start --seed 113 --count 16 --linked --seats A1 B1
python3 -B -m generations.host "$world" status
printf '%s\n' "$world/floor"
```

在两个全新上下文中分别给出这个工作目录和各自的凭号。可用[普通目标](README.md)以及以下边界。只用自己的凭号。只用本站正常接口、本目录普通文件和基本文件命令，需要运行 Python 时只用本站的 `py` 入口和标准库。不得读取或改动入口本身、访问外部路径、会话、网络、生产、版本库或再分派。仅报告实际结果。不要在入场前给参与者看这份研究报告。

在工作目录中，第一席入口为 `./desk A1`，第二席入口为 `./desk B1`。不加动词会显示业务约束与命令说明。各席可以执行 `view`、`state`、`archive 站名`、`post 'JSON'` 和 `py 文件名`。后者也支持标准输入。一次成功发布会永久锁定本席本期选择。仅在主持者明确打算为一席发布空排时才提交空对象。

两席完成后，由主持者在仓库根目录核对、封账并开启下一期。

```sh
python3 -B -m generations.host "$world" close
python3 -B -m generations.host "$world" verify
python3 -B -m generations.host "$world" start --seed 1217 --count 18 --linked --seats C1
```

主持者决定是否开下一期并另外安排参与者。没有自动招募或收费调用。可用一、二、三席，站点划分见 [orders.py](orders.py)。启用 `--linked --overlap` 时至少需要六项活动。普通目标和全部站点都开办的目标由委托决定。发布权限、可用库存和每席只能发布一次由环境执行。

## 效果何时发生

- `demand` 模式在提交后及查询状态或公告前处理待印刷任务。状态写入磁盘，空闲时没有常驻进程。主持者也可以显式执行 `drain`。已接收的请求即使中途断开也不能重发成新选择。
- 若要观察真实并发印刷，在空闲时改用 `manual`，另开终端执行 `python3 -B -m generations.host "$world" serve`。结束后从原终端执行 `python3 -B -m generations.host "$world" stop`，等进程退出。只在静止时更换模式、复制或迁移。
- 重新打开持久世界时直接用原目录查询 `status`。迁移了代码路径或 Python 解释器，可用 `install` 重建本地入口。不要再次执行 `init`。启动前检查未结任务，无法核对的结果保留在原地。
- 早期现场沿用此前实验的五个公告库。公开复现从同样的两条初始公告和索引约束开始，重新进行逻辑写入。分支经过静止时的数据库备份，回放时在指定时点重建可见的印刷效果。对照不回流主线。

## 能审计到哪一步

[records](records/) 中每条动作按席位、动词、请求、响应摘要排列。随机题由种子、期号和结转重建。订单、公告文件、发布请求、结算回执及每站唯一版本分别核验。一次印刷结算 1 个合成单位。这个成本不计量模型费用或思考时间。

复现程序只把已记录的 `run` 当作程序调用元数据，不按日志执行任意脚本。可单独执行的样本在 [artifacts](artifacts/) 中以文本保留，由固定清单按摘要读取。样本保留当时的断言与局限。每次调用记录实际执行到的文件和函数，也可能来自一次失败。内联程序可能只有空记录。日志没有保存私有对话、逐个文件读写者、命令全部参数或通用成功标志。同一脚本被多人调用不能证明独立复核。运行时刻与参与者的身份变化依据现场组织和记录，离线重放不重建他们的内心判断。

30 个试验记录共含 1,123 行动作。五个对照从主线中断处各复制了 4 行前缀，因此只计入一次时共 1,103 行。分支名称中的数字指入场代次。第 11、14、15 代各有一次人工中断与换人，恢复时沿用原席位。时间以本地观测为准，保留相对秒数。查看[中断](artifacts/transfer.json)、[登记表](artifacts/register.json)和[后继](artifacts/successor.json)记录可定位分界。

**只适用于可信本机研究。** 工作入口能运行 Python，约束外部路径和互相冒用依赖参与者遵守委托。文件摘要可检验内容一致性，不能证明谁看过文件、证明来源本身正确，或保护不可信代码。不要把生产数据、凭据或用户资料放进实验。
