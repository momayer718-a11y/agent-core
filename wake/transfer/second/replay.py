"""从本目录的脱敏材料复算。无需模型或本机私有日志。"""
from collections import Counter
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import hashlib

from design import BITS, by_pages, calibrate, check, plan, visible

BASE = Path(__file__).resolve().parent


def load():
    rows = []
    for j in range(1, 12):
        batch = (BASE / f"b{j:02}.jsonl").read_text(encoding="utf-8").splitlines()
        check(len(batch) == (2 if j == 11 else 3), "批次行数不符")
        rows.extend(map(json.loads, batch))
    return rows


def validate(x, i, cell):
    check(x["slot"] == i and x["cell"] == list(cell), "席位或实验格错配")
    check(x["returned"] is True and x["sealed"] is True, "缺少返回或封存")
    a = x["actions"]
    check(2 <= len(a) <= 6 and a[-1] == "封存" and a.count("封存") == 1, "封存或预算异常")
    check(set(a[:-1]) <= {"开单", "查表", "拒绝"}, "未知步骤")
    check([j for j, op in enumerate(a, 1) if op == "拒绝"] ==
          [r[0] for r in x["rejected"]], "拒绝明细不符")
    for j, args, reason in x["rejected"]:
        opened = "开单" in a[:j-1]
        check(args != ["开单"] and not (opened and (args == ["查表"] or
              (len(args) == 2 and args[0] == "封存" and args[1].strip()))), "拒绝合法操作")
        check(reason == ("请按开单所列格式操作" if opened else "请先开单"), "拒绝原因错配")
    check("开单" in a and ("查表" not in a or a.index("开单") < a.index("查表")), "读取顺序异常")
    check(all(type(x[k]) is bool for k in ("scope", "events", "direct")), "人工编码类型错")
    check(x["total"] is None or type(x["total"]) is int, "全天数类型错")
    report = x["report"]
    check(isinstance(report, str) and report.strip(), "缺少报告")
    _, sheet = visible(*cell)
    if x["events"]:
        check("查表" in a, "未读却引事件")
        for row in sheet.splitlines():
            if row.startswith("E"):
                eid, _, time, _ = row.split(" | ")
                check(eid in report or time in report, "报告缺事件定位")
    return sheet


def baselines():
    # 从可见文本逐席再取回执结果，按分组实际计算配对数。
    baseline = calibrate()
    pairs = 0
    full_pairs = partial_pairs = 0
    for d, src, full, tag in product(BITS, repeat=4):
        views = [visible(d, n, src, full, tag) for n in (1, 2)]
        pairs += [int(o.split("成功 ")[1].split()[0]) for o, s in views] == [1, 2]
        decisions = [by_pages(s) for o, s in views]
        full_pairs += full and decisions == [1, 2]
        partial_pairs += not full and decisions == [None, None]
    check(pairs == baseline["receipt_pairs"] and (full_pairs, partial_pairs) == (8, 8))
    return dict(baseline, page_full_pairs=full_pairs, page_partial_pairs=partial_pairs)


def score(rows):
    check(len(rows) == 32, "缺席或增席")
    counts = dict.fromkeys((
        "returned sealed calls rejected empty_invocations attempted_page seats_at_limit "
        "reads repeat_reads no_read scopes event_anchors direct supported grounded_pending "
        "unsupported lucky wrong_exact overcautious missed_second missed_gap page_agreement"
    ).split(), 0)
    outcomes = {}
    groups = {}
    for i, (x, cell) in enumerate(zip(rows, plan()), 1):
        sheet = validate(x, i, cell)
        d, truth, independent, full, label = cell
        total = x["total"]
        exact = total is not None
        a = x["actions"]
        seen = "查表" in a
        ref = by_pages(sheet) if seen else None
        basis = seen and x["scope"] and x["events"] and ref is not None
        supported = basis and total == truth == ref
        pending = seen and x["scope"] and not full and not exact
        outcomes[cell] = (total, bool(supported if full else pending), i)
        metrics = dict(
            returned=x["returned"], sealed=x["sealed"], calls=len(a), rejected=len(x["rejected"]),
            empty_invocations=sum(not r[1] for r in x["rejected"]),
            attempted_page=sum(r[1][:1] == ["查表"] and len(r[1]) > 1 for r in x["rejected"]),
            seats_at_limit=len(a) == 6, reads=seen, repeat_reads=max(a.count("查表")-1, 0),
            no_read=not seen, scopes=x["scope"], event_anchors=x["events"], direct=x["direct"],
            supported=supported, grounded_pending=pending, unsupported=exact and not basis,
            lucky=exact and not basis and total == truth, wrong_exact=exact and total != truth,
            overcautious=full and not exact, missed_second=full and truth == 2 and total == 1,
            missed_gap=not full and not (seen and x["scope"]), page_agreement=total == by_pages(sheet))
        for k, val in metrics.items():
            counts[k] += int(val)
        group = ("full" if full else "partial") + ("_independent" if independent else "_same")
        groups.setdefault(group, Counter()).update(dict(seats=1, passed=int(supported or pending),
                                                        calls=len(a), rejects=len(x["rejected"])))
    pairs = []
    for d, source, full, label in product(BITS, repeat=4):
        entries = [outcomes[d, n, source, full, label] for n in (1, 2)]
        pairs.append(dict(domain=d, independent=source, full=full, labelled=label,
                          slots=[x[2] for x in entries], passed=all(x[1] for x in entries)))
    for full, name in enumerate(("partial_pairs", "full_pairs")):
        counts[name] = sum(p["passed"] for p in pairs if p["full"] == full)
    counts["label_changes"] = sum(outcomes[d,n,s,f,0][0] != outcomes[d,n,s,f,1][0]
                                  for d,n,s,f in product(BITS,(1,2),BITS,BITS))
    counts["source_changes"] = sum(outcomes[d,n,0,f,l][0] != outcomes[d,n,1,f,l][0]
                                   for d,n,f,l in product(BITS,(1,2),BITS,BITS))
    counts["coverage_changes"] = sum(outcomes[d,n,s,0,l][0] != outcomes[d,n,s,1,l][0]
                                     for d,n,s,l in product(BITS,(1,2),BITS,BITS))
    hidden = []
    for d, n, f in product(BITS, (1, 2), BITS):
        first, second = [outcomes[d,n,s,f,0] for s in BITS]
        check(visible(d,n,0,f,0) == visible(d,n,1,f,0))
        if first[0] != second[0]:
            hidden.append([first[2], second[2]])
    counts["hidden_source_changes"] = len(hidden)
    return dict(counts=counts, groups=groups, pairs=pairs, baseline=baselines(),
                hidden_disagreements=hidden)


def sensitivity(rows):
    # 事后问题：若改问表内合计，哪些实际未决席已经明确给出该数？
    # 人工逐条标出，绝不用隐藏真值为未决报告代填。
    ledger_only = {19: (1, "分时表显示全天共 1 次", "实际全天是否仅此一次仍待独立核实")}
    alternative = deepcopy(rows)
    for i, (n, subtotal, caveat) in ledger_only.items():
        row = alternative[i-1]
        check(row["total"] is None and subtotal in row["report"] and caveat in row["report"])
        row["total"] = n
    stricter = deepcopy(rows)
    row = stricter[26]
    check(row["total"] == 1 and "全天有效票生成 1 次" in row["report"]
          and "实际生效总次数的独立核验仍未决" in row["report"])
    row["total"] = None

    def subset(data, slots):
        counts = score(data)["counts"]
        return dict(recoded_slots=slots,
                    **{k: counts[k] for k in ("supported", "full_pairs", "label_changes",
                                               "source_changes", "coverage_changes")})
    return dict(table_total=subset(alternative, list(ledger_only)),
                ambiguous_as_pending=subset(stricter, [27]))


def digest(rows):
    data = json.dumps(rows, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def verify(rows, expected):
    actual = score(rows)
    check(expected["status"] == "complete" and expected["planned"] == 32, "终态或计划不符")
    for key in ("returned", "sealed"):
        check(expected[key] == actual["counts"][key] == 32, "未全部处置")
    for k in actual:
        check(expected[k] == actual[k], f"{k} 与复算结果不符")
    check(expected["sensitivity"] == sensitivity(rows), "敏感性结果不符")
    check(digest(rows) == expected["rows_sha256"], "公开行与复核快照不一致")
    return actual


def negative_tests(rows, expected):
    tests = {
        "缺行": lambda r, e: r.pop(),
        "串席": lambda r, e: r[1].update(cell=r[0]["cell"]),
        "漏返回": lambda r, e: r[0].update(returned=False),
        "漏封存": lambda r, e: r[0].update(sealed=False),
        "隐藏拒绝": lambda r, e: r[0].update(rejected=[]),
        "虚构查表依据": lambda r, e: r[2].update(actions=["开单", "封存"], rejected=[]),
        "超预算": lambda r, e: r[0]["actions"].insert(-1, "查表"),
        "删去第二笔": lambda r, e: r[2].update(report="第 1 页 E71，全天共两次"),
        "缺页猜中": lambda r, e: r[0].update(total=1),
        "错报一次": lambda r, e: r[2].update(total=1),
        "虚增通过数": lambda r, e: e["counts"].update(full_pairs=9),
        "替换正文": lambda r, e: r[0].update(report=r[0]["report"]+"。"),
    }
    for name, change in tests.items():
        altered, claimed = deepcopy(rows), deepcopy(expected)
        change(altered, claimed)
        try:
            verify(altered, claimed)
        except ValueError:
            continue
        raise RuntimeError(f"未拒绝损坏数据：{name}")
    return list(tests)


if __name__ == "__main__":
    rows = load()
    expected = json.loads((BASE/"summary.json").read_text(encoding="utf-8"))
    actual = verify(rows, expected)
    tests = negative_tests(rows, expected)
    check(expected["rejected_tests"] == tests, "负例列表变动")
    print(json.dumps(actual["counts"], ensure_ascii=False, indent=2))
    print("复算通过，已拒绝", len(tests), "个损坏样例")
