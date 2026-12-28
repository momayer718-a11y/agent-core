"""Audit append-only Git history for the pilot. No network or private data required."""
from pathlib import Path
import subprocess
from loam.surface import require
from . import pages

PREFIX = 'renewal/pilot/live/'
PLAN = '45074aea4d5307b1d7c591f061ac557aed01fd3b'
PRIOR = '410375999772ddb586d7e79f49d9c52740da92b4'


def git(*args):
    return subprocess.check_output(['git', '-C', str(Path(__file__).resolve().parents[2]), *args],
                                   text=True)


def verify():
    h = pages.replay()
    hashes = git('log','--no-renames','--reverse','--format=%H', PLAN+'..HEAD', '--', PREFIX).splitlines()
    require(len(hashes) == len(h) == 32, 'wrong commit count')
    sub = {}
    for sha, t in zip(hashes, sorted(h.values(),key=lambda r:r['info']['seq']),strict=True):
        k = t['case']['id']
        sub[k] = t
        files = git('diff-tree','--no-commit-id','--name-status','--no-renames','-r',sha).splitlines()
        file, index = PREFIX+k+'.md', PREFIX+'README.md'
        require(sorted(files)==sorted(['A\t'+file,'M\t'+index]),'unrelated file in visit')
        require(git('show',sha+':'+file)==pages.page(t) and
                git('show',sha+':'+index)==pages.index(sub), 'historic page drift')
    require(not git('diff','--name-only',PRIOR+'..HEAD','--','loam','canopy','atlas','silt','residue'),
            'older world changed')
    require(not git('diff','--name-only',PLAN+'..HEAD','--',*[
        'renewal/pilot/'+x for x in ('world.py','orders.json','roster.py','station.py','PLAN.md')],
        'renewal/PLAN.md','renewal/criteria.py'), 'design changed')
    return hashes


if __name__=='__main__':
    hashes=verify()
    print('verified', len(hashes), 'one-visit commits with historical indices')
