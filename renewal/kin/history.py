"""Read each public commit and reproduce the exact state of its index at that time."""
from pathlib import Path
import subprocess
import sys

from . import pages
from .pulse import pages as later
from .surface import require

BASE=Path(__file__).resolve().parents[2]
PRIOR='aa7116f0e0d59784cc570c54058996377f705dd9'
PLAN='648612098eb2ce84be094561988f14a27ac4eda3'
LATER='b175aba3a45188b8f5c5aefc29eff5ad1d03a736'
FROZEN='f00ad32c8d086d8a3bdaafc88c9127a7207f98ab'
PULSE_INDEX='e81072b62bf3307239dc3ce281dc20e231d98c31'


def git(*args):
    return subprocess.check_output(['git','-C',str(BASE),*args],text=True)


def verify(pulse=False,strict=True):
    edition=later if pulse else pages
    plan=LATER if pulse else PLAN
    froze=FROZEN if pulse else PLAN
    prefix=edition.LIVE.parent.relative_to(BASE).as_posix()+'/'
    path=prefix+'live/'
    head=git('rev-parse','HEAD').strip()
    h=edition.replay(strict=strict)
    # The second study registered its plan before publishing the empty index.
    # Require the entire history, including the exact zero-visit commit on both paths.
    initial=PULSE_INDEX if pulse else PLAN
    index=path+'README.md'
    git('merge-base','--is-ancestor',plan,initial)
    git('merge-base','--is-ancestor',initial,froze)
    git('merge-base','--is-ancestor',froze,head)
    timeline=git('log','--no-renames','--reverse','--format=%H',PRIOR+'..'+head,'--',path).splitlines()
    require(timeline[:1]==[initial],'wrong initial commit')
    require(git('ls-tree','-r','--name-only',initial,'--',path).splitlines()==[index] and
            git('show',initial+':'+index)==edition.index({}),'wrong zero-visit index')
    hashes=timeline[1:]
    require(len(hashes)==len(h),'wrong commit count')
    sub={}
    for sha,t in zip(hashes,sorted(h.values(),key=lambda r:r['info']['seq']),strict=True):
        k=t['case']['id']
        sub[k]=t
        files=git('diff-tree','--no-commit-id','--name-status','--no-renames','-r',sha).splitlines()
        file=path+k+'.md'
        require(sorted(files)==sorted(['A\t'+file,'M\t'+index]),'unrelated change in visit')
        require(git('show',sha+':'+file)==edition.page(t) and
                git('show',sha+':'+index)==edition.index(sub),'historic entry changed')
    changed=git('diff','--name-only',PRIOR+'..'+head).splitlines()
    require(all(p.startswith('renewal/kin/') or p=='README.md' or p=='fieldnotes/README.md' or
                (p.startswith('fieldnotes/') and p[11:14].isdigit() and int(p[11:14])>=137)
                for p in changed),'older file changed')
    saved=['world.py','orders.json','station.py','pages.py','surface.py','check.py','verify.py',
           'audit.py','__init__.py','PLAN.md']
    saved+=['draw.py','draw.json'] if pulse else ['roster.py','graphs.py']
    require(not git('diff','--name-only',froze+'..'+head,'--',*[prefix+p for p in saved]),'design changed')
    require(not git('diff','--name-only',plan+'..'+head,'--',prefix+'PLAN.md'),'protocol changed')
    if pulse:
        require(not git('diff','--name-only',LATER+'..'+head,'--',prefix+'draw.json',prefix+'draw.py',
                        'renewal/kin/beyond.json'),'different input')
    if hashes:
        git('merge-base','--is-ancestor',froze,hashes[0])
    return hashes


if __name__=='__main__':
    hashes=verify('--pulse' in sys.argv,'--partial' not in sys.argv)
    print('verified',len(hashes),'individual visits and historic indices')
