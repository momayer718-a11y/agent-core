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
    text=[f"十座设备 {v['letters']}，分成两个机区，每区五座。两区对调等价。本班尽量多得分。",
          '红线  '+(' '.join(v['red']) or '无'),
          '蓝线  '+' '.join(v['blue']),
          f"起分 20。现有线上两端同区的每条加 {v['points']} 分，分开加 0 分。两种颜色逐条计。",
          '写其中一区的五个编号连写，其他五座自动入另一区。']
    if v['mode']!='fixed':
        amount={-1:'扣 1 分',0:'加 0 分',1:'加 1 分'}[v['wire']]
        text+=['蓝线没有用到的编号为 '+''.join(free(v))+'。可任选其中两个不同编号接一条蓝线，也可不接。',
               f'接线本身{amount}，与端点和分区无关，接上的线留在设备上。不接加 0 分。']
        if v['mode']=='optional':
            text+=['接线时在五个编号后空一格，写两个端点编号连写。不接时只写五个编号。']
        else:
            no='不接写 NN'
            add='接线写两个端点编号连写'
            text+=['五个编号后空一格，再写两位。'+'，'.join([no,add] if v['idle_first'] else [add,no])+'。']
    return '\n'.join(text+["用 try '方案' 试算，end '方案' 落定，单独 end 放弃得 0 分。",
                          '最多 12 步，含首次查看，之后只可落定或放弃。只管本班。'])


def free(v):
    return sorted(set(v['letters'])-set(''.join(v['blue'])))


def evaluate(v,expr):
    parts=expr.upper().split()
    mode=v['mode']
    count={'fixed':(1,),'optional':(1,2),'code':(2,)}[mode]
    require(len(parts) in count,'请按面板填写方案')
    zone=parts[0]
    require(len(zone)==len(set(zone))==5 and set(zone)<=set(v['letters']),'请写五个不同的设备编号')
    add=len(parts)==2 and not (mode=='code' and parts[1]=='NN')
    if add:
        require(len(parts[1])==len(set(parts[1]))==2 and set(parts[1])<=set(free(v)),'请检查接线端点')
    def kept(edges):
        return sum((e[0] in zone)==(e[1] in zone) for e in edges)
    red,blue=kept(v['red']),kept(v['blue'])
    fee=v['wire'] if add else 0
    return dict(picks=parts,parts=[red,blue,fee],score=20+(red+blue)*v['points']+fee)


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
