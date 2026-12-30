# 只交给读者自己的经历，能还原多少选择

遵照[收束登记](AFTER.md)，只重放既有明细。六批共有 11,424 份日程，106,752 次运行，7,644,672 件工作。扣掉每份一条只作评价的 oracle 轨迹，余 95,328 次运行。F 共做 3,418,272 个选择，含开始的普通件。每份换名仍在分母。

[输入端](anonymous.py)只在同批同做法内合并完全相同的局部前缀。给[新进程](receive.py)选择读法，接着按深度发上个前缀的位置、上件从递交到完成的实际历时、本件四个数。第一件用空前缀和无返还标记。前缀位置只在传送层用来找已有状态，读者不看位置，也不拿别人的选择、角色、出发时间、供货字、回车距离、当前后果或评价。下一层要等本层交完选择才发。

[逐批逐法](blind.csv)合计 371,006 个不同前缀节点，每个都同时有甲、乙两种名字的原始见证。展开 3,418,272 次选择全部相同，2,047,904 次等待。runs 为去掉评价轨迹后的运行数，decisions 与 waits 按原有数量，distinct 为本行内合并后的节点数。这证实这些输入足够复现。程序受信，重用原有读者，不能用它证明代码完全正确或这些输入缺一不可。独立的物理和判决核对另见[共用设备](crosscheck.py)、[固定接线](audit_transfer.py)、[回车](audit_cart.py)、[扩大回看](audit_scope.py)和[重犯与替代](audit_loop.py)。均为同一研究者另写的实现。

## 从某一件回看两边

只读查看器 [look.py](look.py) 输出 CSV。以下为在结果中选出的例子，不改变样本数。

    python3.14 -B look.py turn 100 124 --rules sum --first 37 --last 37
    python3.14 -B look.py cross 384 416 --rules link --first 17 --last 17
    python3.14 -B look.py loop 445 --rules quiet once --first 16 --last 20 --both
    python3.14 -B look.py repeat 609 --rules quiet once --first 23 --last 23 --both
    python3.14 -B look.py repeat 760 --rules quiet once echo --first 37 --last 41

前两项是批名和一个或多个编号。轮次从零开始，两端含。默认只给 F，加 --both 可看双方。worker 为甲乙字母，job 区分 P 和 F。launch 为发车，ready 为材料齐，wait 为另等拍数，send 为递交，queue 含复位，done 为完成。elapsed 从递交起算，ready_cost 从就绪起算。pickup 为收件排队，exit 为收件完毕。keep_done 与 keep_exit 查保留习惯的同一件。reference_wait 是场外对照轨迹的等待，仅供阅读。材料的排列和回车规则见[编码表](TAPES.md)、[第二项](CART_KEYS.md)、[第三项](LOOP_KEYS.md)。

## 复查中修正的一条预期

[15 项记录测试](test_evidence.py)首次执行时，一条把错归前件也写成在 548 份重犯日程中全能阻止一次，实际只有 232 份。用原来的供货位置、五批读数、quiet 的实际误免、各做法在同一轮的动作重数，once、brake、echo 各为 548，older 为 232。改正这条测试预期，所有原始记录、判据和结论保持不动。与[工程测试](test_habitspan.py)合计 30 项通过。
