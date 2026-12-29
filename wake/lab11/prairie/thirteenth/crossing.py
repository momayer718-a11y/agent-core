"""Preregistered partition, controls and exact latching times."""
from collections import Counter
import json
from freight import JOBS, traffic, loads, sites, check_cargo, observe, exchange
from freight import short_rail, category


def emit(row):
    print(json.dumps(row,sort_keys=True,separators=(",",":")),flush=True)


def reset():
    return dict(n=Counter(),example={},fall=Counter(),receipts=Counter())


def result(book,key,out,waited):
    n,m,u,v = key
    count = book["n"]
    a,b = out.fall
    assert out.delivered == tuple(0 if k>=0 else m.bit_count() for k in (a,b))
    name = category((a,b))
    order = ("no_loss" if a==b==-1 else "same" if a==b else
             "true_first" if a>=0 and (b<0 or a<b) else "copy_first")
    labels = ["all",name,order]
    if waited:
        labels += ["wait","wait_"+name]
    if a>=0:
        labels.append("true_lost")
    if b<0:
        labels.append("copy_kept")
    if name=="correct":
        labels.append("early" if b<v else "later")
    if a>=0 and a<v:
        labels.append("early_true_loss")
    if b>=0 and b<v:
        labels.append("early_copy_loss")
    if order=="true_first":
        labels.append("ever_copy_only")
    for label in labels:
        count[label] += 1
        book["example"].setdefault(label,[*key,a,b,*out.delivered])
    book["fall"][f"{a}/{b}"] += 1
    book["receipts"]["%d/%d"%out.delivered] += 1


def measure(n):
    controls = Counter()
    active,release,quiet = reset(),reset(),reset()
    cross = Counter()
    for mask in loads(n):
        cases = {name:traffic(n,mask,j) for name,j in JOBS.items()}
        free = cases["away"]
        main = cases["carry"]
        slip = cases["follow"]
        for name,lane in cases.items():
            controls[name+f"_{lane.delivery}_{lane.held}_{lane.waited}"] += 1
            alike = main if name=="blocked" else free
            if name not in ("carry","follow"):
                assert lane[:4] == alike[:4]
        assert slip[4:] == main[4:] and slip.departures[0] == main.departures[0]
        assert main.waited == mask&1
        tag_b = check_cargo(n,mask,free,1)
        for lane in (main,slip,free):
            tag_a = check_cargo(n,mask,lane,0)
            assert not tag_b[0] & tag_a[0]
        for u,v in sites(n):
            key = n,mask,u,v
            same = observe(n,u,v,free,free,free)
            current = observe(n,u,v,main,free,free)
            other = observe(n,u,v,slip,free,free)
            for name in ("empty","bypass","blocked"):
                sig = observe(n,u,v,cases[name],free,free)
                assert sig == (current if name=="blocked" else same)
            baseline = exchange(short_rail,same)
            primary = exchange(short_rail,current)
            moving = exchange(short_rail,other)
            assert baseline.fall == (-1,-1)
            result(active,key,primary,main.waited)
            result(release,key,moving,main.waited)
            result(quiet,key,baseline,0)
            cross[category(primary.fall)+"/"+category(moving.fall)] += 1
    return dict(size=n,carry=active,follow=release,quiet=quiet,
                controls=controls,comparison=cross)


def main():
    stats = {k:reset() for k in ("carry","follow","quiet")}
    extra = dict(controls=Counter(),comparison=Counter())
    for n in range(6,17):
        row = measure(n)
        emit(row)
        for key,item in stats.items():
            for field in ("n","fall","receipts"):
                item[field].update(row[key][field])
            for k,value in row[key]["example"].items():
                item["example"].setdefault(k,value)
        for key in extra:
            extra[key].update(row[key])
    emit(dict(size="all",**stats,**extra))


if __name__ == "__main__":
    main()
