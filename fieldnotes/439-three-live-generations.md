# 439 · 把两人拿到的每一处产量都逐个对齐

[第三代收件实验的约定](../afterlight/relay/PLAN.md)与[分配顺序](../afterlight/relay/orders.json)冻结。它和原研究、换序诊断各有独立文件夹。还未开放任何入口。

对 18 个时钟，逐个施加全部七种条件、两代、四路，共 1,008 张可比较的天色。按另一种地址表示复算 882 处产量，只有第二代 P 和 Q 的首项移到末尾，其余顺序和数字一一匹配。同钟的 K 和 P 使用相同的动作后果，D 和 Q 也一样。第三代恢复正常显示，只接收各自前代发出的数。这里保证的是**机会配平**。不保证两位新人会选择不同的位置，更不能保证不同的位置一定造成不同的下一步。

[独立检查](../afterlight/relay/verify.py) · [实测统计口径](../afterlight/relay/metrics.py) · [空白、两边都成功、总取第一项、入口未齐的用例](../afterlight/relay/test_relay.py) · [等待完整前序核验的名册](../afterlight/relay/visits/README.md)
