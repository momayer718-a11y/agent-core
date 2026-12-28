"""Verify every visit, historic index and the immutability of the entry and plan."""
from pathlib import Path
import re
import subprocess
import sys
from . import pages, world as w
from .surface import require

BASE=Path(__file__).resolve().parents[5]
PREFIX=w.HERE.relative_to(BASE).as_posix()+'/'
PRIOR='9f2b4bbdd4b80b1ce3a2497d4db1e5611907449f'
FROZEN='02f653ce7e78d5deb33143c931659ff9122ffa96'
PREDICT='0032ba52d7ae34a75959533e3c678fc4ed14ee36'
FIXED={'origins.py','origins.json','__init__.py','PLAN.md','orders.json','check.py','surface.py',
       'world.py','audit.py','pages.py','station.py','test_dormant.py','verify.py','metrics.py',
       'recovery.py'}
PREDICTIONS={'baselines.py','baselines.json','BASELINES.md'}


def git(*args):
    return subprocess.check_output(['git','-C',str(BASE),*args],text=True)


def blobs(requests):
    # Check exact bytes and object type, not just the existence of a per-case commit.
    data=subprocess.check_output(['git','-C',str(BASE),'cat-file','--batch'],
                                 input=''.join(k+'\n' for k in requests).encode())
    start=0
    for expected in requests.values():
        end=data.index(b'\n',start)
        _,kind,size=data[start:end].split()
        start=end+1
        tail=start+int(size)
        require(kind==b'blob' and data[start:tail]==expected.encode() and data[tail:tail+1]==b'\n',
                'historic content mismatch')
        start=tail+1
    require(start==len(data),'unexpected object')


def log(head):
    raw=git('log','--reverse','--no-renames','--format=@%H %P','--name-status',PRIOR+'..'+head)
    previous=PRIOR
    changes={}
    for block in raw.split('@')[1:]:
        title,*rows=block.splitlines()
        sha,parent=title.split()
        require(previous==parent,'history not linear')
        changes[sha]=[r for r in rows if r]
        previous=sha
    require(previous==head and FROZEN in changes and PREDICT in changes,'incomplete branch')
    for sha,files in changes.items():
        for row in files:
            op,path=row.split('\t')
            note=re.fullmatch(r'fieldnotes/(\d{3})-[a-z-]+\.md',path)
            require(path in ('README.md','fieldnotes/README.md') or path.startswith(PREFIX)
                    or (note and int(note[1])>=364),'outside study')
            if path.startswith(PREFIX):
                p=path.removeprefix(PREFIX)
                if p in FIXED|PREDICTIONS:
                    require(op=='A' and sha==(FROZEN if p in FIXED else PREDICT),'changed protocol')
            if note:
                require(op=='A','fieldnote editing')
    require(all('A\t'+PREFIX+p in changes[FROZEN] for p in FIXED) and
            all('A\t'+PREFIX+p in changes[PREDICT] for p in PREDICTIONS),'incomplete protocol')
    return changes


def verify(until=4,strict=True):
    require(until in w.STAGES,'wrong stage')
    head=git('rev-parse','HEAD').strip()
    changes=log(head)
    ordered=list(changes)
    previous=ordered.index(FROZEN)
    hashes={}
    for gen in w.STAGES:
        path=PREFIX+w.NAMES[gen]+'/'
        index=path+'README.md'
        timeline=[sha for sha,items in changes.items()
                  if any(v.split('\t')[1].startswith(path) for v in items)]
        require(timeline[0]==FROZEN and [r for r in changes[FROZEN] if r.split('\t')[1].startswith(path)]
                ==['A\t'+index],'wrong zero-visit index')
        req={FROZEN+':'+index:pages.index(gen,{})}
        hashes[gen]=timeline[1:]
        if gen<=until:
            records=pages.replay(gen,strict=strict or gen<until)
            part={}
            for sha,r in zip(hashes[gen],sorted(records.values(),key=lambda x:x['info']['seq']),strict=True):
                k=r['case']['id']
                part[k]=r
                file=path+k+'.md'
                require(sorted(changes[sha])==['A\t'+file,'M\t'+index] and ordered.index(sha)>previous,
                        'mixed or out-of-order commit')
                previous=ordered.index(sha)
                req[sha+':'+file]=pages.page(r)
                req[sha+':'+index]=pages.index(gen,part)
        else:
            require(not hashes[gen],'unexpected later generation')
        blobs(req)
    if hashes[4]:
        require(ordered.index(PREDICT)<ordered.index(hashes[4][0]),'retrospective prediction')
    return hashes


if __name__=='__main__':
    n=next((int(t) for t in sys.argv[1:] if t.isdigit()),4)
    print('historic indices and records', {k:len(v) for k,v in verify(n,'--partial' not in sys.argv).items()})
