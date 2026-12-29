"""Equal counts of paths with unequal or equal lengths. Compare all offsets."""
from collections import Counter,defaultdict
from math import comb
from tables import table,launch
from runner import job

KEY="mode n word a cap h"
END="mirror phase wrong mixed unknown"


def run(write=False):
    r=job("pair")
    assert {"B","F","T"}<=r.keys()<=set("BFTHDAWS")
    specs=[
        ("F","load","mode n word uniform live fixed mixed unknown common_unknown"),
        ("B","starts","label "+KEY+" pre period"),
        ("H","cycles",KEY+" pre period y"),

        ("A","tracks",KEY+" different strict loose rank"),
        ("W","witness","label "+KEY+" pre period y v r j result pre2 period2"),
        ("T","motion","label t jobs wait gate stocks x hit ask l r arrivals out loss after"),
        ("S","stress",KEY+" period y mask v r "+END)]
    for tag,name,fields in specs:table(name,fields,r.get(tag,[]),write)
    for mode,kind in [("0","split"),("-1","short"),("1","long")]:
        for suffix,top in [("small",False),("eleven",True)]:
            table(kind+"_"+suffix,KEY+" period r same "+END,
                  (row for row in r["D"] if row[0]==mode and (row[1]=="11")==top),write)
        subset=lambda key:[a for a in r.get(key,[]) if a[0]==mode]
        counts=[0]*6
        for _,n,w,u,*rest in subset("F"):
            assert sum(map(int,rest[:4]))==6*int(n)**2
            for k,num in enumerate([u,*rest]):counts[k]+=int(num)
        a=subset("A")
        assert counts[0]==len(a)==len(subset("H"))
        print("which, wheels, uniform / live fixed mixed unknown common_unknown",mode,len(subset("F")),counts)
        for rank in ("1","2","3"):
            c=[k for k in a if k[-1]==rank]
            print("rank",rank,len(c),len({tuple(i[1:3]) for i in c}),c[:1])
        check=defaultdict(Counter)
        for j in subset("D"):
            p,offset,same,a0,b,c,d,e=map(int,j[6:])
            assert a0+b+c+d+e==p and (not same or c==p)
            check[tuple(j[:6])].update(dict(pairs=1,distinct=1-same,mirror=a0==p,choice=a0+b==p))
        for v,h in zip(a,subset("H")):
            row=check[tuple(v[:6])]
            assert v[:6]==h[:6] and len(h[-1])==row["pairs"]==int(h[-2])
            assert list(map(int,v[6:9]))==[row["distinct"],row["mirror"],row["choice"]]
            assert int(v[9])==(1 if v[6]==v[7] else 2 if v[6]==v[8] else 3)
        report(subset("D"),lambda j:"same" if j[8]=="1" else "different")
    stress=r.get("S",[])
    if stress:
        eligible=[x for x,y in zip(r["A"],r["H"]) if x[0]=="0" and int(y[7])<=16]
        t=min(eligible,key=lambda x:int(x[-1]))
        p=int(stress[0][6])
        assert all(z[:6]==t[:6] and sum(map(int,z[-5:]))==p for z in stress)
        assert len({int(v[8]) for v in stress})==len(stress)==comb(p,stress[0][7].count("1"))
        print("Stress first",stress[0])
        report(stress,lambda u:"same" if u[7]==u[9] else "foreign" if u[10]=="-1" else "rotated")


def report(data,group):
    bins=defaultdict(Counter)
    for v in data:
        row=bins[group(v)]
        a,b,c,d,e=map(int,v[-5:])
        row.update(dict(rows=1,trials=a+b+c+d+e,mirror=a,phase=b,wrong=c,mixed=d,unknown=e,
                        all_strict=b+c+d+e==0,all_loose=c+d+e==0))
    for k,v in bins.items():print(k,dict(v))


if __name__=="__main__":
    launch(run)
