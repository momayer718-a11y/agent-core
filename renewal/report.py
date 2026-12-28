"""Rebuild the retrospective tables and the complete window ledger without a model."""
import argparse
from collections import Counter
import json

from loam.surface import require
from . import review as r


def link(k):
    return f'[{k}](../loam/live/{k[:2]}/{k[3:]}.md)'


def cells(values):
    return '| '+' | '.join(map(str,values))+' |'


def trace(q):
    return ' → '.join(link(k) for k in (q.first.a,q.first.b,q.last.b))


def ledger(windows):
    keys='A B C arm AB_same ABC_same A_effect B_effect S_at_C_same_as_A cost_B cost_C area_A area_B area_C harvest_C dry_in_A dry_outside_A B_filled C_fruit C_taken B_needed'.split()
    return ''.join(json.dumps(dict(zip(keys,q.row(),strict=True)),separators=(',',':'))+'\n' for q in windows)


def report(edges,windows):
    by={a:r.summarize(edges,windows,a) for a in r.ARMS}
    out=['# 同一选择能否经两次交接维持','',
         '[问题](../fieldnotes/081-dependence.md) · [三人窗口的反例](../fieldnotes/082-third.md) · '
         '[22 号两次撤销](../fieldnotes/083-before-after.md) · [每个窗口的复核记录](windows.jsonl) · '
         '[核查程序](review.py)','',
         '这是对旧五代世界 544 份实访的事后复核。没有创建新的访客、天气、作答或评分规则。'
         '各路共享每块地的首代。每条路 32 块地，各四次交接，共 128 次。每块地有三个还能观察到第三人的窗口，共 96 个。'
         '相邻窗口共用人和天气，不能当作独立样本。','',
         '## 一次交接','',
         'P 先在前人开过的地方结果，D 先在前人没开的地方结果，S 直接按天气取前 18 颗，R 每次恢复开局。'
         '“同图”仅认全盘非空开格逐点相同。满分指当时计价与最多开 50 格下的理论上限，不保证每盘都能用 60 字算式达到。R 遇到 100 颗时，'
         '50 颗就是上限。撤销指同场雨下把前人的实际开格清空，检查当下果子有无变化。','',
         '| 路 | 交接 | 照用能采齐 | 照用能满分 | 实际同图 | 满分可得且同图 | 同图且撤销会换果 | 果子刚好展示前人整图 | 展示且选回 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for a,d in by.items():
        out.append(cells([a,d['edges'],d['cover'],d['maximum'],d['same'],d['same_max'],
                          d['same_changed'],sum(v.exposed for v in edges if v.arm==a),d['same_exposed']]))
    out+=['','## 把参照固定成同一个人','',
          '逐个取 P 上一位真实开过的非空图，去查 P 和 S 的下一人。两人同一块地、同代、同型号和同计价。'
          '核实 S 看见的正是从 P 的上一步清空开格会产生的盘。S 的动作来自另一个人，不能据此还原原来那个人在另一种情况下的答案。','',
          '| 时点 | 配对数 | 只在 P 选回 | 只在 S 选回 | 两边都选回 | 都没有 |','|---|---:|---:|---:|---:|---:|']
    for g in [1,2,3,4,None]:
        es=[v for v in edges if v.arm=='P' and (not g or v.b.endswith(str(g)))]
        require(all(v.area>0 for v in es),'empty P reference')
        pairs=Counter((v.exact,v.sibling) for v in es)
        out.append(cells([g or '合计',len(es),pairs[1,0],pairs[0,1],pairs[1,1],pairs[0,0]]))
    out+=['','两次统计 S 都有 128 项，换的是对照参照。第一张表与 S 自己的前人比，这里两路都与 P 的前人比。'
          '唯一只在 S 选回的例子是 [08-S2](../loam/live/08/S2.md) 对 [08-P1](../loam/live/08/P1.md)。'
          '四代合并是事后复核。首行的 8 对 0 对应[原先的主检验](../loam/FINDINGS.md)，后面三行没有重新分配前人。','',
          '## 连看三个人','',
          'A、B、C 是相邻三人。AB 同图且后面还有 C 的窗口才进入“可继续”一栏。'
          '同图出现在最后一对时保留在上表，不当作失败。双次撤销要求分别清空 A 看 B、清空 B 看 C，两次地面都改变。'
          '实际只重算眼前一跳，不生成假想的后代选择。','',
          '| 路 | 窗口 | AB 同图可继续 | 涉及地块 | ABC 同图 | 同图涉及地块 | ABC 同图且双次撤销均有影响 |',
          '|---|---:|---:|---:|---:|---:|---:|']
    for a,d in by.items():
        out.append(cells([a,d['windows'],d['eligible'],d['candidates'],d['triple'],d['seeds'],d['triple_changed']]))
    out+=['','### P 所有可继续的窗口','',
          '最后一列用同一代的 S 实访者与 A 的开格对照。空格两列指 C 在自己没有果子的地方，'
          '分别开了多少格位于 A 内、A 外。','',
          '| 三次真实访问 | A 与 B 开格数 | B→C 空采扣分 | C 开格数 | C 采中 | A 内空格 | A 外空格 | C 只开 A 的真子集 | S 在 C 时点选回 A |',
          '|---|---:|---:|---:|---:|---:|---:|---|---|']
    cand=[q for q in windows if q.first.arm=='P' and q.first.exact]
    def yes(v):
        return '是' if v else '否'

    for q in cand:
        k=q.last.b[:3]+'S'+q.last.b[-1]
        out.append(cells([trace(q),q.original,f'{q.first.fee}→{q.last.fee}',q.final,
                          q.harvest,q.dry_in,q.dry_out,yes(q.strict_subset),link(k)+' '+yes(q.cut_end)]))
    out+=['',f'共 {len(cand)} 个窗口，来自 {by["P"]["candidates"]} 块地。'
          f'{sum(q.strict_subset for q in cand)} 位 C 开了严格非空子集，{sum(q.harvest==18 for q in cand)} 位采齐，'
          f'{sum(q.dry_in>0 for q in cand)} 位在 A 内还开了空处。'
          f'在同代 S 中，另有 {by["P"]["cut"]} 人恰好完整选回 A。'
          '这里已按 P 的上一步相同筛过，不能作为重新随机分配的因果估计。','',
          '### R 上所有连续同图','',
          '每次都从开局恢复，任何人的开格都不会改变下一张盘。以下是可以观察到同图连续、却没有这条因果通道的反例。','']
    for q in windows:
        if q.first.arm=='R' and q.same_three:
            out.append(f'- {trace(q)}。三人各开 {q.original} 格。')
    out+=['','## 逐格撤销中间人的动作','',
          '取 A、B 都开过但 B 没见到果子的位置。依次检查它是否在 C 眼前结果、C 是否真的采到、'
          '只删掉 B 对这一格的开格是否会使这颗果子消失。最后一项只测一颗果子是否依赖行动。','',
          '| 路 | B 填过的空处 | C 见果 | C 采到 | 单删 B 则失果 | 其中 B 开超过 18 格 | 单删有效窗口 | 涉及地块 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for a,d in by.items():
        out.append(cells([a,*d['flow'],d['forced'],d['linked'],d['linked_seeds']]))
    out+=['','在 P 中，若 B 开的格子多于 18，删去其中一格后仍有至少 18 个优先位置。'
          '该处原本已经结果的条件下，单删会失果是必然结果。'
          '在另外的情况下，仍要核对具体天气。表中前五个数据栏以位置次计数，相同坐标可以在不同窗口再次出现。'
          '反向核查也成立。P 上同时抹去 A 所有在 B 眼前没有显示的开格，B 整盘不变。'
          '这不排除 B 从其余格子的排列推断出隐藏部分。','',
          '## 怎样复查','',
          '从仓库根目录运行 `python3 -B -m renewal.report`。先从 544 张公开页重建全盘，再与图录存下的 100 位数字核对，'
          '最后逐项比较本页和 JSONL。两份表示来自相同档案。程序不访问任何模型或私有会话。','',
          'JSONL 每行是一组三人访问。A、B、C 为公开编号。same 表示全盘非空同图。effect 表示把前人的全部开格撤去，'
          '下一次盘面会改变。S_at_C_same_as_A 指同一时点 S 的终局与 A 相同。末四个字段分别为 B 填过的旧空处、'
          '其中 C 见果、C 真采到和单删 B 会失果的位置，按 10y+x 编号。每项是前一项的子集，空串表示无。','']
    return '\n'.join(out)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    e,w=r.audit()
    for name,body in [('windows.jsonl',ledger(w)),('REVIEW.md',report(e,w))]:
        path=r.HERE/name
        if args.write:
            path.write_text(body)
        require(path.read_text()==body,'different '+name)
    print('verified',len(e),'handoffs and',len(w),'three-person windows')


if __name__=='__main__':
    main()
