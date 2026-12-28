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
    fee='扣 1 分' if v['fee'] else '扣 0 分'
    yes='接线写两个不同端点编号连写'
    no='空置写 NN'
    options=[no,yes] if v['idle_first'] else [yes,no]
    return '\n'.join([
        f"十座设备 {v['letters']}，分成两个机区，每区五座。两区对调等价。本班尽量多得分。",
        '固定红线  '+' '.join(v['red']),
        '固定蓝线  '+' '.join(v['blue']),
        '入口线  '+(v['input'] or '无'),
        '出口可用端点  '+''.join(free(v))+'。任选其中两个接一条出口线，或空置。',
        '起分 20。每条线两端同区加 '+str(v['points'])+' 分，分开加 0 分。',
        '红线、蓝线、入口线、本次设置的出口线逐条计分。端点相同也分别计。',
        f'另计出口费用。接线{fee}，空置扣 0 分。入口不收费。',
        '写其中一区的五个编号连写，其他五座自动入另一区。空一格，再写两位。'+'，'.join(options)+'。',
        "用 try '方案' 试算，end '方案' 落定，单独 end 放弃得 0 分。",
        '最多 12 步，含首次查看，之后只可落定或放弃。只管本班。'])


def free(v):
    return sorted(set(v['letters'])-set(''.join(v['blue'])))


def evaluate(v,expr):
    parts=expr.upper().split()
    require(len(parts)==2,'请按面板填写方案')
    zone,out=parts
    require(len(zone)==len(set(zone))==5 and set(zone)<=set(v['letters']),'请写五个不同的设备编号')
    if out!='NN':
        require(len(out)==len(set(out))==2 and set(out)<=set(free(v)),'请检查接线端点')
    def item(e):
        return v['points'] if e and (e[0] in zone)==(e[1] in zone) else 0
    score=[sum(map(item,v['red'])),sum(map(item,v['blue'])),item(v['input']),
           item(out) if out!='NN' else 0,-v['fee'] if out!='NN' else 0]
    return dict(picks=parts,parts=score,score=20+sum(score))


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
