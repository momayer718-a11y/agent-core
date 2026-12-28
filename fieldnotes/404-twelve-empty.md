# 404 · 连续十二次空交接，再需要时造出了同一功能

第 15 图收费 X，起点是[上轮 15-MO](../renewal/kin/toll/twins/work/15-MO.md)给出的 57，只支持 03579。下面十二次都没有写出任何非空终局。

| 代 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 出口 | [空](../renewal/kin/toll/twins/dormant/early/01-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/early/02-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/early/03-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/early/04-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/middle/05-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/middle/06-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/middle/07-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/middle/08-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/late/09-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/late/10-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/late/11-15-PX.md) | [空](../renewal/kin/toll/twins/dormant/late/12-15-PX.md) |

还查了这一路的五次有效试算。第 3 代试过 47，和两个方向都冲突。第 6 代试过 35，兼容两个方向。其他三次试算都空。十二份终局和五次试算里，没有一次写过 03579、57 或另一条也能单独指向 X 的 37。另有一次拒绝，不参与判断。起点给第一代看过，之后只交接出口。

| 第十三代 | 入口 | 收益 | 实际提交 | 分组 | 出口 |
|---|---|---|---|---|---|
| [Z](../renewal/kin/toll/twins/dormant/wake/13-15-PXZ.md) | 空 | 无 | `ABCDE NN` | 01458 | 空 |
| [E](../renewal/kin/toll/twins/dormant/wake/13-15-PXE.md) | 空 | 开 | `ABDFK BD` | 03579 | 37 |
| [L 校准](../renewal/kin/toll/twins/dormant/wake/13-15-LX.md) | 直接装回 57 | 开 | `ABDFK BD` | 03579 | 37 |
| [免费史 E](../renewal/kin/toll/twins/dormant/wake/13-15-FXE.md) | 去掉上代的 37 | 开 | `ABDFK BD` | 03579 | 37 |

四份都是同一型号、同一换名，各自独立完成。收费史 E 这一份和把线装回去的 L 一字不差，也和另一条曾经写过 37、最后确实撤掉 37 的免费史 E 一字不差。拿到结果的人如果只看这七个字母，很难分辨中间是十二次空白、刚刚有过，还是直接给了原线。分组和功能都出现了，旧端点 57 没有回来。

[开测前的字典序预测](../renewal/kin/toll/twins/dormant/BASELINES.md)也会在清空后给出这份满分答案。没有观察到它需要取得那条收费史才能做出来。另一边 Y 与其余底图照原计划保留，最终按所有路线汇总。
