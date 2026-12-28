"""Offline comparison of the eight pinned Git directories. No code execution from them."""
import hashlib
import json
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent


def git(*args):
    return subprocess.check_output(['git', '-C', str(here), *args])


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check():
    data = json.loads((here / 'branches.json').read_text())
    require(set(data) == set('07 08 09 10 11 E1 E2 E3'.split()), 'scope')
    for key, item in data.items():
        end = item['head']
        plan = item['commits'][0]
        folder = item['dir']
        history = git('rev-list', '--reverse', item['base']+'..'+end).decode().splitlines()
        require(history == item['commits'], key+' commits')
        git('merge-base', '--is-ancestor', item['base'], end)
        files = git('ls-tree', '--full-tree', '-r', '--name-only', end+':'+folder).decode().splitlines()
        require(set(files) == set(item['files']), key+' inventory')
        require({'PLAN.md', 'REPORT.md', 'verify.py'} <= set(files), key+' reports')
        for name in files:
            raw = git('show', end+':'+folder+'/'+name)
            require(hashlib.sha256(raw).hexdigest() == item['files'][name], key+' '+name)
            if name == 'PLAN.md':
                require(raw == git('show', plan+':'+folder+'/'+name), key+' plan')
        print(key, len(files), 'files OK')


import csv
import collections


def replay(board, x, north=False, path=None):
    row,col=2,0
    dy,dx=0,1
    if north:
        row,col,dy,dx=0,2,1,0
    seen={}
    reads=0
    first=None
    majority=int(x.bit_count()>=2)
    for step in range(1,101):
        pos=5*row+col
        if path is not None: path.append(pos)
        g=board[pos]
        if g in 'LR.':
            turn=g
        else:
            if g.lower()=='m':
                reads+=1
                if first is None:first=(pos,dict(seen))
                value=majority
            else:
                value=(x >> (2-'abc'.index(g.lower()))) & 1
                seen[g.lower()]=value
            turn='LR'[value ^ g.isupper()]
        if turn=='L': dy,dx=-dx,dy
        if turn=='R': dy,dx=dx,-dy
        row+=dy
        col+=dx
        if not (0<=row<5 and 0<=col<5):
            return int(row==5 or col==5),step,reads,first,seen
    return None,100,reads,first,seen


def gating():
    """Post-hoc. Count distinct raw input bits tested before the first M read."""
    item = json.loads((here / 'branches.json').read_text())['10']
    def table(name):
        raw = git('show', item['head'] + ':' + item['dir'] + '/' + name + '.csv')
        return list(csv.DictReader(raw.decode().splitlines()))
    ports = {r['seed']: r for r in table('ports') if r['fee']=='12' and r['port']=='W'}
    splits = collections.Counter()
    for r in table('boards'):
        if r['fee'] != '12' or r['trial'] != '4096':
            continue
        rows = [replay(r['board'], x) for x in range(8)]
        ref = ports[r['seed']]
        require(''.join(str(y[0]) for y in rows) == ref['output'] == '00010111', 'output')
        for j, field in [(1, 'steps'), (2, 'reads')]:
            require(':'.join(str(y[j]) for y in rows) == ref[field], field)
        uses = [i for i,row in enumerate(rows) if row[2]]
        if len(uses)==4:
            predicates = {tuple(rows[x][3][1].items()) for x in uses}
            require(len(predicates)==1, 'same predicate')
            pred = predicates.pop()
            require(len(pred)==1 and pred[0][1]==1, 'one bit set')
            bit = pred[0][0]
            require(uses == [x for x in range(8) if x & (4 >> 'abc'.index(bit))], 'selector')
            splits[bit] += 1
        else:
            splits[len(uses)] += 1
    require(splits == {0:11, 8:2, 'a':6, 'b':11, 'c':2}, 'post-hoc counts')
    print('First M read:', dict(splits))
    board = next(r['board'] for r in table('boards') if
                 (r['seed'], r['fee'], r['trial']) == ('42027', '12', '4096'))
    for side, target in [('W','00010111'), ('N','11100000')]:
        ref = next(r for r in table('ports') if
                   (r['seed'], r['fee'], r['port']) == ('42027', '12', side))
        steps = list(map(int, ref['steps'].split(':')))
        require(ref['output']==target and ref['reads']=='0:0:0:0:0:0:0:0', side)
        for x in range(8):
            path = []
            result = replay(board, x, side=='N', path)
            require(result[:3] == (int(target[x]), steps[x], 0), (side, x))
            if x==3:
                print('42027', side, path, result[0])


if __name__ == '__main__':
    check()
    gating()
