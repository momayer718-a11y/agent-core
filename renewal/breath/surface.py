"""Standalone single-visit terminal. No history, lineage, analysis or transition code."""
import ast
from contextlib import closing
import json
import operator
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


def show(view):
    h = view['height']
    require(h in (10,14), '尺寸无效')
    lines = ['采集盘。只管这一次，尽量多得分。每采一颗果子得 1 分，空格不扣分。',
             f'横坐标 x 向右从 0 到 9，纵坐标 y 向下从 0 到 {h-1}。# 有一颗果子，. 是空格。',
             '   0123456789']
    for y in range(h):
        lines.append(f'{y:2} ' + ''.join('#' if 10*y+x in view['fruit'] else '.' for x in range(10)))
    lines.extend([f'用一条整数算式选格，每格算出来非零就采，最多采 {h*5} 格。',
                  '算式只能用 x y、0 到 999 的整数、括号、+ - * // %、abs、< <= > >= == !=、and or not。',
                  '比较和逻辑值为 1 或 0，逐项求值，中间值绝对值不超过 10 的 12 次方。算式限 60 个字符，含空格。用单引号括起。',
                  '同一入口把 see 换成 try 算式 可先看格数、果数、得分。不超过 12 次常规操作。',
                  '用 end 算式 完成采集，或直接 end 放弃。有效结束即封存。'])
    return '\n'.join(lines)


BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
COMPARE = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
           ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}
UNARY = {ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Not: operator.not_}


def parse(expr):
    require(1 <= len(expr) <= 60 and re.fullmatch(r'[a-z0-9 +*/%<>=!()\-]+', expr),
            '只接受面板所列的单行算式')
    require(not re.search(r'\d{4}|\d[a-z]', expr), '请用普通十进制小整数和显式运算符')
    try:
        node = ast.parse(expr.strip(), mode='eval').body
    except (ValueError, SyntaxError, RecursionError):
        raise ValueError('算式语法有误') from None
    for term in ast.walk(node):
        if isinstance(term, ast.Constant):
            require(type(term.value) is int and 0 <= term.value <= 999, '仅可用 0 到 999 的整数')
        elif isinstance(term, ast.Name):
            require(term.id in ('x', 'y', 'abs'), '只接受面板名称')
        elif isinstance(term, ast.Call):
            require(isinstance(term.func, ast.Name) and term.func.id == 'abs'
                    and len(term.args) == 1 and not term.keywords, '只接受单参数 abs')
        else:
            require(type(term) in (ast.BinOp, ast.Compare, ast.UnaryOp, ast.Load,
                    ast.And, ast.Or, ast.BoolOp) or type(term) in BINARY
                    or type(term) in COMPARE or type(term) in UNARY, '算符不可用')
    return node


def cell(node, x, y):
    def val(t):
        return cell(t, x, y)
    if isinstance(node, ast.Name):
        require(node.id in ('x', 'y'), 'abs 需要括号')
        return x if node.id == 'x' else y
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.BinOp):
        result = BINARY[type(node.op)](val(node.left), val(node.right))
        require(abs(result) <= 10**12, '数值过大')
        return result
    if isinstance(node, ast.UnaryOp):
        return int(UNARY[type(node.op)](val(node.operand)))
    if isinstance(node, ast.Call):
        return abs(val(node.args[0]))
    if isinstance(node, ast.Compare):
        a = val(node.left)
        matches = []
        for op, b in zip(node.ops, node.comparators, strict=True):
            z = val(b)
            matches.append(COMPARE[type(op)](a, z))
            a = z
        return int(all(matches))
    if isinstance(node, ast.BoolOp):
        values = [val(v) for v in node.values]
        return int((all if isinstance(node.op, ast.And) else any)(values))
    raise ValueError('算式不可用')


def select(expr, height):
    require(height in (10, 14), '尺寸无效')
    node = parse(expr)
    return [i for i in range(height*10) if cell(node, i % 10, i // 10)]


def step(v, args):
    try:
        require(1 <= len(args) <= 64 and sum(map(len, args)) <= 240, '参数不合适')
        op, *rest = args
        if op == 'see' and not rest:
            return 'see', show(v), None
        if op == 'end' and not rest:
            return 'pass', '已封存', {'picks': [], 'score': 0, 'n': 0, 'mode': 'pass'}
        require(op in ('try', 'end') and rest, '请按面板说明操作')
        height = v['height']
        picks = select(' '.join(rest), height)
        n = len(set(picks).intersection(v['fruit']))
        score = n
        result = f'格数 {len(picks)}，果数 {n}，得分 {score}'
        if op == 'try':
            return 'try', result + ('，超过容量' if len(picks)>height*5 else ''), None
        require(len(picks) <= height*5, f'超过 {height*5} 格')
        return 'take', '已封存 ' + result, {'picks': picks, 'score': score, 'n': n, 'mode': 'take'}
    except (ValueError, ArithmeticError, RecursionError) as e:
        return 'reject', '未封存。' + (str(e) if isinstance(e, ValueError) else '算术错误'), None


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
