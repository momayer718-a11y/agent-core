"""复制到临时文件夹，正例与逐件损坏均在副本执行。"""
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile
import subprocess
import sys
import json

HERE = Path(__file__).resolve().parent


def cases():
    yield "moves.jsonl","omit",lambda r:r.pop(12)
    yield "moves.jsonl","duplicate",lambda r:r.insert(3,r[3])
    yield "moves.jsonl","slot",lambda r:r[4].update(slot=3)
    yield "moves.jsonl","order",lambda r:r.reverse()
    yield "moves.jsonl","return",lambda r:r[3].update(returned=False)
    yield "moves.jsonl","seal",lambda r:r[4].update(sealed=False)
    yield "moves.jsonl","extra",lambda r:r[5].update(extra=0)
    yield "moves.jsonl","errors",lambda r:r[6].update(errors=1)
    yield "moves.jsonl","choice",lambda r:r[0]["calls"][1].__setitem__(1,"竹")
    yield "moves.jsonl","press",lambda r:r[1]["calls"][4].__setitem__(2,"a3")
    yield "moves.jsonl","after",lambda r:r[0]["calls"].append(["开"])
    yield "moves.jsonl","foreign",lambda r:r[2]["calls"].append(["额外"])
    yield "calibration.json","arm",lambda d:d["order"][1].update(arm="M")
    yield "source/lock1.json","origin",lambda d:d["1731"].update(D=[])
    yield "source/moves.jsonl","source",lambda r:r.pop()
    yield "effects.json","effect",lambda d:d[0].update(code="X")
    yield "summary.json","claim",lambda d:d.update(tests=[True,True])
    yield "alternatives.json","alternate",lambda d:d["cases"]["2"]["four"].update(R=0)


def run():
    with TemporaryDirectory() as directory:
        root=Path(directory)
        for prefix in [Path("."),Path("source")]:
            (root/prefix).mkdir(exist_ok=True)
            for f in (HERE/prefix).iterdir():
                if f.is_file() and f.suffix in (".py",".json",".jsonl"):
                    copyfile(f,root/prefix/f.name)
        def probe(program, expect):
            r=subprocess.run([sys.executable,"-I","-B",str(root/program)],cwd=root,
                             capture_output=True,text=True,timeout=60)
            if (r.returncode==0)!=expect:
                raise ValueError((program,r.stdout[-160:],r.stderr[-160:]))
        for script in ["replay.py","alternatives.py"]:
            probe(script,True)
        labels=[]
        for name, tag, change in cases():
            f=root/name
            old=f.read_bytes()
            array=name.endswith(".jsonl")
            v=list(map(json.loads,old.splitlines())) if array else json.loads(old)
            change(v)
            if array:
                content="".join(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n" for row in v)
            else:
                content=json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
            f.write_text(content,encoding="utf8")
            if old==f.read_bytes():
                raise ValueError(tag)
            probe("alternatives.py" if tag=="alternate" else "replay.py",False)
            f.write_bytes(old)
            labels.append(tag)
        print("OK",len(labels),"rejected:",*labels)


if __name__=="__main__":
    run()
