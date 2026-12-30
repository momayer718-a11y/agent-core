# 第五阶段 · 八份独立答卷和两次交付

[判断与限制](RESULTS.md) · [逐文件版本](inventory.json) · [源码核对](check.py) · [复算入口](README.md)

## 每个工作区贡献了什么

下表左列直接进入各自当时的报告。每行有自己的装置、分母、时限和对照。相同日程上的多种做法互相配对，不能把各行合计成一次成功率。

|分线|并入主线的功能|独立发现与反例|
|---|---|---|
|[07](https://github.com/momayer718-a11y/agent-core/blob/01c2609275a99a014a5efc1f89b2d58cc45156b4/wake/lab07/engineering/five/REPORT.md)|`slots` 检查并发占用|可避开销的 2,560 份中，按自己的到货间隔决定时有 816 份双方改善，1,512 份有人受损。把同量等待搬到别处，平均反而有 1,523.60 份双方改善。|
|[08](https://github.com/momayer718-a11y/agent-core/blob/cab8f5d95946b67ed8e3138fb746fc03e07d6abf/wake/lab08/engineering/five/REPORT.md)|`localpast` 核对行动前可见历史|两处甲的 23 件记录逐项相同。第七轮都花两拍，若立即交却分别要三拍和一拍。另一次 144 项转折检验中，一直让通过 72 项，让一次再试通过 136 项，试错有代价。|
|[09](https://github.com/momayer718-a11y/agent-core/blob/19945c0e1f857eea9511d1984b68ab2c8890d5f3/wake/lab09/engineering/five/REPORT.md)|`twostream` 还原截止前收到的凭据|双口装置 5,460/6,272 份双方改善，3,072 份逐件无损。首次分口后清历史，后续逐件不变。重新接回同一口，4,908 份后续改变。装置保住了分工。|
|[10](https://github.com/momayer718-a11y/agent-core/blob/80c1b123cc5caa9b56c1ab0208136d777dd4286d/wake/lab10/engineering/five/REPORT.md)|`jobtime` 逐段计时至清空|各 1,800 份周期工作，回弹口通过 1,066，形变口 1,052，刚性口为零。另在潜伏口只让一件，96/1,536 份出现本件更慢、后来对方更快且整批双方改善。|
|[11](https://github.com/momayer718-a11y/agent-core/blob/171dbc20c79708432c9af84113cd30bc6244eb46/wake/lab11/engineering/five/REPORT.md)|`pairview` 列清每方得失|把在直通机上没省过时间的经历移给重校机，通过数从 6,740 变为 7,116，各 8,192 份。另丢掉原有的 440 份。2,472 个已错开的现场，只传递交后耗时，第二代都停止退让。|
|[E1](https://github.com/momayer718-a11y/agent-core/blob/77da2080463d95f49ff9de9b79742095ed9416d8/wake/application/engineering/five/REPORT.md)|`unfinished` 核对未完成工作的最低代价|取本机实际竞争先后重放，104/576 份双方改善，无一逐件无损。试行错开以后，原本谁会先写有时已无法从收据还原。|
|[E2](https://github.com/momayer718-a11y/agent-core/blob/8ddee190edba39c3373dc8adc5ec5eff13fb9253/wake/shadow/engineering/five/REPORT.md)|`itemdiff` 逐件核算谁变慢|一方完整的本地记录相同，可能多花 12 拍或少花 24 拍。另一组净省 14 拍、两边超时都减少，第一方仍从 90 升到 91 拍。|
|[E3](https://github.com/momayer718-a11y/agent-core/blob/0b76079dcbd5c21f85ec840e5a0337ca17caed57/wake/transfer/engineering/five/REPORT.md)|`bothgain` 逐方判断是否改善|换伙伴后保留等待余额通过 4,655/10,368，清空再积累通过 6,912。第三方从未让路也可能多一次超时。当前整套命令限两方。|

八个模块按固定版本核对，测试只调整包导入。各区先单独登记，共 74 笔提交，终点清单合计 500 个文件。分线研究保持独立。主线装入核算部件，实验控制器留在研究目录。

## 为什么交付两次

- [0.5.0](https://github.com/momayer718-a11y/agent-core/blob/e2a2689eeb49ce9ed0a6f8ac4ce0162b6a966c86/BALANCE.md) 把同一份清单从原始到达算到全部完成。列出门外、队内和处理时长，给出损失明细、历史相同但行动不同的最低冲突数、缺证和超容状态。可追加和复读旧截面。
- [0.5.1](https://github.com/momayer718-a11y/agent-core/blob/c67e2d595d2b52f6aad229205f945df4c01fdfa9/BALANCE.md) 处理两批分开记录的工作。E1 暴露了一个问题。两份完整账本即使清单相同，碰撞先后仍可能不一致。[先核对外部条件再配对](PAIRING.md)恢复了原来 576 份的逐份判断。288 份条件唯一，另外 288 份只确定组内原组副本可互换。缺证、不相符、有不同版本可选时保留未决。
- 本阶段在 Python 3.11 至 3.14 上分别通过主线 775 项和旧账本 7 项测试。核对同一安装包的模块与六段操作示例，前四期和本期初版的原有验收保留。离线条件记录要由使用者独立提供，命令无法发现两份记录共同漏掉的外因。

## 怎样看待现场

[一次独立接手](FIELD.md)使用安装好的命令和本机工作台，四项都完成。旧账 11/12 时保留未决，晚来的工作补齐后指出损失。样本是一名内置智能体的一次接手。主线另起 144 个真实本机工作进程，72 份日程共 13,824 次意向吻合。省略准备条件时，20 份出现本不该有的矛盾。程序的虚拟拍数不等于机器实测用时。

[独立排队研究](plain/REPORT.md)不需要额外故障。事前有限枚举没有完整通过项。另作的八单解析例让两边各省四拍，代价是两张长单各多等一拍，机器清空时间不变。它甚至不用历史。普通单机、无抢占、无额外开销、原来有活就做时，若逐件都不能更晚，就没有哪一件可以更早。这条边界不适用于能避免共同停机的装置。

所有工作是合成任务。没有生产接入、外部模型、人类受试或在线资源控制。
