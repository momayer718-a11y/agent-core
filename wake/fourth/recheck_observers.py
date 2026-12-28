"""在临时副本检查三项独立分析能否拒绝坏数据。仅标准库，原始材料只读。"""
from pathlib import Path
import tempfile, subprocess as sp, os, sys, json, shutil

if not __debug__:
    raise RuntimeError("请使用常规 Python 模式")
here = Path(__file__).resolve().parent
def probe(name):
    r=sp.run([sys.executable,'-I','-B',str(Path('wake/fourth')/(name+'.py'))],
       capture_output=True,text=True,cwd=tmp,timeout=160,
       env={'TMPDIR':str(tmp),'PATH':os.environ['PATH'],'HOME':str(tmp),'PYTHONDONTWRITEBYTECODE':'1'})
    return r.returncode,(r.stderr or r.stdout)[-104:].strip()
def check_one(name,p,mode):
    assert not p.is_symlink() and p.resolve().is_relative_to(tmp.resolve())
    old=p.read_bytes()
    if p.suffix=='.jsonl':
        a=list(map(json.loads,old.decode().splitlines()))
        if mode=='omit': a.pop()
        if mode=='repeat': a.append(a[0])
        if mode=='operation': a[0]['calls'][1][1]='Q'
        if mode=='opening': a[36]['start']['wires']['R']='ce'
        if mode=='seal': a[0]['sealed']=False
        if mode=='return': a[0]['returned']=False
        if mode=='errors': a[0]['errors']=9
        if mode=='correct':a[0]['hit']+=1
        if mode=='source': a[0]['parent']+=1
        if mode=='number': a[0]['net']-=1
        if mode=='relabel': a[0]['seed']+=1
        raw=('\n'.join(json.dumps(z) for z in a)+'\n').encode()
    else:
        a=json.loads(old)
        if mode=='counts': a['counts']['all']['match']-=1
        if mode=='cut': a['359']['selected']='N'
        if mode=='alias': a['real'][3]['before']['wires']['T']='f'
        if mode=='earlier': a['valid_paths'][0]['earlier']=[]
        if mode=='first': a['cuts'][0]['first']['old']=True
        raw=json.dumps(a).encode()
    assert raw!=old
    try:
        p.write_bytes(raw)
        res,detail=probe(name)
        if not res: print(name,p.name,mode,'accepted',flush=True)
    finally:p.write_bytes(old)
    return int(bool(res))

with tempfile.TemporaryDirectory(prefix='fourth-check-')as t:
    tmp=Path(t)
    for folder in ("lab09/fourth", "lab10/fourth"):
        base=tmp/'wake'/folder
        base.mkdir(parents=True)
        for file in (here.parent/folder).glob("*.json*"):
            if file.is_file():
                shutil.copyfile(file,base/file.name)
    (tmp/'wake/fourth').mkdir()
    for name in ('return_paths','rush_rule','twins'):
        for suffix in ('.py','.json'):
            shutil.copyfile(here/(name+suffix),tmp/'wake/fourth'/(name+suffix))
    a=tmp/'wake/lab09/fourth';b=tmp/'wake/lab10/fourth';h=tmp/'wake/fourth'
    for name,entries in [
         ('return_paths',[(a/'moves.jsonl',['omit','repeat','operation','seal','return','errors']),
                          (a/'seats.jsonl',['opening','number','repeat','relabel']),
                          (h/'return_paths.json',['alias','earlier'])]),
         ('rush_rule',[(b/'moves.jsonl',['omit','repeat','operation','seal','return','errors']),
                       (b/'lock2.jsonl',['source']),(b/'states.jsonl',['correct']),(h/'rush_rule.json',['counts'])]),
         ('twins',[(a/'moves.jsonl',['omit','repeat','operation','seal','return','errors']),
                   (a/'lock3.json',['cut']),(h/'twins.json',['first'])])]:
        check_ok,why=probe(name)
        assert not check_ok,(name,why)
        from_raw=sum(check_one(name,p,op) for p,ops in entries for op in ops)
        print(name,from_raw,sum(len(ops) for p,ops in entries),flush=True)
        assert from_raw==sum(len(ops) for p,ops in entries)
