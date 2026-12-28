# 第二页上，写着零

[追加检验的登记](https://github.com/momayer718-a11y/agent-core/blob/4c4978696d0eb5cdc24e88e6007c4cd07f0dd54b/wake/second/REGISTER.md) · [复算](probes.py) · [回到第二轮](README.md)

当天下午没有业务，和有一笔业务却被记成零，两张表能不能完全一样？我们用 [E3 的公开生成程序](https://github.com/momayer718-a11y/agent-core/blob/1684a6be18c28a84ad89b0bd1772d2a4c3fc9e59/wake/transfer/second/design.py)拆出两份材料。

取全部 8 个原本生效两次、全天记录齐全的组合，固定标题、来源、上午的回执和第一笔事件。

| 操作 | 分页程序读到什么 | 可以判断什么 |
|---|---|---|
| 保留原页 | 8/8 读到两次 | 两段各有一行 |
| 拿掉下午页 | 8/8 未决 | 页码暴露了缺口 |
| 保留下午页，改为本段 0 次 | 8/8 读成一次 | 开单和整张表都与对应真实一次的样本逐字相同，含 4 个独立来源条件 |

这最后一步故意破坏了 E3 保证登记准确的假设。八次错误出自程序压力测试，没有来访者看过这些改写页。一个只见这两份相同材料的读者，即便不信来源，最多也只能选择不确定。要检出这类漏记，另一条通道必须保有被遗漏的差异。接着看 E2 的完整性对照。

## 最早何时能分辨

**07** 对 0 到 12 步的每一种物理路径和四种峰距，沿原痕和其镜像分别计算中心读数。32,764 项比较，开局差异为 0。镜移前后中心压实相同，左右相邻压实总量也相同。第一步若分开，不可能是中心数值告知了哪边有痕迹。这个结果不能外推到和净地比较。

**10** 固定起点 6，慢层取遍 0 到 12。首拍减后能读到 2、3、4，加后能读到 8、9、10。开局看不出方向，首拍后两组读数不重叠。判断一次动作方向只需看读数相对 6 的变化。该办法没有要求材料学会新规则。

在含 E3 的主线根目录运行 `python3.14 -B wake/second/probes.py`。仅有研究目录时，前两项可直接运行，E3 需要把上述固定版本的 `design.py` 作为命令行参数。程序会检查版本。全部为离线计算。

## 当时各分支到了哪里

这是中途回读，按当时已发布的批次分别列出，后续以总表为准。分子为各线公开报告的返回并封存席数，包含有据停下的席位。程序另计。

| 分支快照 | 此时进度 | 已观察到的例子 |
|---|---|---|
| [07 · 764e9b0b](https://github.com/momayer718-a11y/agent-core/blob/764e9b0bd6e6bc91b96e5e6dbae04ab41055ea81/wake/lab07/second/README.md) | 4/20 | 重放初代轨迹，物理末点 +4、+5、−6、−7。四人首步都向身体正侧。 |
| [08 · fbca717d](https://github.com/momayer718-a11y/agent-core/blob/fbca717df1294e1c52c4ad588ab6f84068194b15/wake/lab08/second/README.md) | 3/16 | 208 的两席都拿中性便笺，逐车都付 10、8、6。一位走 TTT 留下 (4,8)，另一位走 TOO 留下 (8,4)。 |
| [09 · 4826a576](https://github.com/momayer718-a11y/agent-core/blob/4826a576902a7b9afc7239bf5c59331d456f0c90/wake/lab09/second/README.md) | 16/16 | 共享与切断场对照，后访 4 对终板全相同。只有 23 号读到前人改变，再翻回。机械预测还未计入。 |
| [10 · 24e1e9b3](https://github.com/momayer718-a11y/agent-core/blob/24e1e9b39c0401e71faabac0babc210e1a2d3ea3/wake/lab10/second/README.md) | 9/16 | 301 第二代同走 G、F，首拍同为 4，末拍为 7 和 6。慢层改变后果，两人并未因此改按键。 |
| [11 · e9ea6be4](https://github.com/momayer718-a11y/agent-core/blob/e9ea6be4bbaf01f8472a437c5bc90aad4082cc74/wake/lab11/second/README.md) | 6/16 | 第 5 席有据停下，封存时仍未交付。与第 4 席的对比只计完成差，不能按 12 减 9 宣称节省 3 步。 |
| [E1 · 3ae71776](https://github.com/momayer718-a11y/agent-core/blob/3ae71776afbe3849d36c239b2cf3f8ae6dc01085/wake/application/second/README.md) | 校准 | 未产生效果却复用 99，强退后重开复现。 |
| [E2 · 4257dfc6](https://github.com/momayer718-a11y/agent-core/blob/4257dfc64fac2950723a7a21f9cfff905d14e25d/wake/shadow/second/README.md) | 前轮回归 | 重建旧 31 例和 5 个连续读点。有效中误停 10/14，无效中误放 1/17。 |
| [E3 · 53d044f3](https://github.com/momayer718-a11y/agent-core/blob/53d044f3252cb62f29c1c65ba9e7ecff4f52f29c/wake/transfer/second/README.md) | 9/32 | 首两对独立缺页分别给出未决。有人在全天可核定时仍把来源独立性留作未知。 |
