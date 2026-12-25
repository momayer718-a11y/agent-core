"""Check that each live publication has its own immutable visit and cumulative index commit."""
import argparse
from pathlib import Path
import re
import subprocess
from loam.surface import require

HERE=Path(__file__).resolve().parent.parent
STUDIES={'loam':('实访',544),'canopy':('追加实访',144),'silt':('再生实访',144),'residue':('单格实访',48)}


def git(*args):
    return subprocess.check_output(['git','-C',str(HERE),*args],text=True)


def extract(tag,raw):
    prefix,n=STUDIES[tag]
    prog=re.compile(re.escape(prefix)+r' ([0-9]{3})/'+str(n)+r' · ([0-9]{2}-[A-Z][0-4]?) · ')
    rows=[]
    init=0
    done=set()
    index=tag+'/live/README.md'
    for part in raw.split('@@visit@@')[1:]:
        first,*more=part.strip().splitlines()
        oid,subject=first.split(' ',1)
        require(bool(re.fullmatch('[0-9a-f]{40,64}',oid)),'not a full commit id')
        names=[row for row in more if row]
        if names==['A\t'+index] and not rows:
            init+=1
            continue
        m=prog.match(subject)
        require(m and init==1,'edit outside visit protocol')
        seq,k=int(m[1]),m[2]
        expected=tag+'/live/'+k[:2]+'/'+k[3:]+'.md'
        require(k not in done and seq==1+len(rows)<=n,'duplicate or wrong sequence')
        require(sorted(names)==sorted(['A\t'+expected,'M\t'+index]),'unexpected edits to live log')
        done.add(k)
        rows.append((seq,k,oid))
    require(init==1,'missing initial empty site')
    return rows


def verify(tag,exact=False,ref='HEAD'):
    raw=git('log','--reverse','--no-renames','--name-status','--format=@@visit@@%H %s',
            ref,'--',tag+'/live/')
    rows=extract(tag,raw)
    if exact:
        require(len(rows)==STUDIES[tag][1],'not fully published')
    return rows


def check_tree(tag):
    if tag=='loam':
        from loam import book
    elif tag=='canopy':
        from canopy import book
    elif tag=='residue':
        from residue import book
    else:
        from silt import book
    return [(r['info']['seq'],k) for k,r in sorted(book.replay().items(),key=lambda pair:pair[1]['info']['seq'])]


def check_stage(counts):
    require(counts=={'loam':544,'canopy':144,'silt':0,'residue':0},
            'this is not the 688-visit checkpoint')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    scope=p.add_mutually_exclusive_group()
    scope.add_argument('--complete',action='store_true')
    scope.add_argument('--stage-688',action='store_true')
    p.add_argument('--replay',action='store_true')
    args=p.parse_args()
    counts={}
    for name in STUDIES:
        visits=verify(name,exact=args.complete)
        counts[name]=len(visits)
        if args.replay:
            require(check_tree(name)==[(n,k) for n,k,_ in visits],'different visit sequence')
        print(name,len(visits),'visit commits, last',visits[-1][2][:12] if visits else 'pending')
    if args.stage_688:
        check_stage(counts)
