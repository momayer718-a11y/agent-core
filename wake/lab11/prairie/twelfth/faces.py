"""Screen all exposure patterns. The panel only receives branch arrival times."""
from collections import Counter
import json
from panel import (Panel, layouts, waves, split, digits, MODES, ZERO, FULL,
                   outcomes, link_string, reference)
from baseline import save


REST = split(ZERO,ZERO+ZERO)


def signature(frames):
    """Observer-only comparison of timing histories up to each working pulse."""
    possible = FULL
    for frame in frames:
        possible = tuple(row & sum(1<<j for j,y in enumerate(frame.y)
                                   if x[0]-1 == y[0]-3)
                         for row,x in zip(possible,frame.x,strict=True))
        yield possible


def catalog(mode):
    collection = []
    for a,b in layouts():
        frames,rotors = waves(a,b,mode)
        assert all(f==REST for f in frames[:14])
        phase = tuple(m.state() for m in rotors)
        repeat = 0
        while True:
            for m in rotors:
                assert m.move() == ZERO
            repeat += 1
            if tuple(m.state() for m in rotors) == phase:
                break
        decisive = reference(a,b)
        observed = reference(a,b,mode=mode)
        signs = list(signature(frames+[REST]))[13:]
        collection.append((digits(a),digits(b),frames,repeat,decisive,observed,signs))
    return collection


class Experiment:
    def __init__(self,mask):
        self.panel = Panel(exposed=mask)
        self.memory = {}
        self.probes = {}

    def tick(self,v,packet):
        if (v,packet) not in self.memory:
            new = self.panel.tick(v,packet)
            self.memory[v,packet] = (new,self.panel.open_lines(new))
        return self.memory[v,packet]

    def follow(self,frames,period):
        v = self.panel.initial
        before = []
        for packet in frames:
            v,lines = self.tick(v,packet)
            before.append(lines)
        seen = {}
        tail = []
        while (v,len(tail)%period) not in seen:
            seen[v,len(tail)%period] = len(tail)
            v,lines = self.tick(v,REST)
            if not tail:
                if v not in self.probes:
                    self.probes[v] = self.panel.trace_back(v,REST)
                assert self.probes[v] == lines
            tail.append(lines)
        mu = seen[v,len(tail)%period]
        return before[13:]+[tail[0]],tail,mu


def apply(mask,mode,collection,emit=False):
    lab = Experiment(mask)
    no_motion = lab.tick(lab.panel.initial,REST)[1] == FULL
    n,confusion,periods,first = Counter(),Counter(),Counter(),Counter()
    times = [Counter() for _ in range(10)]
    examples = {}
    for a,b,frames,period,truth,observed,signs in collection:
        log,after,mu = lab.follow(frames,period)
        n["boards"] += 1
        n["affected_rows"] += sum(int(t!=0) for t in observed)
        n["pre_full"] += int(log[0] == FULL)
        n["all_signs"] += int(log == signs)
        n["next_exact"] += int(log[-1] == truth)
        n["forever"] += int(all(l == truth for l in after))
        n["constant"] += int(all(l == after[0] for l in after))
        n["exact_rows_forever"] += sum(
            all(l[i]==truth[i] for l in after) for i in range(4))
        periods[str(mu)+"/"+str(len(after)-mu)] += 1
        earliest = next((i for i,l in enumerate(log) if l==truth),-1)
        first[str(earliest)] += 1
        for k,lines in enumerate(log):
            d,m,e,r = outcomes(lines,truth)
            times[k].update(missed=d,foreign_row=m,outsider=e,rows=r,exact=int(r==4))
        code = ",".join(map(str,outcomes(log[-1],truth)))
        confusion[code] += 1
        examples.setdefault(code,[a,b,link_string(log[-1])])
        if emit:
            print(mode,a,b,link_string(truth),link_string(observed),*map(link_string,log),
                  earliest,mu,len(after)-mu,code,sep="\t")
    return dict(mask=mask,mode=mode,quiet=no_motion,n=n,first=first,step=times,
                next=confusion,periods=periods,example=examples)


def top(rows):
    return min((d for d in rows if d["quiet"]),
               key=lambda d:(-d["n"]["forever"],-d["mask"].bit_count(),d["mask"]))["mask"]


def main():
    collection = catalog("both")
    rows = []
    for mask in range(16):
        row = apply(mask,"both",collection)
        save(row)
        rows.append(row)
    winner = top(rows)
    save(dict(selected=winner))
    for mode in MODES[1:]:
        save(apply(winner,mode,catalog(mode)))


def detail():
    from pathlib import Path
    panel = [json.loads(l) for l in Path(__file__).with_name("faces.jsonl").read_text().splitlines()]
    mask = top(panel[:16])
    assert mask == panel[16]["selected"]
    print("mode","main","peer","truth","observed","pre",*range(1,9),"next",
          "first","transient","period","errors",sep="\t")
    for mode in MODES:
        row = apply(mask,mode,catalog(mode),True)
        assert row == next(v for v in panel if v.get("mask")==mask and v["mode"]==mode)


if __name__ == "__main__":
    main()
