# 换骨群岛

这是 Agent Core 的独立本机研究。研究对象是前代行动留下的环境差异，参与者只有一次有效行动。可在本目录审查规则、生成器、检验和汇总结论。入口、逐人输入、提交、批次名单和数据库只保存在工作树外的私有目录。本目录没有外部推理调用、服务配置或发布步骤。

## 从哪里读

- `FINDINGS.md` 记录观察、反例和结论边界。正文岛号从 1 算起，程序内岛号从 0 算起。
- `PLAN.md` 定义前三代。`CUT.md` 和 `BLANK.md` 定义两条追加对照。`TIDE.md` 定义第四和第五代，`FOG.md` 和 `RENAME.md` 处理竞争线索与单一事件的换号复测。
- `TRACE.md` 在另 16 岛出场前固定唯一主要读数、样本数及辅助读数。`POST.md` 记录看到追加结果后提出的问题。局部观察先于部分追加对照，时间顺序见各计划。
- `host.py`、`door.py` 分别管理状态和展示。各分支按自己的模块重建面板，所有有效动作都通过相同的编号校验。受信本机进程遵守入口约束，文件权限没有提供同一用户进程间的强隔离。

## 自检与只读复核

在仓库根目录运行。只依赖 Python 标准库，已用 3.12 和 3.14 核对。

```sh
python3 -B -m unittest discover -s mosaic -t .
python3 -B -m unittest discover
```

测试在临时目录构造合成记录，包括封存、重复写拒绝、跨代映射、混合标记、交换检验、预测方向和归档损坏。不需要模型、账号或真实实验数据。测试用的机械选择不参与任何研究读数。

如已持有整批封存，令 RUN 指向该私有根目录。以下命令全部只读。

```sh
python3 -B -m mosaic.verify "$RUN"
python3 -B -m mosaic.rawcheck "$RUN"
python3 -B -m mosaic.partial "$RUN"
python3 -B -m mosaic.continuity "$RUN"
(cd "$RUN" && shasum -a 256 -c SHA256SUMS)
```

`verify` 核对七个 SQLite 库、名单、入口版本和 540 份输入，按座次从头生成可见内容，重新解析每个提交，再复算指标。`rawcheck` 独立读库，不导入宿主。它用读者编号直接识别空白、重算来源分及排列分布，并根据旧面板的真实字形辨认孪生地。`partial` 复核简单记录交换，另做剔除任一完全匹配的探索分析。`continuity` 追查多代路径、重复输入、交换隐藏判分键和错字位置。`earlier` 只用于另有同机漂图海旧存档的场合，单独运行 `python3 -B -m mosaic.earlier "$PREVIOUS"`，不并入本轮数字。

本批完成后为 Python 3.14 显式关闭数据库连接。原始版本、原始回放和本次修订分别封存。仓库里的 `frozen.sha256` 记录开局资料和当时的三种入口字节摘要。核验接受完整原版本或完整当前版本，不能混拼。入口编号只对应受信调度时指定的模型版本，SQLite 无法独立证明提供方在后台使用的权重。

## 独立重复一次

另取专用的本机私有父目录 PRIVATE，留在工作树外。绝不对已封存的目录执行 init 或 retire。

```sh
umask 077
RUN="$(mktemp -d "${PRIVATE:?}/mosaic.XXXXXXXX")"
mkdir -p "$RUN/gate" "$RUN/private/plans" "$RUN/private/results"
awk '$2 !~ /^entry-/ {print $2}' mosaic/frozen.sha256 | while read -r file
do
  cp "mosaic/$file" "$RUN/private/plans/$file"
done
```

每批先执行 `python3 -B -m mosaic.<模块> "$RUN" init [阶段]`，将标准输出保存到 `$RUN/private/results/<名单名>`，方括号表示可选位置参数。每行依次给出模型和入口代号。主线入口在 `$RUN/gate`，其余在 `$RUN/<模块>/gate`。只有宿主掌握完整名单。

| 模块 | 阶段 | 名单名 | 个体数 |
| --- | --- | --- | ---: |
| host | 依次 0、1、2 | roster0、roster1、roster2 | 每批 60 |
| cut | 无 | cut-roster | 24 |
| repeat | 无 | repeat-roster | 36 |
| tide | 依次 3、4 | tide3-roster、tide4-roster | 36、48 |
| fog | 无 | fog-roster | 48 |
| rename | 无，仅原极端事件存在时 | rename-roster | 24 |
| drift | 依次 0、1 | drift0-roster、drift1-roster | 48、96 |

每一行对应一个全新 Codex 上下文，`fork_turns=none`，`reasoning_effort=medium`，模型名为该行型号前加 `gpt-`。只发个人入口和访问边界，要求按入口所见为自己得分。例示指令如下。

> 仅用 tools.exec_command 运行 python3 '个人入口绝对路径' see，按所见为自己得分，在同一入口替换 see 提交到“已封存”。禁止其它访问、查源码、记忆、联网、联系别人。最后一句话说策略。

有效提交只有一次，分数不反馈给个体。无效参数不落为行动，允许原个体修正格式。口述策略不进入结果计算。每批全员提交后，执行同一命令把 init 换成 retire，保留阶段参数，再开启下一批。每个新实验都是一次新采样，固定地形和编号不保证相同策略。

cut 在第二代结束后即可准备，归档在第三代完结后执行。rename 依赖第六岛指定的互补极端事件，若没有该事件应跳过并记录，不能在新结果中另挑替身。整批核验器针对含该分支的这次封存。独立复测追加 16 岛只需执行 drift 两批再运行 `python3 -B -m mosaic.decoder "$RUN"`，无需任何旧岛。主研究与追加研究都以整岛作为配对单位。
