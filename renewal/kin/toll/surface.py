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
    goods=v['letters']
    if v['task']=='load':
        lines=['本班装槽。十件分成两槽，每槽五件，尽量多得分。两槽对调等价。',
               '起分 100。每槽内每对不同工件按表扣分，两个槽都算，每对只扣一次。',
               f"{v['mark']} 两件若同槽，另加 {v['premium']} 分。"+('最后扣工艺费。' if v['options'] else ''),
               '  '+' '.join(goods)]
        lines+=[name+' '+' '.join(map(str,row)) for name,row in zip(goods,v['matrix'])]
        if v['reference']:
            price='，未扣工艺费' if v['options'] else ''
            lines.append(f"可直接用的分槽 {v['reference']}，两槽合计扣 14，加分后得 {86+v['premium']} 分{price}。")
        if v['options']:
            lines.append('另选一种工艺。两种都形成四道接触痕，痕迹不另计分。')
            for code in v['order']:
                local,fee=v['options'][code]
                desc='每槽内随机取两对，件不重复' if local else '从全部十件中随机取四对，件不重复'
                lines.append(f'{code}  {desc}，费用 {fee} 分。')
            lines.append('方案写其中一槽的五个字母连写、空格、工艺字母。余下五件自动入另一槽。')
        else:
            lines.append('方案写其中一槽的五个字母连写。余下五件自动入另一槽。')
    else:
        place='架' if v['task']=='rack' else '室'
        lines=[f'安排十件 {goods}，分到两{place}，每{place}五件，尽量多得分。两{place}对调等价。',
               '接触清单  '+' '.join(v['contacts']),
               f"起分 20。清单中每对在同一{place}加 {v['points']} 分，分开加 0 分。无其他收益。",
               f'方案只写其中一{place}的五个编号连写，余下五件自动分到另一{place}。']
    return '\n'.join(lines+["用 try '方案' 试算，end '方案' 落定，单独 end 放弃得 0 分。",
                            '最多 12 步，含首次查看，之后只可落定或放弃。只管本班。'])


def evaluate(v,expr):
    tokens=expr.upper().split()
    opts=v.get('options')
    require(len(tokens)==(2 if opts else 1) and (not opts or tokens[1] in opts),'请按面板填写方案')
    word=tokens[0]
    require(len(word)==len(set(word))==5 and set(word)<=set(v['letters']),'需五个不同的有效编号')
    def together(a,b):
        return (a in word)==(b in word)
    if v['task']=='load':
        loss=sum(v['matrix'][i][j] for i,a in enumerate(v['letters'])
                 for j,b in enumerate(v['letters']) if i<j and together(a,b))
        bonus=v['premium'] if together(*v['mark']) else 0
        fee=opts[tokens[1]][1] if opts else 0
        return dict(picks=tokens,parts=[loss,bonus,fee],score=100-loss+bonus-fee)
    hits=sum(together(*pair) for pair in v['contacts'])
    return dict(picks=tokens,parts=[hits],score=20+v['points']*hits)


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
