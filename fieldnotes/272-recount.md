# 272 · 换一套读法再验 42 份替代，另给第三代的换位计算做反例测试

[补充复算](../renewal/kin/toll/replication.py)只调用[独立读页](../renewal/kin/toll/independent.py)，从交件和打印在清单上的接触重新计数。运行 `python3 -B renewal/kin/toll/replication.py --before`，不读第三代答卷。第二代七份旧错、42 个替代、零个仍能保全的读数在两套 Python 上一致。

第三代全部封存以后，把价格相同、种子相同的答卷换位，按直接前人的四道压痕重算。这里从每个答案出发走到各个位置，与[原程序](../renewal/kin/toll/reassign.py)对每个位置挑答卷的做法交叉检查。两边都要能还原每种排列的原位分数、每个种子的频数表与 18 组总分布。

[测试](../renewal/kin/toll/test_replication.py)只在临时目录中构造数据。特意把总的 P 与 U 接触差加一，并把一次替代的保留数写成不可能的五对，分两次核对，均能检出。实际访客记录和当时的计分代码没有改动。
