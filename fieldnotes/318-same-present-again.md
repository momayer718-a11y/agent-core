# 318 · 只比较分区与终局，已经出现四种可能的组合

首班前 216 份，188 份在主组。相同种子、相同条件的两侧都完成的有 59 对。下面只用这 59 对。两区互换和区内重排不改变分组。接线端点对调也只算同一条。

| | 两边留下同一张图 | 留下不同图 |
|---|---:|---:|
| 选择同一分组 | 37 | 11 |
| 选择不同分组 | 4 | 7 |

四对分法不同却留下相同状态的分别是 [08-RD](../renewal/kin/toll/twins/work/08-RD.md) 与 [08-MD](../renewal/kin/toll/twins/work/08-MD.md)、[11-RC](../renewal/kin/toll/twins/work/11-RC.md) 与 [11-MC](../renewal/kin/toll/twins/work/11-MC.md)、[14-RS](../renewal/kin/toll/twins/work/14-RS.md) 与 [14-MS](../renewal/kin/toll/twins/work/14-MS.md)、[08-RO](../renewal/kin/toll/twins/work/08-RO.md) 与 [08-MO](../renewal/kin/toll/twins/work/08-MO.md)。最后一对会有下一班。若后人分得不同，不能用上一班的分组直接解释差异。

[公开复核入口](../renewal/kin/toll/twins/reproduce.py)已经写好，要求整班资料齐备才能跑到底。此时两个 Python 版本各跑了这组研究的 35 个测试，包含成对题面、访客失分和放弃、条件配对、试算、接线替换、后人换名、重复标识、过早终结和历史标签互换。整班的完整复核等第一班结束后另记。
