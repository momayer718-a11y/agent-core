"""Standalone single-visit terminal. No history, lineage, analysis or transition code."""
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


def show(v):
    limit='每个货口只能接一种货。' if v['cap'] else '每个货口可以接多种货，也可以不接。'
    grid=v['table']
    n=len(v['ports'])
    lines=['给每行货物各选一个货口，尽量多收件。列名是货口，格内是选它能收的件数。',
           limit+'各行所选的件数直接相加。只管这一次。',
           '行号'+''.join(f'{q:>6}' for q in v['ports'])]
    lines.extend(f'{i:>3} '+''.join(f'{x:>6}' for x in row) for i,row in enumerate(grid,1))
    lines.extend([f'方案是按行从上到下的 {n} 个货口字母，依次连写。',
                  "用 try '方案' 试算，end '方案' 落定，单独 end 放弃得 0 分。",
                  '最多 12 步，含首次查看，之后只可落定或放弃。'])
    return '\n'.join(lines)


def evaluate(v,expr):
    ports=v['ports']
    word=expr.upper().replace(' ','')
    require(len(word)==len(ports) and set(word)<=set(ports),'请逐行选一个表中货口')
    require(not v['cap'] or len(set(word))==len(ports),'每个货口只能用一次')
    parts=[row[ports.index(i)] for row,i in zip(v['table'],word,strict=True)]
    return dict(picks=list(word),parts=parts,score=sum(parts))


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
