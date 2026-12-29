"""Offline, read-only checks. Run with no arguments or name one original sweep."""
import sys
sys.dont_write_bytecode = True
if not __debug__:
    raise SystemExit("Assertions must be enabled.")

from collections import Counter, deque
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json
import os

import crossing
import figure
import freight
import independent
import pressure
import shelves
import twins

ORIGINALS = {p.__name__:p for p in (crossing,shelves,pressure,twins)}


def identical(func,filename):
    data = StringIO()
    with redirect_stdout(data):
        func()
    assert data.getvalue().encode("utf-8")==Path(filename).read_bytes(),filename


def aggregate(rows,get):
    total = Counter()
    for row in rows[:-1]:
        total.update(get(row))
    assert dict(total)==get(rows[-1])


def service(tape,goods,p,q,start,end):
    # Keep individual shelf arrivals until they are served or the chute drops.
    empty = deque()
    waiting = deque()
    paired = []
    for t in range(end):
        if tape>>t&1:
            empty.append(t)
        if goods>>t&1:
            waiting.append(t)
        while empty and waiting:
            empty.popleft()
            arrived = waiting.popleft()
            if t>=start:
                paired.append(arrived)
        if len(empty)>p or len(waiting)>q:
            assert t<start
            return t,0
    assert len(set(paired))==len(paired)
    return -1,len(paired)


def first_two():
    short = independent.data("crossing")
    rooms = independent.data("shelves")
    first = Path("crossing.jsonl").read_bytes().splitlines(keepends=True)[:8]
    assert b"".join(first)==Path("partial.jsonl").read_bytes()
    for key in ("controls","comparison"):
        aggregate(short,lambda r:r[key])
    for mode in ("carry","follow","quiet"):
        for name in ("n","fall","receipts"):
            aggregate(short,lambda r:r[mode][name])
    for f in rooms[-1]["book"]:
        for column in (0,2,3):
            aggregate(rooms,lambda r:r["book"][f][column])
    for ri,r in enumerate(rooms[:-1]):
        n = r["size"]
        if n<=8:
            assert crossing.measure(n)==short[ri] and shelves.measure(n)==r
        for key,(_,example,_,_) in r["book"].items():
            mode,p,q = key[:-2],int(key[-2]),int(key[-1])
            for item in set(map(tuple,example.values())):
                size,m,u,v,k,fa,fb,da,db = item
                assert size==n and k==shelves.extent(n,m)
                a = freight.traffic(n,m,freight.JOBS[mode])
                b = freight.traffic(n,m,freight.JOBS["away"])
                sig = freight.observe(n,u,v,a,b,b)
                actual = [service(sig.hooks,y,p,q,sig.read,sig.stop) for y in sig.ports]
                assert actual==[(fa,da),(fb,db)]
    counts = rooms[-1]["book"]
    test = rooms[-1]["test"]
    assert (test["pairs"],test["wait"],test["four"],test["at_u"])==(353202,97723,3669,211)
    assert counts["carry10"][0]["correct"]==97723
    assert counts["carry10"][0]["early"]==211
    assert counts["carry01"][0]["replay"]==3669
    assert counts["carry00"][0]["neither"]==3669
    assert counts["carry11"][0]["both"]==353202
    assert counts["follow10"][0].get("early",0)==0
    print("1-2  All short-case tables, first eight rows and literal shelf service OK",flush=True)


def last_two():
    raw,duals = independent.data("pressure"),independent.data("twins")
    for field in ("counts","timing","goods","space","groups","changes","outcomes","errors"):
        aggregate(raw,lambda r:r[field])
    for key in ("spare","full"):
        aggregate(duals,lambda r:r["counts"][key])
    for r,s in zip(raw[:-1],duals[:-1]):
        n,w = r["n"],r["w"]
        if n<=8:
            assert pressure.measure(n,w)=={k:v for k,v in r.items() if k not in ("n","w")}
            assert twins.coverage(n,w)==s
        for record in set(map(tuple,r["first"].values())):
            if len(record)==7:
                size,width,m,u,v,high,stop = record
                j,tau = v-u,v-u
                row = [(stop,0)]
            else:
                size,width,m,u,v,j,tau,high,lo,hi,fa,fb,da,db = record
                row = [(fa,da),(fb,db)]
            assert (n,w)==(size,width)
            free,a,b = twins.track(n,m,w,j,tau)
            sig = freight.observe(n,u,v,a,b,free)
            assert [service(sig.hooks,y,1,0,sig.read,sig.stop)
                    for y in sig.ports][:len(row)]==row
            assert pressure.chute(sig.hooks,sig.ports[0],sig.stable,sig.read,sig.stop).high==high
            if len(row)==2:
                stats = pressure.chute(sig.hooks,sig.ports[1],sig.stable,sig.read,sig.stop)
                assert (stats.low,stats.high)==(lo,hi)
        for pair in s["matches"]:
            twins.example(n,w,pair)
    groups = Counter()
    for key,weight in raw[-1]["groups"].items():
        hit,kind,span,hook,car,before,after = key.split("/")
        if hit=="11" and span=="apart":
            groups["all"] += weight
            groups[after] += weight
            groups["opposite_inputs"] += weight*(car=="0")
            if after=="replay":
                groups["exact"] += weight*(hook=="1")
                groups["inexact_offset"] += weight*(hook=="0" and kind=="offset")
    assert groups==dict(all=1011536,correct=618964,both=378195,neither=11443,
                        replay=2934,opposite_inputs=871397,exact=1872,inexact_offset=1057)
    assert raw[-1]["counts"]["replay"]==5016
    assert duals[-1]["family"]==3 and duals[-1]["failures"]==0
    assert duals[-1]["counts"]["full"]["pairs"]==6
    for item in ("first","first_long"):
        r = duals[-1][item]
        assert twins.example(r["n"],r["w"],r["match"])==r
    print("3-4  All joint tables, overflow and reversal examples OK",flush=True)


def main():
    os.chdir(Path(__file__).resolve().parent)
    if len(sys.argv)>1:
        if len(sys.argv)!=2 or sys.argv[1] not in ORIGINALS:
            raise SystemExit("Optional sweep name: crossing, shelves, pressure or twins")
        name = sys.argv[1]
        identical(ORIGINALS[name].main,name+".jsonl")
        print(name,"complete original sweep identical")
    else:
        first_two()
        last_two()
        identical(figure.main,"readout.svg")
        print("Figure regenerated. Starting independent audit of all sizes.",flush=True)
        identical(independent.main,"audit.jsonl")
        print("353202 short cases, 3248060 double crossings, 871397 eligible, 6 pairs OK")
    print("OK")


if __name__=="__main__":
    main()
