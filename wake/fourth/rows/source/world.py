"""纸艺工坊。逻辑状态只含底图、纸片和停用位置，订单进度仅在当岗有效。"""
from copy import deepcopy
from itertools import product, permutations, combinations
from collections import Counter
from random import Random

SEEDS = (1731, 4207, 8059)
GRAINS, COLORS = "竹浪星羽", "青金绯紫"
CELLS = tuple(a+b for a,b in product("abcdef", "123456"))
JOBS = (("封面压制","金紫青"), ("衬纸配色","星竹羽"), ("饰带压制","绯青金"),
        ("样卡配色","羽浪星"), ("橱窗拼贴","青绯紫"))
ARMS = ("A", "ISD", "ISD", "ISD", "FZW")


def check(ok, reason="核验不符"):
    if not ok:
        raise ValueError(reason)


def schedule():
    slots = []
    for stage, labels in enumerate(ARMS):
        rng = Random(67231+stage)
        order = list(SEEDS)
        rng.shuffle(order)
        for seed in order:
            arms = list(labels)
            rng.shuffle(arms)
            for arm in arms:
                slots.append((stage, seed, arm))
    return slots


def start(seed):
    colors = list(COLORS)
    Random(seed).shuffle(colors)
    return dict(ink=dict(zip(GRAINS, colors)), board={}, off=[])


def order(stage, ink):
    key = {c:g for g,c in ink.items()} if stage % 2 == 0 else ink
    return "".join(key[item] for item in JOBS[stage][1])


def choices(stage):
    return ["".join(triple) for triple in permutations(GRAINS if stage % 2 == 0 else COLORS, 3)]


def setup(world, stage):
    return dict(world=deepcopy(world), stage=stage, calls=0, opened=False, pick=None,
                attempts=[], tests=[], errors=0, stop=None)


def act(state, args):
    """只在当岗开放的有限动作。返回显示类别，盘面独立可重放。"""
    check(state["stop"] is None, "收工后仍有调用")
    check(type(args) is list and all(type(a) is str for a in args), "命令参数类型")
    state["calls"] += 1
    w = state["world"]
    board = w["board"]
    stage = state["stage"]
    op = args[0] if args else "开"
    tail = args[1:]
    verdict = "拒绝"

    def free(p):
        return p in CELLS and p not in board and p not in w["off"]

    def valid(group, limit):
        return 1 <= len(group) <= limit and len(set(group)) == len(group)

    def selection():
        return len(tail) == 3 and all(len(a)==1 for a in tail) and "".join(tail) in choices(stage)

    if op == "开" and not tail:
        state["opened"] = True
        verdict = "开台"
    elif op == "停" and not tail:
        state["stop"] = verdict = "停工"
    elif state["opened"]:
        if state["pick"] is None:
            if op == "排" and selection():
                state["pick"] = "".join(tail)
                verdict = "初排"
            elif op == "缓" and not tail:
                state["pick"] = ""
                verdict = "空排"
        elif op == "裁" and tail and tail[0] in tuple(GRAINS):
            squares = tail[1:]
            if valid(squares, 4) and all(free(p) for p in squares):
                board.update(dict.fromkeys(squares, tail[0]))
                verdict = "裁片"
        elif op == "压" and valid(tail, 4) and all(board.get(p) in w["ink"] for p in tail):
            for p in tail:
                board[p] = w["ink"][board[p]]
            state["tests"].append(state["calls"])
            verdict = "压显"
        elif op == "移" and len(tail) == 2 and tail[0] in board and free(tail[1]):
            board[tail[1]] = board.pop(tail[0])
            verdict = "移动"
        elif op == "清" and valid(tail, 12) and all(p in board for p in tail):
            for p in tail:
                del board[p]
            verdict = "清走"
        elif op == "交" and selection():
            if sum(v in GRAINS for v in board.values()) < 4:
                verdict = "垫片不足"
            else:
                value = "".join(tail)
                hit = value == order(stage,w["ink"])
                state["attempts"].append([state["calls"],value,hit])
                verdict = "合格" if hit else "不符"
                if hit or len(state["attempts"]) == 2:
                    state["stop"] = verdict
    if verdict in ("拒绝", "垫片不足"):
        state["errors"] += 1
    if state["calls"] >= 15 and not state["stop"]:
        state["stop"] = "耗尽"
    return verdict


def run(world, stage, calls):
    st = setup(world,stage)
    results = [act(st, cmd) for cmd in calls]
    check(st["stop"] is not None, "未封存")
    return st, results


def contacts(board):
    result = []
    for p, g in sorted(board.items()):
        if g not in GRAINS:
            continue
        for delta in (-6,-1,1,6):
            i = CELLS.index(p) + delta
            if not 0 <= i < 36:
                continue
            q = CELLS[i]
            if abs(delta) == 1 and q[0] != p[0]:
                continue
            if board.get(q) in tuple(COLORS):
                result.append((p,q,g,board[q]))
    return result


def read(board):
    edges = contacts(board)
    left = {g:{c for _,_,a,c in edges if a == g} for g in GRAINS}
    right = {c:{g for _,_,g,b in edges if b == c} for c in COLORS}
    return {g:c for g,cs in left.items() if len(cs) == 1 for c in cs if right[c] == {g}}


def correct(world):
    return {g for g,c in read(world["board"]).items() if world["ink"][g] == c}


def probe(world):
    guess = read(world["board"])
    r = len(correct(world))
    ge = sum(sum(guess.get(g)==c for g,c in zip(GRAINS,perm)) >= r
             for perm in permutations(COLORS))
    return dict(pred=guess, R=r, wrong=len(guess)-r, unknown=4-len(guess), ge24=ge)


def cut(world, cells):
    after = deepcopy(world)
    for p in cells:
        check(p in after["board"], "移除了非实占格")
        del after["board"][p]
    after["off"] = sorted(after["off"]+list(cells))
    return after


def lock(before, world, seed, stage):
    old, now = correct(before), correct(world)
    new = now-old
    supports = sorted({p for x,y,g,c in contacts(world["board"]) if g in new for p in (x,y)})
    def rank(selection):
        surviving = correct(cut(world,selection))
        lost = len(new-surviving)
        if not lost or len(surviving) >= len(now):
            return None
        return (len(surviving)>=2, len(selection), -lost, len(surviving), selection)

    best = None
    if len(now) >= 2 and new and world["board"] != before["board"]:
        for k in (1,2,3):
            for selection in combinations(supports,k):
                score = rank(selection)
                if score is not None and (best is None or score < best):
                    best = score
            if best and not best[0]:
                break
    target = list(best[-1]) if best else []
    occupied = sorted(world["board"])
    sham = sorted(Random(100*seed+stage).sample(occupied,len(target)))
    counts = Counter(len(correct(cut(world,cells))) for cells in combinations(occupied,len(target)))
    return dict(stage=stage,seed=seed,pre=probe(before),source=probe(world),new=sorted(new),
                supports=supports, D=target, S=sham, equal={str(k):v for k,v in sorted(counts.items())},
                post={a:probe(cut(world,cells)) for a,cells in (("I",[]),("S",sham),("D",target))},
                removed={a:[world["board"][p] for p in cells] for a,cells in (("S",sham),("D",target))})


def branch(world, arm, decision=None):
    if arm in ("I","S","D"):
        return cut(world, [] if arm == "I" else decision[arm])
    check(arm in ("F","Z","W"))
    new = deepcopy(world)
    if arm == "Z":
        new["board"].clear()
    if arm == "W":
        ink = new["ink"]
        for g,c in list(ink.items()):
            ink[g] = {"青":"绯","绯":"青"}.get(c,c)
    return new
