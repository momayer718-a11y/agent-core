"""Rebuild the fifth stage's public tables from a read-only directory."""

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
    """Read independent JSON cases, including an affected third party."""
    cmd = [sys.executable,"-I","-B","-c",
           "import sys,json,runpy\n"
           "f=runpy.run_path(sys.argv[1])['judge']\n"
           "print(json.dumps(f(*json.load(sys.stdin))))",str(ROOT/"bothgain.py")]
    old = {name:dict(total=10,worst=4,late=2) for name in "ABC"}
    new = {name:dict(total=9,worst=4,late=2) for name in "ABC"}
    for t,w,expected in ((9,4,(True,3,[])),(10,4,(False,2,[])),(12,3,(False,0,["C"])),
                         (9,5,(False,3,["C"]))):
        new["C"].update(total=t,worst=w)
        data = subprocess.check_output(cmd,input=json.dumps([old,new]),text=True)
        result = json.loads(data)
        require((result["joint"],result["net"],result["harmed"])==expected,"fresh reader")


def cases():
    import explain
    result = explain.render(*explain.DEMO)
    for phrase in ("A  (51, 5, 12) → (48, 5, 10)","B  (33, 4, 3) → (32, 4, 2)",
                   "C  (42, 4, 6) → (39, 4, 7)","净省 7"):
        require(phrase in result,"fixed third example")
    for panel in explain.PANELS:
        z = "000" if panel.endswith("_dev") else "0001"
        for route in ("AB","AC","ABC"):
            for arm in ("local","reset","fixed","donor"):
                explain.render(panel,route,2,z,z,z,"ABC",arm)
        explain.render(panel,"AC",0,z,z,z,"ACB","toggle")
        for subset in ("A","B","C","AB","AC","BC"):
            explain.render(panel,"ABC",2,z,z,z,"CAB",subset)


def headlines():
    def get(name,fields,**where):
        with (ROOT/(name+".csv")).open(encoding="utf-8") as f:
            found = [r for r in csv.DictReader(f) if all(r[k]==s for k,s in where.items())]
        require(len(found)==1,name)
        return tuple(int(found[0][k]) for k in fields.split())

    for name,ac,reset,abc,outsider in (
            ("one_new",(1492,7864,704,-14614),1728,(50,10314,18,17054),(186,18,2,10)),
            ("two_new",(4655,4857,2873,35464),6912,(460,9864,340,83410),(430,0,0,32))):
        cols = "joint any_harm joint_no_slower net"
        require(get(name+"_totals",cols,cost="2",route="AC",arm="local")==ac,"switch")
        require(get(name+"_totals","joint",cost="2",route="AC",arm="reset")== (reset,),"reset")
        require(get(name+"_totals",cols,cost="2",route="ABC",arm="local")==abc,"addition")
        fields = "all_ab_loss ab_loss_with_c_fixed both_losses only_all"
        require(get(name+"_incidence",fields,cost="2")==outsider,"incidence")
    require(get("two_new_history","closed cut cyclic_turn",cost="2",route="AB")==
            (10080,288,0),"censored incumbents")
    require(get("two_new_history","closed cut cyclic_turn",cost="2",route="AC")==
            (10205,163,0),"censored arrivals")


def main():
    inventory = integrity()
    import audit
    import grid
    import proof
    import test_bothgain
    import transfer
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_bothgain)
    tests = unittest.TextTestRunner(verbosity=1).run(suite)
    require(tests.wasSuccessful() and tests.testsRun==21,"module tests")
    fresh()
    checked = set()

    def match(name,text):
        require(name not in checked,"duplicate "+name)
        require((ROOT/name).read_bytes()==text.encode("utf-8"),"replay differs "+name)
        checked.add(name)

    match("grid.csv",grid.records())
    cases()
    print("Verified 124659 small comparisons and isolated readers",flush=True)
    for part in ("dev","new"):
        for version in ("one","two"):
            for name,text in transfer.records(version,part).items():
                match(name,text)
            print("Regenerated",version,part,flush=True)
    match("audited.csv",audit.records())
    for name,text in proof.records().items():
        match(name,text)
    headlines()
    require(checked=={n for n in inventory if n.endswith(".csv")},"unverified evidence")
    require(integrity()==inventory,"changed during replay")
    print("PASS",len(inventory)+1,"files",len(checked),"tables")


if __name__=="__main__":
    main()
