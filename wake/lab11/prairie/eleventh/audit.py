"""A second enumeration, using only the inverse model and saved observations."""
from collections import Counter
import json
from pathlib import Path
from inverse import Interior, Rim, NO_EXIT
from crosscheck import label, following, confirm_record

ROOT = Path(__file__).resolve().parent


def data(file):
    return [json.loads(s) for s in (ROOT/file).read_text().splitlines()]


def inspect_board(inner, args, original, records, fourth):
    group,h,w,r,opt = args
    p = Rim(inner,group,r,opt)
    turns = [p.run(x) for x in range(inner.size)]
    n = Counter(total=inner.size)
    judge, free, lengths, chosen = Counter(), Counter(), Counter(), Counter()
    examples, keep = {}, []
    if group in (1,2):
        with_exit = {(v.drain,v.final) for v in turns}
        assert len(with_exit) == inner.size and all(v.drain != NO_EXIT for v in turns)
        n["distinct"] = len(set(v.final for v in turns))
    if group == 1:
        assert n["distinct"] == inner.size and all(v.drain == r for v in turns)
        n["unchanged_hist"] = 1
    if group != 1:
        n["layouts"] = 1
    if group == 2:
        n["lost_values"] = inner.size-n["distinct"]
        n["merging"] = int(n["lost_values"] != 0)

    for x,u in enumerate(turns):
        if u.drain == NO_EXIT:
            name = "loop_after" if u.hits else "loop_before"
            n[name] += 1
            examples.setdefault(name,x)
            continue
        if u.hits != 1:
            n["several" if u.hits else "none"] += 1
            continue
        n["once"] += 1
        c, g = turns[u.final], turns[u.midway]
        a, b = label(u,c), label(u,g)
        k = a+"/"+b
        judge[k] += 1
        examples.setdefault(k,x)
        if group == 2:
            free[label(u,c,False)+"/"+label(u,g,False)] += 1
        if a != "fast":
            lengths["0"] += 1
            continue
        seq, steady = following(turns,u,u.final)
        assert seq
        run = -1 if steady else len(seq)
        lengths[str(run)] += 1
        if run > n["longest"]:
            n["longest"] = run
            examples["longest"] = x
        if group != 3 and c.arrival == 2*w:
            n["floor_fast"] += 1
        if b != "fast":
            if steady:
                keep.append(x)
            n["only"] += 1
            examples.setdefault("only",x)
            if group != 3 and c.arrival == 2*w:
                n["floor_only"] += 1
            if b in {"tie","slow"}:
                n["strict"] += 1
                examples.setdefault("strict",x)
            if group == 3:
                chosen[str(run)] += 1
            config = (*args,x)
            confirm_record(config,p,turns,records.pop(config),fourth)
        if steady:
            assert group != 1
            if group == 2:
                entry = turns[seq[-1]].final
                before = ([x]+seq)[seq.index(entry)]
                assert turns[before].drain != turns[seq[-1]].drain
            one = max(turns[s].hits for s in seq) == 1
            within = max(turns[s].steps for s in seq) <= u.steps
            for tag, include in [("",True), ("only_",b!="fast"),
                                 ("strict_",b in ("tie","slow")), ("tie_",b=="tie")]:
                if include:
                    for suffix, passes in [("",True),("_one",one),
                                           ("_budget",within),("_both",one and within)]:
                        if passes:
                            crit = tag+"forever"+suffix
                            n[crit] += 1
                            examples.setdefault(crit,x)
    assert n == Counter(original["n"]), (args,n,original["n"])
    assert judge == original["pair"] and lengths == original["run"]
    assert examples == original["first"]
    if group == 2:
        assert free == original["any"], (args,free)
        assert keep == original["selected"], (args,keep)
    if group == 3:
        assert chosen == original["chosen"]
    return n


def check_summary(entries, overall, group):
    all_counts, first = Counter(), {}
    longest = 0
    for d in entries:
        n = d["n"]
        all_counts.update({k:v for k,v in n.items() if k!="longest"})
        for tag,value in d["first"].items():
            first.setdefault(tag,d["dims"]+[value])
        if n.get("longest",0) > longest:
            longest = n["longest"]
            first["longest"] = d["dims"]+[d["first"]["longest"]]
    all_counts["longest"] = longest
    assert overall["dims"] == "all"
    assert all_counts == overall["n"] and first == overall["first"]
    for tag in ["pair","run"] + {1:[],2:["any"],3:["chosen"]}[group]:
        merged = Counter()
        for entry in entries:
            merged.update(entry[tag])
        assert merged == overall[tag]


def main():
    records = {}
    for line in (ROOT/"controls.tsv").read_text().splitlines()[1:]:
        values = line.split("\t")
        k = tuple(map(int,values[:6]))
        assert k not in records
        records[k] = values
    fourth = {tuple(a["case"]):a for a in data("renewal.jsonl")[:-1]}
    assert len(fourth)==37 and len(records)==6588
    actual = {}
    for mode,path in enumerate(("single.jsonl","vents.jsonl","join.jsonl"),1):
        rows = data(path)
        check_summary(rows[:-1],rows[-1],mode)
        for row in rows[:-1]:
            args = (mode,*row["dims"])
            if mode == 1:
                args += (-1,)
            assert args not in actual
            actual[args] = row
    configs = 0
    count_segments = 0
    totals = {1:Counter(),2:Counter(),3:Counter()}
    for h in range(2,5):
        for w in range(2,5):
            core = Interior(h,w)
            count_segments += len(core.rim)*core.size
            local = Counter()
            for r in range(h):
                types = [(1,-1)]
                types += [(2,v) for v in range(1,2**h)
                          if (v & 2**r) and v.bit_count()>1]
                types += [(3,j) for j in range(w)]
                for mode,opt in types:
                    args = mode,h,w,r,opt
                    n = inspect_board(core,args,actual.pop(args),records,fourth)
                    configs += 1
                    totals[mode].update(n)
                    local.update(n)
            print(h,w,"origins",local["total"],"single contact",local["once"],
                  "interventions",local["only"],flush=True)
            del core
    assert not actual and not records and not fourth
    print("reverse interior segments",count_segments,"layouts",configs)
    for group,n in totals.items():
        print(group,"origins",n["total"],"single contact",n["once"],
              "interventions",n["only"],"persistent",n["forever"])
    print("All rows and controls matched. Long-term cases matched.")


if __name__ == "__main__":
    main()
