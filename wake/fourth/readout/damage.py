"""在短期副本上检验重放。先跑干净版，每次只改一个地方，逐次恢复。"""
from pathlib import Path
import json,shutil,subprocess,sys,tempfile

ROOT=Path(__file__).resolve().parent
STUDY=ROOT.parents[1]/"lab10"/"fourth"


def run():
    with tempfile.TemporaryDirectory() as tmp:
        unit=Path(tmp)/"wake"/"fourth"/"readout"
        lab=unit.parents[1]/"lab10"/"fourth"
        lab.mkdir(parents=True)
        unit.mkdir(parents=True)
        for f in ("model.py","replay.py","sources.json","calibration.json","moves.jsonl","effects.json","summary.json"):
            shutil.copyfile(ROOT/f,unit/f)
        shutil.copyfile(STUDY/"machine.py",lab/"machine.py")
        (lab/"free").mkdir()
        for name in ("openings","states","moves"):
            shutil.copyfile(STUDY/"free"/(name+".jsonl"),lab/"free"/(name+".jsonl"))
        def verify():
            r=subprocess.run([sys.executable,"-B",unit/"replay.py"],cwd=tmp,capture_output=True,text=True)
            return r.returncode==0 and "OK complete" in r.stdout
        if not verify():
            raise ValueError("clean")
        changes=[
            ("source action","sources.json",["cases",0,"move","calls",1,1],"Z"),
            ("source world","sources.json",["cases",0,"world","closed"],""),
            ("extra tool","calibration.json",["openings",1,"world","pos","A"],"d"),
            ("cut choice","calibration.json",["openings",0,"remove"],None),
            ("position key","calibration.json",["openings",0,"forecasts",0,"equal"],-1),
            ("receipt","moves.jsonl",[0,"sealed"],False),("return","moves.jsonl",[1,"returned"],False),
            ("duplicate","moves.jsonl",[2,"slot"],2),("type","moves.jsonl",[0,"slot"],True),
            ("first","moves.jsonl",[0,"calls",1,1],"D"),("overrun","moves.jsonl",[2,"errors"],1),
            ("billing","effects.json",[1,"bill","total"],-1),
            ("classification","effects.json",[1,"observations",0,"code"],"unused"),
            ("hypothesis","summary.json",["tests",0],None),("count","summary.json",["returned"],23),
            ("omit","moves.jsonl",[],None),("extra","moves.jsonl",[],None)]
        for name,file,path,value in changes:
            p=unit/file
            original=p.read_bytes()
            try:
                records=file.endswith("jsonl")
                data=list(map(json.loads,original.splitlines())) if records else json.loads(original)
                if path:
                    a=data
                    for k in path[:-1]:
                        a=a[k]
                    if a[path[-1]]==value and type(a[path[-1]]) is type(value):
                        raise ValueError("unchanged case "+name)
                    a[path[-1]]=value
                elif name=="omit":
                    data.pop()
                else:
                    data.append(data[0])
                if records:
                    p.write_text("".join(json.dumps(v,ensure_ascii=False,separators=(",",":"))+"\n" for v in data))
                else:
                    p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
                if verify():
                    raise ValueError("undetected "+name)
            finally:
                p.write_bytes(original)
        if not verify():
            raise ValueError("restored")
        print("OK",len(changes),"rejected with clean and restored checks")


if __name__=="__main__":
    run()
