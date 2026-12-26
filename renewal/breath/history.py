"""Audit append-only Git history for the five stages. No network or private data required."""
from pathlib import Path
import subprocess
from loam.surface import require
from . import pages

PREFIX = 'renewal/breath/live/'
PLAN = 'c37666abbc83f29fb2143d2f4f79b1479e3b66bf'
PRIOR = '9019b68b41d47acb4ecd682857db0b7b9c12eb8e'


def git(*args):
    return subprocess.check_output(['git', '-C', str(Path(__file__).resolve().parents[2]), *args],
                                   text=True)


def verify(strict=True):
    h = pages.replay(strict=strict)
    hashes = git('log','--no-renames','--reverse','--format=%H', PLAN+'..HEAD', '--', PREFIX).splitlines()
    require(len(hashes) == len(h), 'wrong commit count')
    sub = {}
    for sha, t in zip(hashes, sorted(h.values(),key=lambda r:r['info']['seq']),strict=True):
        k = t['case']['id']
        sub[k] = t
        files = git('diff-tree','--no-commit-id','--name-status','--no-renames','-r',sha).splitlines()
        file, index = PREFIX+k+'.md', PREFIX+'README.md'
        require(sorted(files)==sorted(['A\t'+file,'M\t'+index]),'unrelated file in visit')
        require(git('show',sha+':'+file)==pages.page(t) and
                git('show',sha+':'+index)==pages.index(sub), 'historic page drift')
    require(not git('diff','--name-only',PRIOR+'..HEAD','--','loam','canopy','atlas','silt','residue','renewal/pilot','renewal/evidence.py','renewal/report.py'),
            'older world changed')
    require(not git('diff','--name-only','27232969647bbf703ce9a012be9238bdbc1ddd6f..HEAD','--',*[
        'renewal/breath/'+x for x in ('world.py','orders.json','roster.py','station.py','pages.py','surface.py','check.py','PLAN.md')],
        'renewal/PLAN.md','renewal/criteria.py'), 'design changed')
    require(not git('diff','--name-only',PLAN+'..HEAD','--','renewal/breath/PLAN.md'),
            'protocol changed')
    if hashes:
        git('merge-base','--is-ancestor','27232969647bbf703ce9a012be9238bdbc1ddd6f',hashes[0])
    return hashes


if __name__=='__main__':
    hashes=verify()
    print('verified', len(hashes), 'one-visit commits with historical indices')
