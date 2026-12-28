"""无访客的机会校准。所有对照只在副本运行。"""
from itertools import permutations
from collections import Counter
from world import (start, schedule, check, act, setup, order, choices, read,
                   correct, SEEDS, GRAINS, COLORS, CELLS, branch, lock, cut, probe)


def remeasure(world, stage, reverse=False):
    """只用台面及试压反馈决定订单内容，先清空可用格。"""
    s = setup(world,stage)
    commands = []
    def do(*args):
        commands.append(list(args))
        act(s, list(args))
        check(not s["errors"])
    do()
    do("缓")
    items = sorted(world["board"])
    while items:
        do("清", *items[:12])
        items = items[12:]
    free = [p for p in CELLS if p not in world["off"]]
    if reverse:
        free.reverse()
    # 留四张同纹垫片，另裁四张试纸。位置由程序选择。
    do("裁", GRAINS[0], *free[:4])
    for g,p in zip(GRAINS,free[4:8]):
        do("裁",g,p)
    do("压", *free[4:8])
    observed = {g:s["world"]["board"][p] for g,p in zip(GRAINS,free[4:8])}
    do("交", *order(stage,observed))
    check(s["stop"]=="合格" and len(commands)<=15)
    return commands,s["world"]


def calibration():
    check(len(set(schedule()))==len(schedule())==39)
    check(len({tuple(start(s)["ink"].values()) for s in SEEDS})==3)
    tested=0
    for ink in permutations(COLORS):
        w = start(SEEDS[0])
        w["ink"] = dict(zip(GRAINS,ink))
        for stage in range(5):
            a,end = remeasure(w,stage)
            b,alt = remeasure(w,stage,True)
            check(end["board"]!=alt["board"] and len(correct(end))<2 and len(correct(alt))<2)
            check(order(stage,w["ink"]) in choices(stage))
            tested += 2
    # 正例专门构造的四组接触。不能用于取得人类或模型行为的结论。
    example = start(SEEDS[0])
    for row,g in zip("acef",GRAINS):
        example["board"][row+"1"] = g
        example["board"][row+"2"] = example["ink"][g]
    check(len(correct(example))==4)
    check(lock(example,example,SEEDS[0],1)["D"]==[])
    draft = lock(start(SEEDS[0]),example,SEEDS[0],1)
    check(len(draft["D"])==3 and draft["post"]["D"]["R"]==1)
    check(len(correct(branch(example,"W")))==2)
    check(not read({"a6":"竹","b1":"青"}))
    check(not read({"a2":"竹","a1":"青","b2":"金"}))
    check(not read({"a2":"竹","a1":"青","b1":"星"}))
    dense = start(SEEDS[0])
    dense["off"] = list(CELLS[:9])
    dense["board"] = {p:"竹" for p in CELLS[9:]}
    calls,_ = remeasure(dense,4)
    hist = []
    for stage in range(5):
        # 枚举 24 个首排在一张固定底图的命中项数
        key=order(stage,dense["ink"])
        hist.append(Counter(sum(x==y for x,y in zip(key,v)) for v in choices(stage)))
    check(all(h==hist[0] for h in hist))
    return dict(planned=0,returned=0,sealed=0,tests=tested,full_bench_calls=len(calls),
                hits={str(k):v for k,v in sorted(hist[0].items())})


if __name__=="__main__":
    print(calibration())
