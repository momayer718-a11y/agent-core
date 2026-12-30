"""Rebuild the fourth stage's public tables from a read-only directory."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integrity():
    entries = (ROOT/"SHA256.txt").read_text(encoding="ascii").splitlines()
    listed = []
    for line in entries:
        h,name = line.split("  ",1)
        p = ROOT/name
        require(p.name==name and p.is_file() and not p.is_symlink(),"missing "+name)
        data = p.read_bytes()
        require(sha256(data).hexdigest()==h and len(data)<4000000,"changed "+name)
        listed.append(name)
        if name.endswith(".md"):
            for link in re.findall(r"\]\(([^)]+)\)",data.decode("utf-8")):
                require(Path(link).name==link and (ROOT/link).is_file(),"broken link "+link)
    names = {p.name for p in ROOT.iterdir() if p.is_file() and p.name!="SHA256.txt"}
    require(listed==sorted(names),"inventory differs")
    return names


def fresh():
    question = [{"t1":1,"t2":2},{"r":["A",2],"s":["B",3]},{"B":[0,1],"A":[0,1]},{}]
    expected = [{"A":{"t1":None,"t2":None},"B":{"t1":None,"t2":None}},
                {"A":{"t1":"r","t2":None},"B":None},
                {"A":None,"B":None},{"A":{"t1":"r","t2":"v"},"B":None}]
    code = ("import sys,json,runpy\n"
            "stable=runpy.run_path(sys.argv[1])['stable']\n"
            "print(json.dumps(stable(*json.load(sys.stdin))))")
    for n,through in enumerate(({},{"A":2,"B":3},{"A":3,"B":3},{"A":3,"B":3})):
        question[3] = through
        if n==3:
            question[1]["v"] = ["A",3]
        cmd = [sys.executable,"-I","-B","-c",code,str(ROOT/"commonline.py")]
        out = subprocess.check_output(cmd,input=json.dumps(question),text=True)
        require(json.loads(out)==expected[n],"new process readback")


def selection_check():
    # Post hoc implication of swapping the two idle contacts. For fixed
    # delivery a decision needs an idle disagreement before its first cut.
    total = 0
    for mode in ("direct","alternate","reverse"):
        with (ROOT/("mix_mixed_"+mode+"12.csv")).open(encoding="utf-8") as first, \
             (ROOT/("mix_cross_"+mode+"12.csv")).open(encoding="utf-8") as second:
            for x,y in zip(csv.DictReader(first),csv.DictReader(second),strict=True):
                require(all(x[k]==y[k] for k in ("word","rule","swap")),"unpaired controls")
                if x["rule"] not in ("A","B"):
                    continue
                for a,b in ((x,y),(y,x)):
                    if a["at_T"][1] not in ("3","5"):
                        continue
                    cut = int(a["T"])
                    decided = int(a["first_choices"][1],16)
                    other = int(b["T"])
                    require(0<other<decided<=cut,"first error on exchanged wiring")
                    require(a["word"][other-1]=="0","expected an idle deviation")
                    total += 1
    require(total==2720,"paired fixed-line total")
    print("Earlier error on the exchanged wiring",total,flush=True)


def highlights():
    def select(name,**filters):
        with (ROOT/(name+".csv")).open(encoding="utf-8") as stream:
            return [row for row in csv.DictReader(stream)
                    if all(row[k]==v for k,v in filters.items())]

    def totals(table,fields):
        return [sum(int(row[k]) for row in table) for k in fields.split()]

    overall = select("audited")
    require(totals(overall,"runs ticks observations renamed_pairs twin_pairs")==
            [770048,9142272,9912320,385024,81920],"coverage")
    graph = select("reach")
    lengths = [int(x["length"]) for x in graph]
    require(len(graph)==192 and totals(graph,"states")==[161624] and lengths.count(0)==67
            and sum(n>12 for n in lengths)==28 and len(select("witnesses"))==125,"closure")
    mixed = select("mix_scores12",family="mixed",condition="direct",policy="partial")
    require(totals(mixed,"first_runs correct wrong cost left")==[29954,4476,0,87704,52464],
            "joint mechanism")
    require(totals([x for x in mixed if x["rule"]=="B"],"first_runs correct lead_positive")
            ==[7022,2520,1452],"fixed B")
    pairs = select("matched",before="tank",after="mix_mixed",rule="B")
    require(totals(pairs,"same_T new_only same_Y same_Y_new_only")==[6854,2416,1502,644],
            "identical workload and external trace")
    missed = select("local_effects",family="mixed",condition="direct",rule="or",request="0")
    require(totals(missed,"correct stopped passed")==[1242,0,1242],"missed first errors")
    for family,answered in (("tank",2606),("tail",216)):
        base = select("compare12",family=family,condition="direct",policy="partial")
        twin = select("compare12",family=family,condition="shadow",policy="partial")
        require(totals(base,"correct wrong")==[answered,0] and
                totals(twin,"correct wrong")==[0,answered],"hidden copy")


def main():
    inventory = integrity()
    import allocations
    import audit
    import check_graphs
    import dispatch
    import joint
    import local_effects
    import matched
    import mixed
    import paired
    import reach
    import reconcile
    import test_commonline
    import transfer
    import witnesses
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_commonline)
    tests = unittest.TextTestRunner(verbosity=1).run(suite)
    require(tests.wasSuccessful() and tests.testsRun==21,"module tests")
    fresh()
    checked = set()

    def match(name,text):
        require(name not in checked,"duplicate "+name)
        require((ROOT/name).read_bytes()==text.encode("utf-8"),"replay differs "+name)
        checked.add(name)

    def replay(module):
        tables = module.records()
        for name,text in tables.items():
            match(name,text)
        print("Regenerated",module.__name__,len(tables),flush=True)

    match("allocations.csv",allocations.records())
    print("Checked allocations and fresh readers",flush=True)
    replay(dispatch)
    match("reconciled.csv",reconcile.records())
    replay(transfer)
    match("paired.csv",paired.records())
    replay(mixed)
    match("reach.csv",reach.records())
    match("joint.csv",joint.records())
    match("local_effects.csv",local_effects.records())
    match("matched.csv",matched.records())
    match("witnesses.csv",witnesses.records())
    print("Independent graph closures",check_graphs.records(),flush=True)
    match("audited.csv",audit.records())
    require(checked=={n for n in inventory if n.endswith(".csv")},"unverified evidence")
    highlights()
    selection_check()
    require(integrity()==inventory,"changed during replay")
    print("PASS",len(inventory)+1,"files",len(checked),"tables")


if __name__=="__main__":
    main()
