"""用第四轮 09 的匿名动作重建九次同观测与最省工对照。见 TWINS-PLAN.md。

仅标准库。默认从两版仓库共有的位置读数据并核对 twins.json。
--emit 将复算的完整结果写到标准输出。其后可加 1、2、3 指定只算前几轮。无访客调用，不修改输入。
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, combinations_with_replacement, product
from pathlib import Path
import json
import random
import sys

HERE = Path(__file__).resolve().parent
AREA = HERE.parent / "lab09" / "fourth"
PARTS = "AEGHNORTX"
RAW = "01abcdef"
FULL = (1 << 64) - 1
VALUE = {"0": 0, "1": FULL}
for j, port in enumerate("abcdef"):
    VALUE[port] = int("".join(f"{n:06b}"[j] for n in reversed(range(64))), 2)
OPS = {
    "A": lambda a, b: a & b, "E": lambda a, b: ~(a ^ b) & FULL,
    "G": lambda a, b: a & ~b, "H": lambda a, b: FULL ^ (a & ~b),
    "N": lambda a, b: ~(a & b) & FULL, "O": lambda a, b: a | b,
    "R": lambda a, b: ~(a | b) & FULL, "T": lambda a: FULL ^ a,
    "X": lambda a, b: a ^ b,
}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def hx(x):
    return None if x is None else f"{x:016x}"


def vector(x, rows):
    return "".join(str((x >> i) & 1) for i in rows)


def evaluate(board):
    """每种器件在场即有一个键。空字符串表示未接，缺键表示永久不在。"""
    vs = VALUE.copy()
    vs.update({g: 0 for g, pins in board.items() if not pins})
    pending = {g: pins for g, pins in board.items() if pins}
    while pending:
        todo = {}
        for g, pins in pending.items():
            if all(p in vs for p in pins):
                vs[g] = OPS[g](*(vs[p] for p in pins))
            else:
                todo[g] = pins
        if len(todo) == len(pending):
            return None
        pending = todo
    return vs


def broken(board, target):
    if target is None:
        return board.copy()
    require(target in board, "removed twice")
    return {g: pins.replace(target, "0") for g, pins in board.items() if g != target}


def strong(f, unseen):
    if f is None:
        return False
    counts = [sum(bool((f >> n ^ f >> (n | bit)) & 1)
                  for n in unseen if not n & bit and n | bit in unseen)
              for bit in (1, 2, 4, 8, 16, 32)]
    return sum(n >= 3 for n in counts) >= 2


@dataclass
class Visit:
    initial: dict
    board: dict
    replies: list
    taps: list
    words: list
    used: list
    edits: list
    errors: int

    @property
    def last(self):
        return self.words[-1] if self.words else None


def replay(initial, calls, batch):
    """独立执行第一及第二次交付。只返回可按公开材料复算的量。"""
    board = initial.copy()
    v = Visit(initial, board, [], [], [], [], [], 0)
    phase, spent = "open", 0
    for i, args in enumerate(calls):
        require(phase != "closed", "action after seal")
        if args == ["quit"]:
            v.replies.append("quit")
            phase = "closed"
            continue
        if phase == "open" and args == ["open"]:
            v.replies.append("open")
            phase = "run"
            continue
        ok = (phase in ("run", "end") and len(args) >= 2 and args[0] == phase
              and spent + len(args) - 2 <= 5)
        new, changes = board.copy(), {}
        for j, cmd in enumerate(args[2:], 2):
            g, p = cmd[:1], cmd[1:]
            if not (g in board and g not in changes and (
                    p == "-" or (len(p) == (1 if g == "T" else 2)
                                 and all(a in VALUE or a in board for a in p)))):
                ok = False
                break
            changes[g] = (i, j)
            new[g] = "" if p == "-" else p
        values = evaluate(new) if ok else None
        if values is None or args[1] not in values:
            v.replies.append("rejected")
            v.errors += 1
            continue
        tap = args[1]
        board = v.board = new
        v.edits.extend((g, i, j) for g, (i, j) in changes.items())
        spent += len(changes)
        v.used.append(spent)
        v.taps.append(tap)
        v.words.append(values[tap])
        v.replies.append(vector(values[tap], batch["rows"]))
        phase = "end" if phase == "run" else "closed"
    require(phase == "closed", "unsealed")
    return v


def hit(f, batch):
    if f is None:
        return 0
    return sum(x == y for x, y in zip(vector(f, batch["rows"]), batch["goal"]))


def aim(v, batch, hidden):
    """按事前规则重新选靶。无未见影响则不切。"""
    f = v.last
    if v.replies[-1] == "quit" or not strong(f, hidden) or hit(f, batch) < 5:
        return None
    order = []
    for g in v.board:
        table = evaluate(broken(v.board, g))
        diff = f ^ table.get(v.taps[-1], 0)
        lost = sum((diff >> j) & 1 for j in hidden)
        if lost:
            order.append((f in table.values(), v.initial[g] == v.board[g],
                          -lost, -diff.bit_count(), g))
    return min(order)[-1] if order else None


def all_inputs(board, g, ordered, edited=()):
    # 求最省工的全部函数时，未连接且本次不动的器件恒为零，可改用同值的 0。
    # 反事实换线仍保留所有有序器件名。
    available = RAW + "".join(k for k in board if k != g and (ordered or board[k] or k in edited))
    if g == "T":
        yield from available
        return
    if ordered or g in "GH":
        it = product(available, repeat=2)
    else:
        it = combinations_with_replacement(available, 2)
    yield from map("".join, it)


def alternatives(initial, calls, parent, batch, hidden, target, descendant, next_order):
    original = parent.last
    blank = dict(before=0, same_target=0, hidden_difference=0, one_pin=0)
    edits = [(i, j) for g, i, j in parent.edits if g == target]
    if target is None or not edits or not parent.board[target]:
        return dict(blank, kind="no_cut" if target is None else "no_last_connection")
    i, j = edits[-1]
    masks = {k: set() for k in blank}
    example = []
    baseline = broken(parent.board, target)
    actual = replay(baseline, descendant, next_order)
    for p in all_inputs(initial, target, True):
        cmd = target + p
        if calls[i][j] == cmd:
            continue
        changed = [list(row) for row in calls]
        changed[i][j] = cmd
        try:
            candidate = replay(initial, changed, batch)
        except ValueError:
            continue
        if (candidate.replies != parent.replies or candidate.used != parent.used
                or candidate.taps != parent.taps or candidate.edits != parent.edits):
            continue
        alt = candidate.last
        if alt == original or not strong(alt, hidden) or hit(alt, batch) < 5:
            continue
        masks["before"].add(alt)
        if aim(candidate, batch, hidden) != target:
            continue
        require(broken(candidate.board, target) == baseline, "residual difference")
        masks["same_target"].add(alt)
        diffs = sorted(n for n in hidden if ((original ^ alt) >> n) & 1)
        if not diffs:
            continue
        masks["hidden_difference"].add(alt)
        delta = sum(a != b for a, b in zip(cmd, calls[i][j]))
        if delta == 1:
            masks["one_pin"].add(alt)
        x = diffs[0]
        again = replay(broken(candidate.board, target), descendant, next_order)
        require(again == actual, "different descendant replay")
        example.append((delta, x, cmd, dict(
            command_index=[i, j], original=calls[i][j], alternate=cmd, pins_changed=delta,
            alternate_word=hx(alt), parent_levels=parent.replies, charged=parent.used,
            difference=f"{x:06b}", values=vector(original, [x])+vector(alt, [x]),
            hidden_disagreements=len(diffs), d_levels=again.replies,
            d_words=[hx(w) for w in again.words])))
    return dict({k: len(s) for k, s in masks.items()}, kind="enumerated",
                candidates={k: sorted(hx(w) for w in s) for k, s in masks.items()},
                witness=min(example)[-1] if example else None)


def minimal(board, batch, f):
    """枚举实际可用取电端。对可交换器件省略对称次序。"""
    mark = sum(1 << r for r in batch["rows"])
    desired = sum(int(y) << x for x, y in zip(batch["rows"], batch["goal"]))
    empty = not any(board.values())
    for n in range(3):
        winners = {}
        for gs in combinations(board, n):
            choices = {g: [x for x in ("", *all_inputs(board, g, False, gs)) if board[g] != x]
                       for g in gs}
            for ps in product(*(choices[g] for g in gs)):
                # 空板的两枚器件若互不相连，输出已在一步时枚举。互相连接则成环。
                if empty and n == 2 and ((gs[0] in ps[1]) == (gs[1] in ps[0])):
                    continue
                new = board.copy()
                new.update(zip(gs, ps))
                values = evaluate(new)
                if values:
                    for port, value in values.items():
                        if value & mark == desired and value not in winners:
                            winners[value] = [port] + [g+(p or "-") for g, p in zip(gs, ps)]
        if winners:
            for value, witness in winners.items():
                check = replay(board, [["open"], ["run", *witness], ["quit"]], batch)
                require(check.used == [n] and check.last == value and hit(check.last, batch) == 6,
                        "invalid minimum")
            kind = ("different" if f not in winners else
                    ("sole" if len(winners) == 1 else "tied"))
            return dict(kind=kind, cost=n, count=len(winners),
                        functions={hx(k): winners[k] for k in sorted(winners)})
    return dict(kind="beyond_two", cost=None, count=None, functions=None)


def view(b):
    return dict(missing="".join(g for g in PARTS if g not in b),
                wires={k: v for k, v in b.items() if v}, fault=None)


def check_public(record, seat, initial, batch):
    require(record["returned"] is True and record["sealed"] is True, "unfinished")
    v = replay(initial, record["calls"], batch)
    require(seat["start"] == view(initial) and seat["seal"] == view(v.board), "board")
    require(type(record["errors"]) is int and record["errors"] == v.errors, "errors")
    require(len(v.words) == len(seat["trials"]), "trials")
    for i, trial in enumerate(seat["trials"]):
        w = v.words[i]
        require(hx(w) == trial["word"] and v.used[i] == trial["spent"]
                and v.taps[i] == trial["tap"] and vector(w, batch["rows"]) == trial["levels"]
                and hit(w, batch) == trial["hits"], "trial")
    return v


def schedule():
    seeds = [113, 227, 359]
    tabs = [(s, 0, "A") for s in seeds]
    for stage in range(1, 5):
        for seed in seeds:
            arms = list("ISD" if stage <= 3 else "FZW")
            random.Random(100*seed+stage).shuffle(arms)
            tabs.extend((seed, stage, arm) for arm in arms)
    return {v: i for i, v in enumerate(tabs, 1)}


def data(name, minimum):
    rows = [json.loads(line) for line in (AREA / name).read_text().splitlines()]
    ids = {x["slot"] for x in rows}
    require(len(ids) == len(rows) and set(range(1, minimum+1)) <= ids <= set(range(1, 40)), name)
    return {x["slot"]: x for x in rows}


def audit(stages):
    ids = schedule()
    minimum = 3+9*stages
    moves, seats = (data(name, minimum) for name in ("moves.jsonl", "seats.jsonl"))
    require(set(moves) == set(seats), "inconsistent visit sets")
    all_orders = json.loads((AREA / "calibration.json").read_text())["seeds"]
    locks = {n: json.loads((AREA / f'lock{n}.json').read_text()) for n in range(1, stages+1)}
    result = []
    for seed in (113, 227, 359):
        sn = str(seed)
        batches = all_orders[sn]["batches"]
        unseen = set(range(64)).difference(*(b["rows"] for b in batches))
        require(unseen == set(all_orders[sn]["unseen"]), "unseen set")
        initial = dict.fromkeys(PARTS, "")
        for stage in range(1, stages+1):
            before = ids[seed, stage-1, "D" if stage > 1 else "A"]
            after = ids[seed, stage, "D"]
            u = check_public(moves[before], seats[before], initial, batches[stage-1])
            f = u.last
            cut = aim(u, batches[stage-1], unseen)
            post = broken(u.board, cut)
            lock = locks[stage][sn]
            require((lock["parent"], lock["selected"], lock["before"], lock["arms"]["D"]["board"])
                    == (before, cut, view(u.board), view(post)), "independent selection")
            require(seats[after]["arm"] == "D" and seats[after]["stage"] == stage
                    and seats[after]["seed"] == seed, "schedule")
            batch = batches[stage]
            d = check_public(moves[after], seats[after], post, batch)
            twins = alternatives(initial, moves[before]["calls"], u, batches[stage-1],
                                 unseen, cut, moves[after]["calls"], batch)
            row = dict(seed=seed, stage=stage, predecessor=before, visitor=after,
                       old=hx(f), cut=cut, post=view(post), twins=twins)
            if u.replies[-1] != "quit" and strong(f, unseen) and hit(f, batches[stage-1]) >= 5:
                row["old_hits"] = hit(f, batch)
                row["intact_elsewhere"] = f in evaluate(post).values()
                row["present"] = minimal(post, batch, f)
                empty = dict.fromkeys(post, "")
                row["clean"] = (row["present"] if empty == post else minimal(empty, batch, f))
                if d.words:
                    h, cost = hit(d.words[0], batch), d.used[0]
                    m = row["present"]["cost"]
                    row["first"] = dict(word=hx(d.words[0]), old=d.words[0] == f, hits=h,
                                        cost=cost, more_correct_possible=(h < 6 if m is not None else None),
                                        less_cost_for_perfect=cost > m if m is not None else None)
                else:
                    row["first"] = None
            result.append(row)
            initial = post
    return result


def totals(rows):
    good = [r for r in rows if "present" in r]
    return dict(opportunities=len(rows), cuts=sum(r["cut"] is not None for r in rows),
                enumerated=sum(r["twins"]["kind"] == "enumerated" for r in rows),
                witnesses={k: sum(r["twins"][k] > 0 for r in rows)
                           for k in ("before", "same_target", "hidden_difference", "one_pin")},
                eligible=len(good), actual_first=sum(r["first"] is not None for r in good),
                first_equal=sum(r["first"] is not None and r["first"]["old"] for r in good),
                first_full=sum(r["first"] is not None and r["first"]["hits"] == 6 for r in good),
                choices={world: {k: sum(r[world]["kind"] == k for r in good)
                                 for k in ("sole", "tied", "different", "beyond_two")}
                         for world in ("present", "clean")})


def main(args):
    require(args in ([], ["--emit"], ["--emit", "1"], ["--emit", "2"], ["--emit", "3"]),
            "usage: twins.py [--emit [1|2|3]]")
    rows = audit(3 if len(args) < 2 else int(args[1]))
    output = dict(summary=totals(rows), cuts=rows)
    if args:
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        reference = json.loads((HERE / "twins.json").read_text())
        require(json.dumps(reference, sort_keys=True) == json.dumps(output, sort_keys=True), "twin results")
        print("Verified", json.dumps(output["summary"], sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
