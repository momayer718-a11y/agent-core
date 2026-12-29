"""A second, already working press on the other arm."""
from collections import Counter, defaultdict
from pathlib import Path
import subprocess
import tempfile
from tables import ROOT, read, table, launch

KEY="n word d cap h"


def calc(name, entries):
    data=chr(10).join(" ".join(map(str,entry)) for entry in entries)+chr(10)
    out=defaultdict(list)
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"driver"
        subprocess.run(["c++","-std=c++17","-O3","-Wall","-Wextra",str(ROOT/(name+".cpp")),
                        "-o",str(exe)],check=True)
        answer=subprocess.check_output([str(exe)],cwd=tmp,text=True,input=data)
    for line in answer.splitlines():
        tag,*v=line.split()
        out[tag].append(v)
    return out


def run(write=False):
    cases=[list(r.values())[:5] for r in read("shapes") if r["strict_f"]==r["n"]]
    assert len(cases)==806
    result=calc("twin",cases)
    assert set(result)=={"A","O","U","E"}
    table("presses",KEY+" pre period different all aligned pass_aligned same",result["A"],write)
    table("offsets",KEY+" period r same mirror phase wrong mixed unknown latest",result["O"],write)
    table("twins","kind "+KEY+" pre period r j result pre2 period2",result["E"],write)
    table("twopath","kind t jobs wait left right gate x hit near real other in_l in_r "
          "out_l out_r spill_l spill_r after",result["U"],write)
    arms=result["A"]
    assert [r[:5] for r in arms]==cases
    by={k:[0]*7 for k in ("same","different","aligned")}
    for item in result["O"]:
        n,w,d,c,h,p,r,same,*counts=map(int,item)
        assert sum(counts[:5])==p
        for name in (["same"] if same else ["different"]+(["aligned"] if not r%n else [])):
            a=by[name]
            for j,x in enumerate([1,p,*counts[:5]]):a[j]+=x
    print("Machine counts and phases, mirror, phase, wrong, mixed, unknown", by)
    for col in (7,9):
        rows=[a for a in arms if int(a[col])>0]
        winners=[a for a in rows if a[col]==a[col+1]]
        print("With tests, all pass, different wheels, first",len(rows),len(winners),
              len({tuple(a[:2]) for a in winners}),winners[:2])
    print("Witnesses",result["E"])


if __name__=="__main__":
    launch(run)
