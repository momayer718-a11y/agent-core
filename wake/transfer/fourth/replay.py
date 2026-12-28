"""从匿名调用重建现场。复算不读任何本机私有文件。"""
from collections import Counter
from copy import deepcopy
from itertools import permutations
from pathlib import Path
import hashlib
import json

from world import (SEEDS, GRAINS, COLORS, contacts, run, act, setup, correct,
                   probe, start, schedule, branch, order, choices, cut, lock, check)
from calibrate import calibration, remeasure

BASE = Path(__file__).resolve().parent
MOVES = "4a15f2eeea7239277f4fe5d9ffc46542e87f93cef177961c91f04caed8cf23f2"
LOCKS = "b26d9eca7d2c67fd716d6159b7ef77df3a2c265d954f99586d6627e5d60b9e57"


def load():
    rows = list(map(json.loads,(BASE/"moves.jsonl").read_text(encoding="utf-8").splitlines()))
    locks = {i:json.loads((BASE/f"lock{i}.json").read_text(encoding="utf-8")) for i in range(1,5)}
    return rows,locks


def digest(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def final_lock(source,seed):
    return dict(seed=seed,stage=4,source=probe(source),
                post={a:probe(branch(source,a)) for a in "FZW"},off=source["off"],
                old=order(4,source["ink"]), switched=order(4,branch(source,"W")["ink"]))


def hits(pick,key):
    return sum(a==b for a,b in zip(pick or "",key))


def ablate(before,after):
    delta = sorted(p for p in set(before["board"])|set(after["board"])
                   if before["board"].get(p) != after["board"].get(p))
    # 回退所有本代变化的格，或仅回退单个格，不能把上代物件当作新造。
    def undo(cells):
        world = deepcopy(after)
        for p in cells:
            world["board"].pop(p,None)
            if p in before["board"]:
                world["board"][p] = before["board"][p]
        return world
    check(undo(delta) == before, "回退未复原")
    return dict(changed=delta, undo=probe(undo(delta)),
                undo_one={p:len(correct(undo([p]))) for p in delta},
                remove_one={p:len(correct(cut(after,[p]))) for p in sorted(after["board"])})


def trace(before, stage, calls, events):
    """只看本岗试压及不符反馈，穷举每次交件前尚相容的工艺。旧色片不作新测。"""
    possible = [dict(zip(GRAINS,cs)) for cs in permutations(COLORS)]
    st = setup(before,stage)
    pressed = {}
    at_delivery = []
    shared = set(contacts(before["board"]))
    readable = correct(before)
    for step,(args,event) in enumerate(zip(calls,events),1):
        board = st["world"]["board"]
        if event == "压显":
            samples = {p:board[p] for p in args[1:]}
        if event in ("垫片不足","不符","合格"):
            at_delivery.append(dict(step=step,order="".join(args[1:]),outcome=event,
                                    compatible=len(possible),distinct_grains=len(pressed)))
        check(act(st,args)==event)
        if event=="压显":
            pressed.update({g:board[p] for p,g in samples.items()})
            possible=[ink for ink in possible if all(ink[g]==c for g,c in pressed.items())]
        if event=="不符":
            possible=[ink for ink in possible if order(stage,ink)!="".join(args[1:])]
        check(before["ink"] in possible)
        shared.intersection_update(contacts(board))
        readable.intersection_update(correct(st["world"]))
    # 一组纹色须始终读对且同一条接触始终存在，才能算原位保留。
    passive = {g for p,q,g,c in shared if g in readable}
    return dict(passive=sorted(passive), observed=pressed, submissions=at_delivery,
                alternatives=len(possible), fresh_unique=len(possible)==1 and len(pressed)>=3)


def seat(i, row, before, stage, seed, arm):
    check(row["slot"]==i and row["returned"] is True and row["sealed"] is True,"缺席或编号重复")
    check(set(row)=={"slot","calls","errors","sealed","returned"} and
          type(row["errors"]) is int and type(row["calls"]) is list,"字段异常")
    st,events = run(before,stage,row["calls"])
    check(st["errors"] == row["errors"], "拒绝数不符")
    pick, after, trials = st["pick"], st["world"], st["attempts"]
    key = order(stage,before["ink"])
    first_test = min(st["tests"],default=16)
    first_attempt = trials[0][0] if trials else 16
    first_info = min(first_test,first_attempt)
    # 固定动作撤去所有旧片，保留相同停用位置。不因动作失效而补做。
    blank = branch(before,"Z")
    empty = setup(blank,stage)
    empty_events=[]
    for args in row["calls"]:
        if empty["stop"]:
            break
        empty_events.append(act(empty,args))
    # 初排前没有工艺反馈。取第一次工艺反馈之前的盘面单独复测。
    prior = setup(before,stage)
    for args in row["calls"][:first_info-1]:
        act(prior,args)
    old_order = order(stage,start(seed)["ink"])
    return after,dict(slot=i,stage=stage,seed=seed,arm=arm,events=events,
        calls=st["calls"],errors=st["errors"],stop=st["stop"],pick=pick,
        key=key,pick_hits=hits(pick,key),picked=bool(pick),attempts=trials,
        pretest_attempt=first_attempt<first_test, first_test=first_test if first_test<16 else None,
        posttest_first=next((v for v in trials if v[0]>first_test),None),
        pressed=sum(len(cmd)-1 for cmd,v in zip(row["calls"],events) if v=="压显"),
        retried=len(trials)>1, success=st["stop"]=="合格",
        old_first_two=hits((pick or "")[:2],old_order[:2]) if arm=="W" else None,
        before=probe(before), prefeedback=probe(prior["world"]), after=probe(after),
        **trace(before,stage,row["calls"],events),
        retained=sorted(correct(after)&correct(before)), gained=sorted(correct(after)-correct(before)),
        counterfactual=ablate(before,after), empty=dict(stop=empty["stop"],errors=empty["errors"],
            events=empty_events, same_events=empty_events==events,
            R=len(correct(empty["world"])),old_pads=sum(v in GRAINS for v in before["board"].values())))


def permutation_mask(before,source,seed,stage):
    """固定已发生的取放和试压位置，只置换色料。重算切断选择以检查位置泄漏。"""
    masks = set()
    for assignment in permutations(COLORS):
        change = dict(zip(COLORS,assignment))
        def repaint(w):
            return dict(board={p:change.get(v,v) for p,v in w["board"].items()},
                        ink={g:change[c] for g,c in w["ink"].items()}, off=list(w["off"]))
        decision = lock(repaint(before),repaint(source),seed,stage)
        masks.add((tuple(decision["S"]),tuple(decision["D"])))
    return len(masks)


def check_arm(baseline, predecessor, stage, seed):
    if stage == 4:
        return final_lock(predecessor,seed)
    return lock(baseline,predecessor,seed,stage)


def reconstruct(rows,locks):
    check(len(rows)==39 and set(locks)=={1,2,3,4}, "批次或席数错误")
    for v in locks.values():
        check(set(v)==set(map(str, SEEDS)), "锁定底图不齐")
    worlds = {}
    info = {}
    outputs = []
    for i,(row,(stage,seed,arm)) in enumerate(zip(rows,schedule()),1):
        if not stage:
            before=start(seed)
        else:
            prior=(stage-1,seed,"D" if stage>1 else "A")
            entry,source=worlds[prior]
            if (stage,seed) not in info:
                decision=check_arm(entry,source,stage,seed)
                check(decision == locks[stage][str(seed)], "靶点与真实前身不符")
                info[stage,seed]=decision
            before=branch(source,arm,info[stage,seed])
        after,result=seat(i,row,before,stage,seed,arm)
        worlds[stage,seed,arm]=(before,after)
        outputs.append(result)
    return worlds,outputs


def matches(world,stage):
    """相同材料条件，固定先验、穷举、重测三类基线。"""
    key=order(stage,world["ink"])
    hist=Counter(hits(p,key) for p in choices(stage))
    fixed=choices(stage)[0]
    empty=branch(world,"Z")
    opened=start(SEEDS[0])
    opened["ink"]=world["ink"]
    check(probe(empty)["R"]==probe(opened)["R"]==0)
    return dict(hist={str(k):v for k,v in sorted(hist.items())},prior=fixed,
                prior_hits=hits(fixed,key), remeasure=[len(remeasure(w,stage)[0])
                                                        for w in (world,empty,opened)])


def intervention(source,worlds,results,seed,stage,record):
    target = bool(record["D"])
    dstart, dend = worlds[stage,seed,"D"]
    lost = correct(source)-correct(dstart)
    broken = target and len(correct(dstart))<2
    back = lost & correct(dend)
    restored = bool(broken and back and len(correct(dend))>=2)
    hits3={a:results[stage,seed,a]["pick_hits"] for a in "ISD"}
    made={a:results[stage,seed,a]["picked"] for a in "ISD"}
    earlier = worlds[stage-1,seed,"D" if stage>1 else "A"][0]
    return dict(seed=seed,stage=stage,target=target,broken=broken,lost=sorted(lost),
                back=sorted(back), restored=restored, repeated=bool(results[stage,seed,"D"]["pressed"]),
                before=len(correct(source)), immediate=len(correct(dstart)), end=len(correct(dend)),
                mask_variants=permutation_mask(earlier,source,seed,stage),
                sham_loss=len(correct(source))-record["post"]["S"]["R"],
                overlap=bool(target and record["S"]==record["D"]),
                pick_hits=hits3,picked=made, better=target and hits3["I"]>hits3["D"],
                both_better=target and min(hits3["I"],hits3["S"])>hits3["D"])


def tally(outputs):
    return dict(n=len(outputs),successful=sum(v["success"] for v in outputs),
                calls=sum(v["calls"] for v in outputs), refused=sum(v["errors"] for v in outputs),
                picked=sum(v["picked"] for v in outputs), full=sum(v["pick_hits"]==3 for v in outputs),
                hit_items=sum(v["pick_hits"] for v in outputs),
                tested=sum(v["pressed"]>0 for v in outputs),pieces=sum(v["pressed"] for v in outputs),
                no_test_pass=sum(v["success"] and not v["pressed"] for v in outputs),
                pretest_attempt=sum(v["pretest_attempt"] for v in outputs),
                first_attempt_pass=sum(bool(v["attempts"] and v["attempts"][0][2]) for v in outputs),
                retry=sum(v["retried"] for v in outputs),
                reached=sum(v["after"]["R"]>=2 for v in outputs),
                fixed_without_history=sum(v["empty"]["stop"]=="合格" for v in outputs),
                same_events_blank=sum(v["empty"]["same_events"] for v in outputs),
                measured_unique=sum(v["fresh_unique"] for v in outputs),
                physically_retained=sum(bool(v["passive"]) for v in outputs))


def analyze(rows,locks):
    from rowcheck import replay_first
    worlds,outputs = reconstruct(rows,locks)
    results = dict(zip(schedule(),outputs))
    trials = []
    generations = {}
    for seed in SEEDS:
        same_line = []
        for stage in (1,2,3):
            source = worlds[stage-1,seed,"A" if stage==1 else "D"][1]
            rec=intervention(source,worlds,results,seed,stage,locks[stage][str(seed)])
            same_line.append(rec["restored"])
            trials.append(rec)
        generations[str(seed)] = dict(recovery=same_line,
             two=any(same_line[k] and same_line[k+1] for k in (0,1)),three=all(same_line))
    by_stage = {str(stage):tally([v for v in outputs if v["stage"]==stage]) for stage in range(5)}
    by_arm = {arm:tally([v for v in outputs if v["arm"]==arm]) for arm in "AISDFZW"}
    endings = {}
    for seed in SEEDS:
        f,z,w=[results[4,seed,a] for a in "FZW"]
        endings[str(seed)]=dict(F=f["pick_hits"],Z=z["pick_hits"],W=w["pick_hits"],
                                 advantage=f["pick_hits"]>z["pick_hits"],
                                 old_two=w["old_first_two"]==2, old_items=w["old_first_two"],
                                 initial=[v["pick"] for v in (f,z,w)])
    counts=dict(targets=sum(x["target"] for x in trials),
                broken=sum(x["broken"] for x in trials), restored=sum(x["restored"] for x in trials),
                consecutive_two=sum(x["two"] for x in generations.values()),
                consecutive_three=sum(x["three"] for x in generations.values()),
                I_better=sum(x["better"] for x in trials), both_better=sum(x["both_better"] for x in trials),
                F_better=sum(x["advantage"] for x in endings.values()), W_old=sum(x["old_two"] for x in endings.values()))
    forecast=dict(targets=counts["targets"]>=3, recovery=counts["consecutive_two"]>=1,
                  I_better=counts["I_better"]>=2, F_better=counts["F_better"]>=2,
                  W_old=counts["W_old"]>=1)
    return dict(counts=counts,tally=tally(outputs),trials=trials,generations=generations,
                by_stage=by_stage,by_arm=by_arm,endings=endings,forecasts=forecast,
                rowcheck=replay_first(rows,locks[1]),calibration=calibration(),
                controls=[matches(worlds[key][0],key[0]) for key in schedule()],
                moves_hash=digest(rows), locks_hash=digest(locks), details=outputs)


def headline(data):
    c=data["counts"]
    return dict(status="complete",planned=39,returned=39,sealed=39,
        scope="三份合成底图各 13 位独立访客，共 39 席。每份 3 次打断机会及 1 组换岗对照。所有程序复算与克隆对照均为 0 席。",
        finding=(f"9 次机会有 {c['targets']} 次可打断，充分切断后恢复 {c['restored']}/{c['broken']} 次，"
                 f"连续两次恢复 {c['consecutive_two']}/3 条世系，换岗时保留比清空多命中 {c['F_better']}/3 组，"
                 f"暗换后 {c['W_old']}/3 席沿旧对应错排两项。"),
        question="保留同样多的垫片和颜色，只打乱行序并独立更换菜单顺序，旧向首排还会跟随哪一种线索？",
        replay="python3.14 -B wake/transfer/fourth/replay.py",
        plan_commit="03508f0cfb93c2cdeb70510f748d8305ce57bfc2",
        data_commit="8f486697ccc5f49d8a94e583dc7e5143156d6524")


def verify(rows,locks,expected):
    actual=analyze(rows,locks)
    check(actual["moves_hash"]==MOVES and actual["locks_hash"]==LOCKS,"动作或锁定被改动")
    for k,value in (headline(actual)|actual).items():
        check(k in expected and digest(value)==digest(expected[k]),"结果不符 "+k)
    check(set(expected)-set(actual)-set(headline(actual)) <= {"rejected_tests"}, "未知摘要字段")
    return actual


def negatives(rows,locks,expected):
    tests={
        "漏行":lambda r,l,e:r.pop(),
        "重复":lambda r,l,e:r.__setitem__(1,deepcopy(r[0])),
        "伪造返回":lambda r,l,e:r[1].update(returned=False),
        "未封存":lambda r,l,e:r[2].update(sealed=False),
        "截断动作":lambda r,l,e:r[0]["calls"].pop(),
        "收工后动作":lambda r,l,e:r[0]["calls"].append([]),
        "篡改落点":lambda r,l,e:r[0]["calls"][2].__setitem__(-1,"f6"),
        "隐去拒绝":lambda r,l,e:r[4].update(errors=0),
        "伪造支点":lambda r,l,e:l[1]["4207"].update(D=["f6"]),
        "空靶冒充有靶":lambda r,l,e:l[2]["8059"].update(D=["c1"]),
        "错接对照":lambda r,l,e:r[5].update(calls=deepcopy(r[4]["calls"])),
        "篡改换线":lambda r,l,e:l[4]["1731"].update(switched=l[4]["1731"]["old"]),
        "虚增恢复":lambda r,l,e:e["counts"].update(restored=9),
        "改写结论":lambda r,l,e:e.update(finding="全部恢复"),
        "删去改排前交错":lambda r,l,e:r[30]["calls"].pop(2),
        "摘要重写初排":lambda r,l,e:e["details"][35].update(pick="星浪竹"),
        "改写实访分母":lambda r,l,e:e.update(returned=38),
        "等效调用替换":lambda r,l,e:r[0]["calls"].__setitem__(0,["开"]),
    }
    for name,corrupt in tests.items():
        r,l,e=deepcopy(rows),deepcopy(locks),deepcopy(expected)
        corrupt(r,l,e)
        try:
            verify(r,l,e)
        except ValueError:
            continue
        raise RuntimeError("错误输入未拒绝 "+name)
    return list(tests)


if __name__=="__main__":
    rows,locks=load()
    summary=json.loads((BASE/"summary.json").read_text(encoding="utf-8"))
    computed=verify(rows,locks,summary)
    tests=negatives(rows,locks,summary)
    check(tests==summary["rejected_tests"],"负例清单不符")
    print(computed["tally"])
    print(computed["counts"])
    print("按世系",computed["generations"])
    print("复算通过，拒绝损坏样例",len(tests))
