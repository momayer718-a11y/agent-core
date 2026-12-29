"""Full collision records for the selected example and its matched challenges."""
import json
from pathlib import Path
from join import Joined
from board import LOST, KEPT


def dump(board, x, tag):
    log = []
    t = board.flight(x, log=log)
    print(tag, x, *t)
    width = board.h * board.w
    for k,e in enumerate(log,1):
        print(k, e.cell, "WNES"[e.inlet]+"WNES"[e.outlet],
              format(e.state, "0"+str(width)+"b"), e.east, e.drain)
    return t


def main():
    print("sample initial first hole touches cut end drain total")
    print("step cell ports bits_after east drain")
    shape = 2,3,1,1
    p = Joined(*shape)
    for x in (4,1,5,0):
        t = dump(p,x,"six")
        assert (t.time,t.end) == {4:(14,1), 1:(10,1), 5:(8,0), 0:(22,0)}[x]
        for s,title in ((LOST,"gap"),(KEPT,"isolated")):
            a = dump(Joined(*shape,s), x, title)
            assert a.end == t.cut and a.length == t.time
    dump(Joined(*shape,[1,0]), 4, "six_swap")
    with Path(__file__).with_name("renewal.jsonl").open() as f:
        for row in map(json.loads,f):
            if "case" not in row:
                break
            _,h,w,r,c,x = row["case"]
            if row["renew"]:
                print("renewal", h,w,r,c,x, "merge", *row["merge"])
            if not row["strict"]:
                continue
            for name,(steps,fate,same,probe) in row["ports"].items():
                if fate != "exit" or same:
                    continue
                assert name.endswith("E")
                board = Joined(h,w,r,c)
                print("matched",h,w,r,c,x,name,steps)
                u = dump(board,x,"natural")
                v = dump(board,u.end,"maintained")
                assert v.end == u.end
                k = int(name[:-1])//w
                wires = list(range(h))
                wires[k],wires[u.hole] = u.hole,k
                trial = dump(Joined(h,w,r,c,wires),x,"swap")
                assert trial.length == u.length and trial.touches == u.touches == 1
                assert trial.end == probe[0] and trial.cut == u.cut
                a = dump(board, trial.end, "after_swap")
                b = dump(board, a.end, "one_more")
                assert a.time < u.time and a.hole == u.hole
                assert b.time >= u.time or b.hole != u.hole


if __name__ == "__main__":
    main()
