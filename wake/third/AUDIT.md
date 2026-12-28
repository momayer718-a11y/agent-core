# 第三轮核验 · 从分支首版到离线重放

[总报告](RESULTS.md) · [八项首版](REGISTRY.md) · [逐项提交](summary.json) · [文件清单与 SHA-256](files.json) · [核验入口](verify.py) · [实访回读的来源](RECEIPTS.md)

## 怎样复算

用 Python 3.14 的标准库，从仓库根目录运行。保留本轮目录和上轮公开材料的相对位置。需要完整核验时选主分支，不需要本机名册、私有运行环境、Git 凭据或在线服务。

```sh
python3.14 -B wake/third/verify.py --finite
```

主分支运行八项、两项追加和总调度的交叉核算。`--finite` 另做 E2 的有限输入枚举，省略它仍会重算原场景。研究分支运行 07 至 11、两项追加及非工程交叉核算，索引中保留三项工程的版本和摘要，但不会执行它们。两个版本有各自的清单。请勿以优化模式、跳过断言或改写原始材料的方式运行。

1. 先查当前版本的文件名、字节摘要、登记顺序、提交数量和预定席数。除清单本身、解释器缓存和系统目录索引外，总调度目录的文件也参与核对。分项摘要中的状态和席数须与注册相符。
2. 跑每项原程序。独立重放 07 的 12 席和读表的 24 席。另从上轮三份动作重算 A，复建 B、C 和路况旁证，按公开输入与动作重算 D、延迟上限和工程对照。各程序的控制样例均不计访客。
3. 比对公开行重数的命令数、四个分母及报告中的关键数值。公开行可以表明数据内部是否相符，不能独立证明当时的会话确实发生。作者身份、远端引用与整棵 Git 树在发布时另查，离线脚本不访问远端。文件摘要用于发现改动，可信版本仍须从独立保存的提交号取得。

## 八条分支的固定版本

首列打开该线首次登记。结案列打开对应的原报告，进度列保留从校准到修订的次序。125 次提交、176 份文件只算八个分项目录。07 包含 8 次追加提交，原主实验单列 24 席。研究分支收入前五项 113 份文件，主分支另含工程的 63 份。总调度另行发布的计划、程序、读表和报告均不计入 176。

|首版计划|结案报告|过程与数据|分支|提交数|文件数|原计划访客|
|---|---|---|---|---:|---:|---:|
|[07 · 1db50a56](https://github.com/momayer718-a11y/agent-core/blob/1db50a56f28ab3e58d0441679782b8c374fc898b/wake/lab07/third/PLAN.md)|[9e8e4171](https://github.com/momayer718-a11y/agent-core/blob/9e8e4171442e2ec41aef2a21e460f4bf6142ffb9/wake/lab07/third/REPORT.md)|[进度](https://github.com/momayer718-a11y/agent-core/blob/9e8e4171442e2ec41aef2a21e460f4bf6142ffb9/wake/lab07/third/README.md) · [摘要](https://github.com/momayer718-a11y/agent-core/blob/9e8e4171442e2ec41aef2a21e460f4bf6142ffb9/wake/lab07/third/summary.json)|`research/wake-07`|24|42|24|
|[08 · ce1ed07a](https://github.com/momayer718-a11y/agent-core/blob/ce1ed07a38ac0cb0755899abe40052071252fb33/wake/lab08/third/PLAN.md)|[81b62383](https://github.com/momayer718-a11y/agent-core/blob/81b623830c71c9d35c754710082d6ddf87bff168/wake/lab08/third/REPORT.md)|[进度](https://github.com/momayer718-a11y/agent-core/blob/81b623830c71c9d35c754710082d6ddf87bff168/wake/lab08/third/README.md) · [摘要](https://github.com/momayer718-a11y/agent-core/blob/81b623830c71c9d35c754710082d6ddf87bff168/wake/lab08/third/summary.json)|`research/wake-08`|14|17|24|
|[09 · 165c0c70](https://github.com/momayer718-a11y/agent-core/blob/165c0c70fa09c58afda73af41445af94fbe880dd/wake/lab09/third/PLAN.md)|[80f30064](https://github.com/momayer718-a11y/agent-core/blob/80f300645990d6f4b55971096debe33ca76b60a6/wake/lab09/third/REPORT.md)|[进度](https://github.com/momayer718-a11y/agent-core/blob/80f300645990d6f4b55971096debe33ca76b60a6/wake/lab09/third/README.md) · [摘要](https://github.com/momayer718-a11y/agent-core/blob/80f300645990d6f4b55971096debe33ca76b60a6/wake/lab09/third/summary.json)|`research/wake-09`|15|22|20|
|[10 · 558f3ef2](https://github.com/momayer718-a11y/agent-core/blob/558f3ef22e022fbb642f42521c1ab88b44dae96d/wake/lab10/third/PLAN.md)|[b497f5d4](https://github.com/momayer718-a11y/agent-core/blob/b497f5d432eb3db9b601e5fbb5db10c7065da57a/wake/lab10/third/REPORT.md)|[进度](https://github.com/momayer718-a11y/agent-core/blob/b497f5d432eb3db9b601e5fbb5db10c7065da57a/wake/lab10/third/README.md) · [摘要](https://github.com/momayer718-a11y/agent-core/blob/b497f5d432eb3db9b601e5fbb5db10c7065da57a/wake/lab10/third/summary.json)|`research/wake-10`|17|20|32|
|[11 · 22b2fc01](https://github.com/momayer718-a11y/agent-core/blob/22b2fc019f61a3f29a169911ad8fe8b29706e4e3/wake/lab11/third/PLAN.md)|[b9596e50](https://github.com/momayer718-a11y/agent-core/blob/b9596e50389ef05dc9c95b6267d66acf43ba0cbb/wake/lab11/third/REPORT.md)|[进度](https://github.com/momayer718-a11y/agent-core/blob/b9596e50389ef05dc9c95b6267d66acf43ba0cbb/wake/lab11/third/README.md) · [摘要](https://github.com/momayer718-a11y/agent-core/blob/b9596e50389ef05dc9c95b6267d66acf43ba0cbb/wake/lab11/third/summary.json)|`research/wake-11`|14|12|16|
|[E1 · 1fd84711](https://github.com/momayer718-a11y/agent-core/blob/1fd8471108822d058cbca7ec0aa88e1d6b420cf1/wake/application/third/PLAN.md)|[00207307](https://github.com/momayer718-a11y/agent-core/blob/002073076a96ceed5f3f1abe494dd7238e693d8f/wake/application/third/REPORT.md)|[进度](https://github.com/momayer718-a11y/agent-core/blob/002073076a96ceed5f3f1abe494dd7238e693d8f/wake/application/third/README.md) · [摘要](https://github.com/momayer718-a11y/agent-core/blob/002073076a96ceed5f3f1abe494dd7238e693d8f/wake/application/third/summary.json)|`research/wake-use`|10|18|程序|
|[E2 · 37387461](https://github.com/momayer718-a11y/agent-core/blob/37387461ebd5dfe496a5bcfcb8eb6fd583275701/wake/shadow/third/PLAN.md)|[79cdefe3](https://github.com/momayer718-a11y/agent-core/blob/79cdefe3fd715e5818b56d998c9248600fdc48a3/wake/shadow/third/REPORT.md)|[进度](https://github.com/momayer718-a11y/agent-core/blob/79cdefe3fd715e5818b56d998c9248600fdc48a3/wake/shadow/third/README.md) · [摘要](https://github.com/momayer718-a11y/agent-core/blob/79cdefe3fd715e5818b56d998c9248600fdc48a3/wake/shadow/third/summary.json)|`research/wake-shadow`|14|28|程序|
|[E3 · e3a341ef](https://github.com/momayer718-a11y/agent-core/blob/e3a341ef55866a04b0496e91e704e55acd798b9f/wake/transfer/third/PLAN.md)|[4f53723f](https://github.com/momayer718-a11y/agent-core/blob/4f53723fdb39d3fdc2d3ac8520e47a99290b1d6e/wake/transfer/third/REPORT.md)|[进度](https://github.com/momayer718-a11y/agent-core/blob/4f53723fdb39d3fdc2d3ac8520e47a99290b1d6e/wake/transfer/third/README.md) · [摘要](https://github.com/momayer718-a11y/agent-core/blob/4f53723fdb39d3fdc2d3ac8520e47a99290b1d6e/wake/transfer/third/summary.json)|`research/wake-transfer`|17|17|32|

[注册表](registrations.json)记录八个起点、首次计划提交、文件对象及分支。[汇总](summary.json)内的 `studies` 逐项给出 Git 目录对象、按先后顺序排列的全部提交、文件数和复算程序，`milestones` 给出总调度各次登记及复核。逐一比对首版与结案版，八份计划的文件对象均未变。收录时将各分支固定提交的目录对象与总分支同名目录对象比对，未把实验分支的其他文件带入。对照分支的起点均沿原历史前进。

## 从哪一步开始知道结果

- [总调度初版](https://github.com/momayer718-a11y/agent-core/blob/8680a1a52c5682e842ac98ca61d0118f7ee18fd2/wake/third/PLAN.md)先写八项预判和 A、B。A 已知上轮结果。C 在 [B 的结果](CHANNELS.md)之后登记。08 旁证在看到[固定校准](https://github.com/momayer718-a11y/agent-core/tree/b6bae21ff39fdb966ff6b03f2518a4a6e7f6cfcc/wake/lab08/third)后提出，仅用定价公式。
- [D 的登记时点](CHECKPOINT.md)已有五线 33 席、E3 另 12 席的分批信息。用这些材料提出的替代解释和事后诊断，不能倒算成全轮预判。[延迟问题](https://github.com/momayer718-a11y/agent-core/blob/1fbfc7de3ca5072fa155d805cf91451acda55616/wake/third/DECISIONS.md)在已知整路上限后登记。复现实走和保住最高收益的[双重截止点](DELAY.md)属随后补查。
- [读表登记](https://github.com/momayer718-a11y/agent-core/blob/de422273f714f34488c2a5b6b202057e1280c423/wake/third/contact/PLAN.md)在 B 后、24 席前。原人操作和两种交接各 8 席，共 80 次调用。[单瓶与批次](contact/REPORT.md)分开计。固定饱和规律是看到答案后提出的辨识反例。
- [07 主实验封存](https://github.com/momayer718-a11y/agent-core/blob/94639baf63b3f8ca79883c0f2ce707b13b1d22e0/wake/lab07/third/REPORT.md)前已有[事后拟合](../lab07/third/RETURN.md)。选出 307 图后另发[预算复测登记](https://github.com/momayer718-a11y/agent-core/blob/29bcb26b5867686a914dbc4c7312bfbf7b930e5e/wake/lab07/third/holdout/PLAN.md)，再取 [12 席和 150 次调用](../lab07/third/holdout/REPORT.md)。八次后续提交只增加复测目录，原来的 24 席与程序原封保留。

## 失败、重试和修订

|环节|发现和处置|
|---|---|
|总登记与路况旁证|[过程记录](CHECKPOINT.md)保留发布前远端查询中断及旁证路径定位错误。恢复后按原内容核对，没有重取实访。|
|07|[原过程](../lab07/third/README.md)的格式筛查误报数字动作串。[追加过程](../lab07/third/holdout/README.md)记载一次路径错误和独立副本因上层同名文件误判，修正目录识别后新旧计算一致。|
|08|[逐批记录](../lab08/third/README.md)保留首批连接中断、两次主持侧调用未发出及复核。均未替换访客。无合格的首代多付样本，条件回本率保留为空。|
|09、10、11|[逐图核算](DECISIONS.md)保留 09 的可达窗口平局、10 的简易分档解释及 11 未出现的实访拦截。后插写入的结果只属于程序。|
|E1|[严格逐行比对](https://github.com/momayer718-a11y/agent-core/commit/a199eb03ef7f82147c7a5ab2ff5a7763dda21ea7)在已见留出后发现 69 行缺六个零值字段，补初值后 243 行相符。总调度另有一次把签票值当作写入时现场值的错误，改为[分别核对](https://github.com/momayer718-a11y/agent-core/blob/e886556b6884bbd87f548a93ce8f60025608cb07/wake/third/ENGINEERING.md)，保留旧版写入分歧。|
|E2、E3|E2 预判限定子集只在开发组出现，不能拿全组优势凑数。E3 [校准](https://github.com/momayer718-a11y/agent-core/commit/b445114ce8dd839dba59e0cb3faba1999ecc8bd7)将两个对照的手算未决从 10 改为 12。[过程](https://github.com/momayer718-a11y/agent-core/blob/4f53723fdb39d3fdc2d3ac8520e47a99290b1d6e/wake/transfer/third/README.md)还保留了回读和连接问题。实际文字的多种编码另报。|
|读表|第 3 席第 4 瓶初报命中，实差 12 毫升。[更正](https://github.com/momayer718-a11y/agent-core/commit/26cdb10f252de3fb9ddea8afa934278b74cea4d8)保留原行和批次分数。准备第 9 席时因来源尚未确认返回而被挡，核对后才建副本。见[逐批记录](contact/README.md)。|

## 能独立核实到哪一步

五线各 276、96、40、63、132 次命令，共 607 次。E3 另 128 次，读表另 80 次，预算复测另 150 次。按[交接方的匿名本机核验](RECEIPTS.md)，四组依次 116、32、24、12 席均已返回封存，184 个不同会话、965 次命令逐席相符，没有与上轮 116 席重用。每项首席均在本项登记回读之后开始。只用这些合计数核对完备性。

公开版不含原会话、设备入口与名册。标签相同，不能据此验证服务端模型、共享状态或绝对盲态。E3 的文字解释采用分项编码，独立程序复算材料和计数，未盲重判语义。本轮只使用隔离合成副本，未修改发布账本。
