# 记忆对照的读法

每份分叉账对应底表相同行号的上游。按[第三项登记](THIRD.md)执行。[原版](peak.py)在每次到板时让累积幅度最大的通道表态。组合顺序先按基数，从空集到全部销，同阶按销下标升序的字典序。例如四根销的第 0 个通道为空，第 1 个为第一根销，第 5 个为前两根的乘积。零积累不参选。

- markers 给出旧弹簧生效、首次在未见组合上偏离和末次决定三个时刻，依次记件号、并列最强的通道位集和全部积累。未发生的时刻不填。votes 为各类决定位集，before 为保护未生效，empty 为无非零积累，split 为最强通道意见不同，yes 和 no 为一致取消和一致保持。
- delivered 是在分叉时按实际返回先后排的旧收条件号。action 是各版从头到尾的主动等候位集。无分叉则所有版本与原版一致。omit 去掉最后一笔关联，swap 互换最后两张的板码，rotate 让最后一个板码移到第一张、其他各往后一张，reverse 倒序完整关联，clear 清空。
- [程序](forks.py)只在已知前缀中修改积累，保留已经生效的机械保护。未来来板与乙工序未改，原本尚未返回的收条到时照常进入。以后按各自实付重新生成收条和决定。
- 汇总的 upstream 按上游计。counts 和 relative_costs 按含各种下游的现场计。primary、wrong 和 harm_vs_old 仍以最初照旧版为基准。cut_changed、later_changed、harm_vs_real、gain_vs_real、primary_lost、primary_added 和 relative_costs 均相对没有改动记忆的全阶竞争版本。这里 first_saving 固定为分叉那件的净省，即使当件没有不同，remaining_saving 固定为分叉之后到结束的净省。
