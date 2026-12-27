"""Verify every visit, historic index and the immutability of the entry and plan."""
from pathlib import Path
import re
import subprocess
import sys
from . import pages, world as w
from .surface import require

BASE=Path(__file__).resolve().parents[4]
PREFIX=w.HERE.relative_to(BASE).as_posix()+'/'
PRIOR='de9912f88b9dd60fa6c1a4925fb8b1cc8678a15d'
PLAN='9b4ca8264418c20e3098ce4bdb83f1b1cb6202da'
FROZEN='4ecf8e16882d81987af418b4b10ae1a3e8ede859'
SOURCE='5454456cf782e8798dfa8f5816a66cc965907f28'
INPUTS={'origins.py','origins.json','__init__.py'}
EARLY={'PLAN.md','orders.json','check.py','surface.py','world.py'}
FIXED=INPUTS|EARLY|{'audit.py','pages.py','station.py','test_twins.py','verify.py','publication.py'}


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
    require(previous==head and SOURCE in changes and PLAN in changes and FROZEN in changes,'incomplete branch')
    require(list(changes).index(SOURCE)<list(changes).index(PLAN),'source fixed too late')
    plan=False
    frozen=False
    for sha,files in changes.items():
        for row in files:
            op,path=row.split('\t')
            note=re.fullmatch(r'fieldnotes/(\d{3})-[a-z-]+\.md',path)
            require(path in ('README.md','fieldnotes/README.md') or path.startswith(PREFIX)
                    or (note and int(note[1])>=281),'outside study')
            if path.startswith(PREFIX):
                p=path.removeprefix(PREFIX)
                require(not (frozen and p in FIXED) and not (plan and p in EARLY),
                        'changed protocol or gate')
                if p in FIXED:
                    require(op=='A' and sha==(SOURCE if p in INPUTS else PLAN if p in EARLY else FROZEN),'misplaced design')
        plan|=sha==PLAN
        frozen|=sha==FROZEN
        require(not frozen or plan,'protocol order')
    require(all('A\t'+PREFIX+p in changes[SOURCE if p in INPUTS else PLAN if p in EARLY else FROZEN] for p in FIXED),
            'incomplete protocol')
    return changes


def verify(until=2,strict=True):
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
    return hashes


if __name__=='__main__':
    n=next((int(t) for t in sys.argv[1:] if t.isdigit()),2)
    print('historic indices and records', {k:len(v) for k,v in verify(n,'--partial' not in sys.argv).items()})
