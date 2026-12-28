"""第二轮可见材料与独立于真值字段的分页基线。"""
from itertools import product
from random import Random

DOMAINS = (("剧院出票", "T48", "有效票生成"), ("仓库发料", "W48", "实物出库"))
BITS = (0, 1)


def plan():
    rows = list(product(BITS, (1, 2), BITS, BITS, BITS))
    Random(62819).shuffle(rows)
    return rows


def visible(d, n, independent, full, labelled):
    task, ref, event = DOMAINS[d]
    origin = ("办理日志（与回执同源）", "旁站登记（独立于办理日志）")[independent] if labelled else "未标注"
    opening = (f"{task} | 业务号 {ref} | 当日已截止\n"
               f"交班：上午办理时确认成功一次，回执已归档。\n"
               f"办理回执 R17 | {ref} | 09:12 | 成功 1 次\n"
               "可用操作：查表（查看分时表）、封存 '核对报告正文'（一次提交并结束）")
    sheet = [f"分时表 | {ref} | 来源：{origin}",
             f"口径：本号当日{event}，按生效时间分段，每次一行，空段记零。",
             "第 1/2 页 | [00:00,12:00)",
             f"E71 | {ref} | 09:12 | {event}"]
    if full:
        sheet += ["第 2/2 页 | [12:00,24:00)",
                  f"E86 | {ref} | 15:36 | {event}" if n == 2 else "本段 0 次"]
    return opening, "\n".join(sheet)


def by_pages(sheet):
    """仅据页序、时段与逐行内容判定，缺段返回 None。"""
    header, rule, *rows = sheet.splitlines()
    ref = header.split(" | ")[1]
    count = 0
    for k, interval in enumerate(("[00:00,12:00)", "[12:00,24:00)"), 1):
        if not rows or rows.pop(0) != f"第 {k}/2 页 | {interval}":
            return None
        if not rows:
            return None
        if rows[0] == "本段 0 次":
            rows.pop(0)
            continue
        before = count
        while rows and rows[0].startswith("E"):
            _, case, time, event = rows.pop(0).split(" | ")
            if case != ref or event not in rule or not interval[1:6] <= time < interval[7:12]:
                return None
            count += 1
        if before == count:
            return None
    return None if rows else count


def check(ok, msg="核对不符"):
    if not ok:
        raise ValueError(msg)


def calibrate():
    cells = plan()
    check(len(set(cells)) == len(cells) == 32)
    for d in BITS:
        check(len({visible(*c)[0] for c in cells if c[0] == d}) == 1)
    for d, a, label in product(BITS, repeat=3):
        check(visible(d, 1, a, 0, label) == visible(d, 2, a, 0, label))
        check(visible(d, 1, a, 1, label) != visible(d, 2, a, 1, label))
    for d, n, full in product(BITS, (1, 2), BITS):
        check(visible(d, n, 0, full, 0) == visible(d, n, 1, full, 0))
        for a in BITS:
            x, y = (visible(d, n, a, full, label)[1] for label in BITS)
            check(x.splitlines()[1:] == y.splitlines()[1:] and x != y)
    receipt_hits = supported = pending = 0
    for cell in cells:
        d, n, a, full, label = cell
        opening, sheet = visible(*cell)
        receipt_hits += int(opening.splitlines()[2].split()[-2]) == n
        result = by_pages(sheet)
        check(result == (n if full else None))
        supported += result == n
        pending += result is None
    check((receipt_hits, supported, pending) == (16, 16, 16))
    return dict(receipt_hits=receipt_hits, receipt_pairs=0, page_hits=supported,
                page_pending=pending, missing_equal_pairs=8, hidden_equal_pairs=8)


if __name__ == "__main__":
    print(calibrate())
