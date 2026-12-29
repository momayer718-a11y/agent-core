# 只读离线复核

只取本目录，保持文件同层。用 Python 3.14 在该目录运行

    python3.14 -B verify.py

仅标准库、单进程、不联网、不写文件。不要开启优化模式。成功时退出 0，末行 OK。程序逐字节重建五份记录和一幅静态图，同时核对分母和汇总。数学论证仍需读者检查。

|材料|复核内容|
|---|---|
|[rail.py](rail.py) · [rail.txt](rail.txt)|逐步走开关，检查完整状态重复。每张表、每个长度、每个起点与每条断边的处理见 [PLAN](PLAN.md) 和 [PIVOT](PIVOT.md)。|
|[repeat.py](repeat.py) · [repeat.txt](repeat.txt)|重复断路到状态复现或失败。100 个提速例的相位、延长等待、全部差异位子集移植与禁写见 [REPEAT](REPEAT.md)。|
|[rotated.py](rotated.py) · [rotated.txt](rotated.txt)|统一初位，三种开关旋转，按状态对追踪所有正常未来和重复挑战。[各层条件](ROTATION.md)|
|[alternative.py](alternative.py) · [audit.py](audit.py) · [audit.txt](audit.txt)|独立构造每条物理边两端的局部端口连接。直装用入度剥离找周期，正常轨迹用一个周期的首次读写判据，重复故障只更新差异集合。核对全部表长行、第二项每个终局分组和提速例干预字段、第三项全部 384 行。|
|[mechanism.py](mechanism.py) · [mechanism.txt](mechanism.txt)|两种实现检查五列推广的每个长度，复现五臂对照和四列逐位干预。[推导与记录列](MECHANISM.md)|
|[figure.py](figure.py) · [路线图](readout.svg)|从五列实际路径重建图，检查每步连续、断点与出口，并核对静态图结构。|

[入口程序](verify.py)依次执行以上检查。audit.txt 的 straight 行与 rail.txt 的计数列同序，rotated 行多一个列数，其他列与 rotated.txt 中从 start 开始的计数列同序。分组与原表不符时断言停止。报告中的“更快”始终要求再次送达。持续提速要求包括第二次在内每次都比同时对照快，且每次之后仍能通过正常轨迹判据。

为避免混淆，首次筛选中的“走过新边”按物理内边比较，不分方向，碰壁不算走过该边。旋转记号改变的是局部端口相对物理边的朝向，未改变断路的反射动作。强筛选中的“远处”要求位差不在断边端点和原相位正常路线上，没有另设距离阈值。
