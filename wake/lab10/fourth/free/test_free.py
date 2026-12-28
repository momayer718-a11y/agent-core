"""Reject damaged copies, then restore them. Never edit the study files."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from copy import deepcopy
from starts import HERE,local,opening_table,require
from meter import build


def behavioral():
    starts=opening_table()
    rows=local('moves.jsonl')
    reference=local('states.jsonl')
    cases=('missing','duplicate','seal','return','errors','choice','early cut','lost ship',
           'post-seal','wrong parent','tariff','put on closed table')
    for case in cases:
        log=deepcopy(rows)
        origins=deepcopy(starts)
        if case=='missing':
            log.pop(0)
        elif case=='duplicate':
            log[-1]=log[-2]
        elif case=='seal':
            log[1]['sealed']=False
        elif case=='return':
            log[3]['returned']=False
        elif case=='errors':
            log[7]['errors']=1
        elif case=='choice':
            log[0]['calls'][1][1]='D'
        elif case=='early cut':
            log[2]['calls'].insert(1,['cut','A'])
        elif case=='lost ship':
            log[1]['calls'].pop()
        elif case=='post-seal':
            log[2]['calls'].append(['open'])
        elif case=='wrong parent':
            origins[4]['parent']=1
        elif case=='tariff':
            origins[3]['rates']=[1]*6
        elif case=='put on closed table':
            log[0]['calls'][4][2]='a'
        try:
            require(build(origins,log,48)==reference,'observed state mismatch')
        except ValueError:
            continue
        raise ValueError('accepted semantic change '+case)
    require(build(starts,rows,48)==reference,'clean state')
    return len(cases)


def run(tmp,reason=None):
    result=subprocess.run([sys.executable,'-B','-S','replay.py'],cwd=tmp,env={
        'PATH':'','PYTHONUTF8':'1','PYTHONHASHSEED':'16277'},capture_output=True,text=True)
    if reason is None:
        require(result.returncode==0 and 'complete 48 returned 48 sealed' in result.stdout,
                'isolated clean replay failed')
    else:
        require(result.returncode!=0 and reason in result.stderr,'unrecognized failure '+reason)


def files():
    cases=[
        ('moves.jsonl','drop','modified moves'),
        ('moves.jsonl','duplicate','modified moves'),
        ('moves.jsonl',('"sealed":true','"sealed":false'),'modified moves'),
        ('moves.jsonl',('"rush","A"','"rush","D"'),'modified moves'),
        ('openings.jsonl',('"parent":23','"parent":22'),'modified openings'),
        ('openings.jsonl',('"rates":[1','"rates":[0'),'modified openings'),
        ('openings.jsonl',('"cut":"hij"','"cut":"hik"'),'modified openings'),
        ('PLAN.md','space','modified PLAN'),
        ('sources.txt','drop','modified sources'),
        ('../lock2.jsonl',('"D":"efg"','"D":"def"'),'parent changed'),
        ('../moves.jsonl','duplicate','parent changed'),
        ('../states.jsonl','drop','parent changed'),
        ('states.jsonl',('"total":64','"total":63'),'changed states'),
        ('states.jsonl',('"readings":[[11','"readings":[[7'),'changed states'),
        ('prices.jsonl','erase','FileNotFoundError'),
        ('minima.jsonl','drop','changed minima'),
        ('comparisons.jsonl','duplicate','changed comparisons'),
        ('tests.jsonl','drop','changed tests'),
        ('frozen.jsonl','drop','changed frozen'),
        ('reprice.jsonl','drop','changed reprice'),
        ('breaks.jsonl','drop','support count'),
        ('ambiguity.jsonl','drop','changed ambiguity'),
        ('summary.json',('"returned": 48','"returned": 49'),'changed summary')]
    with TemporaryDirectory() as temp:
        base=Path(temp)
        clone=base/'free'
        clone.mkdir()
        for path in HERE.iterdir():
            if path.is_file() and not path.is_symlink() and path.suffix in ('.py','.md','.txt','.json','.jsonl'):
                (clone/path.name).write_bytes(path.read_bytes())
        for name in ('PLAN.md','moves.jsonl','states.jsonl','lock1.jsonl','lock2.jsonl',
                     'lock3.jsonl','lock4.jsonl','machine.py','lineage.py','incentives.py',
                     'measures.py','probes.py','rebate.py'):
            (base/name).write_bytes((HERE.parent/name).read_bytes())
        run(clone)
        for name,op,reason in cases:
            path=clone/name
            original=path.read_bytes()
            try:
                if op=='erase':
                    path.unlink()
                else:
                    text=original.decode()
                    lines=text.splitlines(keepends=True)
                    if op=='drop':
                        text=''.join(lines[1:])
                    elif op=='duplicate':
                        text=''.join([lines[1]]+lines[1:])
                    elif op=='space':
                        text+=' '
                    else:
                        text=text.replace(*op,1)
                    require(text!=original.decode(),'empty mutation')
                    path.write_bytes(text.encode())
                run(clone,reason)
            finally:
                path.write_bytes(original)
        run(clone)
    return len(cases)


if __name__=='__main__':
    print(behavioral(),'semantic controls without file digests')
    print(files(),'file faults rejected, clean and restored copies passed')
