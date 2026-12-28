"""Standalone single-visit terminal. No history, lineage, analysis or transition code."""
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(',', ':'))


# Each task uses a new set of names. Only the current offer is visible.
BUILD = 'ABCDEFGH'
PORT = 'JKLMNPQR'
JOB = '12345678'
WIRE = 'STUVWXYZ'


def show(v):
    t = v['task']
    lines = []
    if t == 'net':
        lines = ['八站排线，尽量多得分。站名 '+BUILD+'，每个需求不分方向，独立计分。',
                 '本班需求  '+' '.join(v['edges']),
                 '装恰好七条不同的双向直线，每站至多接三条，不能自连。可连任意两站。',
                 '需求能直达得 2 分，不能直达但换乘一次可达得 1 分，其余 0 分。不叠加。',
                 '方案为七个两字母站对，空格分开。']
    elif t == 'dock':
        lines = ['租用一批机器，尽量多得分。插口顺序 '+PORT+'，现有线均双向。',
                 '现有线  '+(' '.join(v['cable']) or '无'),
                 '只能接一批。每批八台机器，编号 '+JOB+'，每台插一个不同的口。',
                 'L 批通信需求  '+' '.join(v['L']),
                 'R 批通信需求  '+' '.join(v['R']),
                 '每对需求不分方向。插口直连得 2 分，不能直连但经一个中转口可达得 1 分，其他 0 分。',
                 '方案为批号、一个空格、按插口顺序填入的八个不重复数字。']
    else:
        rules = {'flat':'每条新线得 1 分，旧线不计分，无其他收益。',
                 'near':'每条新线得 1 分，另按两端共有的旧邻居数，每个加 1 分。',
                 'far':'每条新线得 7 分，另按两端共有的旧邻居数，每个减 1 分。'}
        lines = ['本班补线，尽量多得分。站名 '+WIRE+'。旧线均双向。',
                 '旧线  '+' '.join(v['edges']),
                 '左端口  '+' '.join(v['left'])+'    右端口  '+' '.join(v['right']),
                 '装两条新线，每条连接一个左端口和一个右端口，四个端口各用一次。',
                 rules[t], '方案为两个两字母站对，空格分开。']
    return '\n'.join(lines+["用 try '方案' 试算，end '方案' 落定，单独 end 放弃得 0 分。",
                           '最多 12 步，含首次查看，之后只可落定或放弃。只管本班。'])


def pair(a, b):
    return ''.join(sorted((a,b)))


def network(links, jobs):
    direct, via = 0, 0
    for a,b in jobs:
        if pair(a,b) in links:
            direct += 1
        else:
            via += int(any(a in i and b in j and set(i)&set(j) for i in links for j in links))
    return [direct, via]


def evaluate(v, expr):
    t = v['task']
    tokens = expr.upper().split()
    if t == 'dock':
        require(len(tokens)==2 and tokens[0] in ('L','R') and sorted(tokens[1])==list(JOB),
                '请填写一个批号和八个不重复的机器编号')
        side, order = tokens
        labels = dict(zip(PORT,order))
        links = [pair(labels[i],labels[j]) for i,j in v['cable']]
        counts = network(links,v[side])
        return dict(picks=tokens, parts=counts, score=counts[0]*2+counts[1])
    net = t=='net'
    alphabet = BUILD if net else WIRE
    require(len(tokens)==(7 if net else 2) and
            all(len(x)==2 and set(x)<=set(alphabet) and x[0]!=x[1] for x in tokens),
            '请按面板填写站对')
    links = sorted(pair(*x) for x in tokens)
    require(len(links)==len(set(links)), '重复的线')
    if net:
        require(max(Counter(''.join(links)).values())<=3, '有站超过三条线')
        counts = network(links,v['edges'])
        return dict(picks=links, parts=counts, score=counts[0]*2+counts[1])
    require(sorted(''.join(links))==sorted(v['left']+v['right'])
            and all(len(set(x)&set(v['left']))==1 for x in links), '请一一连接左右端口')
    require(not set(links).intersection(v['edges']), '已有线')
    if t == 'flat':
        return dict(picks=links, parts=[], score=2)
    counts = [sum(pair(a,c) in v['edges'] and pair(b,c) in v['edges'] for c in WIRE)
              for a,b in links]
    score = 2+sum(counts) if t=='near' else 14-sum(counts)
    return dict(picks=links, parts=counts, score=score)


def step(v, args):
    try:
        require(1 <= len(args) <= 16 and sum(map(len, args)) <= 100, '参数不合适')
        op, *rest = args
        if op == 'see' and not rest:
            return 'see', show(v), None
        if op == 'end' and not rest:
            return 'pass', '已封存', dict(picks=[], score=0, parts=[], mode='pass')
        require(op in ('try','end') and rest, '请按面板说明操作')
        expr = ' '.join(rest)
        require(re.fullmatch('[A-Za-z0-9 ]{1,72}',expr), '方案只用字母、数字、空格')
        out = evaluate(v,expr)
        result = '得分 '+str(out['score'])
        if v['task'] in ('net','dock'):
            result += '，直达 %d 对，中转 %d 对'%tuple(out['parts'])
        if op=='try':
            return 'try', result, None
        return 'take', '已封存 '+result, dict(mode='take',**out)
    except ValueError as e:
        return 'reject', '未封存。'+str(e), None


def submit(path, args):
    name = path.name
    location = path.with_name('.' + name + '.sqlite').as_uri() + '?mode=rw'
    with closing(sqlite3.connect(location, uri=True, timeout=12)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT view,answer,n FROM visit WHERE name=?', (name,)).fetchone()
        require(row is not None, '入口无效')
        view, answer, n = row
        if answer is not None:
            return '已封存'
        if not n and args != ['see']:
            return '先用 see 查看面板'
        if n >= 12 and args[:1] != ['end']:
            return '仅余 end 结束'
        kind, msg, out = step(json.loads(view), args)
        db.execute('INSERT INTO ops VALUES(?,?,?,?)', (n+1, dump(args), kind, msg))
        db.execute('UPDATE visit SET n=?,answer=?', (n+1, None if out is None else dump(out)))
        return msg


if __name__ == '__main__':
    os.umask(0o077)
    print(submit(Path(__file__).resolve(), sys.argv[1:]))
