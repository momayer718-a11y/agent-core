# 复核入口与读表

把本目录完整复制到空目录，从该处运行。程序不需要上级仓库、版本历史、网络或额外安装包。允许把文件和目录设为只读。不要为完整复核关闭断言。

```sh
python3.14 -B verify.py
```

[verify.py](verify.py) 先比对 [清单](SHA256SUMS.txt)，再跑单测、穷举和六次纯函数独立重开。随后按登记逐项重造 24 份数据和 1 张图，逐字节比对，另用第二套实现核对行动、干预和时序。最后再读清单。输出 PASS 才算通过。清单用于发现副本变化，原件出处按所取版本另核。各确认记录共用同一批合成工作，不计作更多独立现场。

## 只看一个具体选择

```sh
python3.14 -B replay.py 5678 656565 --revert 4
python3.14 -B replay.py 5678 88855555 --revert 3
python3.14 -B replay.py 5678 56775775 --policy triple
```

[回放](replay.py)固定永久拨片，首参为两片各自拨左、拨右的间隔，第二参为五件起步后的间隔串。原始出口值 0 为左，1 为右。每件 votes 列出当时仍未矛盾的子集及旧建议。下划线指空集，问号指查无先例。duration、advice、drop、swap 是主规则交出耗时、从耗时取得的建议和两种改读后的选择。ledger 与 control 才是所选做法的物理账，delta 为前者减后者。revert 按后段从 1 计，只在指定行动原本改走时启用。若省略，比较全程照旧。也能给永久拨片输入第二项训练与挑战拼接的完整间隔串。

## 三项的原始材料

|范围|原表和解释|第二种核对|
|---|---|---|
|工程|[时序](ENGINEERING.md)、[核对数据](casepool.json)、[独立程序](check_casepool.py)|集合差与稳定过滤，全表拒绝重号，独立进程重开|
|短历史|[六件](short6.csv)、[八件](short8.csv)、[键与编码](PIVOT.md)、[开头](opening.json)|[short_audit.py](short_audit.py) 用字符串删除查键，核对每个非空前缀、六种接线、完整账和每次成功改走的单件撤回|
|组合覆盖|[开发训练](learn_dev.csv)、[开发挑战](reach_dev.csv)、[留出训练](learn_test.csv)、[留出挑战](reach_test.csv)、[列解释](COVER_FREEZE.md)|[cover_audit.py](cover_audit.py) 递归构造环，按真实前缀另推索引，接续各自排队状态|
|保存期限|[开发来货](intervals_dev.csv)、[行动](lifetime_dev.csv)、[界限](bounds_dev.csv)、[留出来货](intervals_test.csv)、[行动](lifetime_test.csv)、[界限](bounds_test.csv)、[列解释](EXPIRY_FREEZE.md)|[expiry_audit.py](expiry_audit.py) 用最近出现位置重建自然复位，枚举可行的整数期限，核对恢复、失配、次序和丙的得失|

原始表的逐位掩码都以 1 指甲应改或已经改走左口，与单例回放中物理出口的编号相反。短表同一行对应六种间隔换名，计时时逐一还原真实长度。后两项按实际表逐条存储。第三项的界限表只列分析用的段末，逐件行动表包括所有中间件。保存期限按中间连续处理另一片的件数计。上界能看当件乙出口，只作评价。

## 费用与复算独立性

[第一种计费](bills.py)利用连投三件的次序。设本轮下游真正开始第一件相对到货晚 s 拍。若没有撞口，乙、甲、丙依次完成，各自端到端耗时依次为 s+2、s+4、s+4。撞口时次序变为丙、乙、甲，各耗 s、s+4、s+6。每轮末尾为 s+6。相邻到货至少隔五拍，本轮最后一件最晚在到货后四拍进入下游，不会与下一轮的进入顺序交错。积压可以继续传递。[另一种复算](review.py)直接按每件到达工位的时刻和同拍次序排队。

报告中单次撤回把其他行动固定，回答这一件单独起了什么作用。全程换规则的对照按各自排队状态跑到结束。这里本地交出耗时为 1 或 4，配合当次动作足以反推出应该走的出口，故不同策略的建议历史相同。主程序每次都检查这一条件。若撤去这个可逆性，不能沿用这项简化。

各项可分开读已存表。下列命令不重新开新现场。

```sh
python3.14 -B -m unittest test_casepool
python3.14 -B short_audit.py 6
python3.14 -B short_audit.py 8
python3.14 -B cover_audit.py dev
python3.14 -B cover_audit.py test
python3.14 -B expiry_audit.py dev
python3.14 -B expiry_audit.py test
```
