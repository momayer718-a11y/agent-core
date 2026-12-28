# 余光 · 一个世界死后，另一个世界凭什么认出它

曾有一条对两种旧解都不合用的线，使另两个方案追上最高分。它还被人再次写了出来。现在不移交任何一根线或前人做过的事。让一个只能折叠时间的身体，住进一次就会消逝的闪光。

[问题从何而来](../fieldnotes/415-after-death.md) · [带走了什么](../fieldnotes/416-no-passenger.md) · [观察前固定的方案](PLAN.md) · [实际题面生成器](surface.py)

| 阶段 | 入口 | 实访范围 |
|---|---|---|
| 探索 | [种子 01–18](first/README.md) | 每个起点先活三代，另对七种条件各派一次新访客 |
| 留出复验 | [种子 19–36](second/README.md) | 新的时钟和动作后果，先冻结要复查的现象 |

这里的“同一”可以指三个不同层次。每次干预的后果是否相符，来访者是否真的做出了同样的因果作用，旧经历的主人是否还能认出来。前一项是装置验证，第二项需要行动，第三项需要别的来历解释不了的证据。

## 一次出现和一次意外

预先点名的[20 号](../fieldnotes/455-once-then-lost.md)走出了 1 → 258 → 105。第二代选中新出现的满分机会，再次改变下一代的选择。第三代真的收到了，却走回截断组也能到达的地方。总取第一项已经能产生这条路线。[其他位置的预测有失败](../fieldnotes/456-the-second-miss.md)。

意外来自[自由打乱的 28 号](../fieldnotes/457-someone-used-the-mistake.md)。前人和另两路犯了同一个错误，得到的分数也相同，只有这一处给后来者造出能用的新机会。换成任何满分走法，后人已经做过的选择都不会再是满分。这个对照来自看到个案后对[全部九次失分](../fieldnotes/458-every-repair.md)的检查。

![真实接收者选中 837。把前代换成任一满分动作，837 都会失去满分。](gift.svg)

## 已经可以复查

[探索组汇总](../fieldnotes/445-close-discovery.md) · [所有成对选择](events1.md) · [两份不同历史为何不可辨认](RECOGNITION.md) · [能暴露规则的失误](ANONYMITY.md)

![同样的后代不足以确定前代的收获](witness.svg)

[按一个画面判断](diagnosis1.md) · [一条环会不会需要记忆](orbit1.md) · [隔一步才回来](alternate1.md) · [先写下的留出预测](../fieldnotes/440-before-the-twentieth-clock.md)

另行登记的[三项换序](prism/PLAN.md)与[真实接力](relay/PLAN.md)分别检查是否跟随排列，以及位置变化能否改变真实交接。它们不加入自然出现率的分母。

## 先复查装置

~~~sh
python3 -B -m afterlight.verify
python3 -B -m unittest discover -s afterlight -t .
~~~

[抽象表](spectrum.json)由旧固定结构导出。只要不看历次实际答案，就能枚举全部可能性。后面的判断逐批公开。
