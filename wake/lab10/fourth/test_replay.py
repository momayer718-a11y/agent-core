"""Run destructive tests only against disposable copies of public synthetic data."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def run(folder,case,expected=None):
    result=subprocess.run([sys.executable,'-S','-B','replay.py'],cwd=folder,
                          env={'PATH':'','PYTHONUTF8':'1','PYTHONHASHSEED':'117'},
                          text=True,capture_output=True)
    if expected is None:
        if result.returncode!=0 or 'complete 52 returned 52 sealed' not in result.stdout:
            raise ValueError('clean replay failed: '+case)
    elif result.returncode==0 or expected not in result.stderr:
        raise ValueError('unexpected failure mode: '+case)
    print('ok',case)


def mutate(folder,case,name,change,expected):
    p=folder/name
    initial=p.read_bytes()
    try:
        if change is None:
            p.unlink()
        else:
            lines=initial.decode('utf-8').splitlines(keepends=True)
            altered=''.join(change(lines)).encode('utf-8')
            if initial==altered:
                raise ValueError('mutation skipped')
            p.write_bytes(altered)
        run(folder,case,expected)
    finally:
        p.write_bytes(initial)


def replace(line,old,new):
    def update(lines):
        lines[line]=lines[line].replace(old,new,1)
        return lines
    return update


def main():
    src=Path(__file__).resolve().parent
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for p in src.iterdir():
            if p.is_file() and not p.is_symlink() and p.suffix in {'.py','.json','.jsonl','.md'}:
                (folder/p.name).write_bytes(p.read_bytes())
        run(folder,'before')
        cases=[
            ('missing','moves.jsonl',lambda t:t[:4]+t[5:],'missing rows'),
            ('duplicate','moves.jsonl',lambda t:t[:-1]+[t[-2]],'sequence'),
            ('legal choice','moves.jsonl',replace(0,'"rush","A"','"rush","D"'),'changed consequences'),
            ('equivalent bytes changed','moves.jsonl',lambda t:[' ']+t,'source changed moves'),
            ('change refusal','moves.jsonl',replace(41,'BＫ','BK'),'revoked'),
            ('lock','lock3.jsonl',replace(0,'"hij"','"hik"'),'changed lock3'),
            ('fee','states.jsonl',replace(38,'"total":101','"total":21'),'changed consequences'),
            ('missing cost table','incentives.jsonl',None,'FileNotFoundError'),
            ('summary','summary.json',replace(3,'"returned": 52','"returned": 51'),'changed summary'),
            ('reconstruction','cycles.jsonl',replace(0,'"rebuilt":true','"rebuilt":false'),'changed cycles'),
            ('plan','PLAN.md',lambda t:t+['x'],'source changed PLAN')]
        for case in cases:
            mutate(folder,*case)
        run(folder,'restored')


if __name__=='__main__':
    main()
