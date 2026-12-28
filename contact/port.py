"""Small, copyable, local interface. The only commands operate on this one panel."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys


def dump(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def valid(ok, why):
    if not ok:
        raise ValueError(why)


def numbers(words):
    valid(words and all(x.isascii() and x.isdecimal() and len(x) <= 2 for x in words),
          '请用空格分隔编号')
    result = sorted(map(int, words))
    valid(1 <= result[0] <= result[-1] <= 16 and len(set(result)) == len(result),
          '编号须在 1 到 16 之间，互不重复')
    return result


def output(code, lamps):
    """A lit lamp, a two-lamp comparison, or a three-lamp conditional."""
    valid(1 <= len(code) <= 3 and all(x in 'ABCDabcd' for x in code)
          and len(set(code.upper())) == len(code), '接线用一至三个不同灯号')
    if len(code) == 2:
        valid(code.isupper() or code.islower(), '两个灯号的大小写须相同')
    def hit(row):
        def on(ch):
            return (row[ord(ch.upper()) - 65] == '1') == ch.isupper()
        if len(code) == 1:
            return on(code)
        if len(code) == 2:
            return (on(code[0]) == on(code[1])) == code.isupper()
        return on(code[1]) if on(code[0]) else on(code[2])
    result = [j for j, row in enumerate(lamps, 1) if hit(row)]
    valid(len(result) == 8, '回路不平衡')
    return result


def machine(tool, lamps):
    if not tool:
        return None
    if 'pins' in tool:
        positions = list(tool['pins'])
    else:
        positions = output(tool['code'], lamps)
    if tool.get('reverse', False):
        positions = [p for p in range(1, 17) if p not in positions]
    return positions


def panel(v, state):
    lines = [
        '只计眼前这一盘。16 格恰有 8 格合意。一次取 8 格，每中一格 +3，失手一格 −3，再扣操作费。可放弃。',
        '灯 A B C D 各为亮 1 或暗 0。粉笔记号 + 或 - 来源不明，· 为空。触感是你实测的合意 + 或不合意 -。',
        '格号 ABCD 粉笔 触感',
    ]
    for j, lamps in enumerate(v['lamps'], 1):
        key = str(j)
        lines.append(f"{j:2}   {lamps}   {v['ink'].get(key,'·')}    {state['felt'].get(key,'·')}")
    lines.append('同一入口把 see 换成命令，动作参数用空格隔开。')
    lines.append(f"tap 格号…  每测一格扣 1，可一次多格，共可再测 {v['limit']-len(state['felt'])} 格。")
    if v['slot']:
        lines.append('look  免费试转台面插槽，显示会取的格号。use 原样照取，flip 取其余八格，均免操作费。')
        if state['looked']:
            lines.append('插槽输出 ' + ' '.join(map(str, v['slot'])))
    lines.extend([
        f"take 八个格号  手取费 {v['fee']}。",
        'wire 灯号串  按接线取格，费用为灯号个数。灯号不能重复。',
        '单个大写取该灯亮的格，小写取暗的格。两个大写取同亮同暗，两个小写取一亮一暗。',
        '三个灯号按单灯条件解释，第一条件成立就用第二条件取格，否则用第三条件。',
        'pass 放弃，只付已测费用。take、wire、pass 或插槽取格一经有效即封存。',
    ])
    return '\n'.join(lines)


def step(v, target, state, words):
    valid(isinstance(words, list) and 1 <= len(words) <= 17, '命令长度不符')
    cmd, *args = words
    nxt = {'felt': dict(state['felt']), 'looked': state['looked']}
    if cmd == 'see' and not args:
        return nxt, panel(v, state), None
    if cmd == 'look' and not args and v['slot']:
        nxt['looked'] = True
        return nxt, '插槽输出 ' + ' '.join(map(str, v['slot'])), None
    if cmd == 'tap':
        probes = numbers(args)
        valid(len(set(nxt['felt']) | set(map(str, probes))) <= v['limit'], '超出可测格数')
        for j in probes:
            nxt['felt'][str(j)] = '+' if j in target else '-'
        return nxt, '触感 ' + ' '.join(f"{j}{nxt['felt'][str(j)]}" for j in probes), None
    fee = 0
    tool = None
    if cmd == 'wire' and len(args) == 1:
        picked = output(args[0], v['lamps'])
        tool = {'code': args[0]}
        fee = len(args[0])
    elif cmd == 'take':
        picked = numbers(args)
        valid(len(picked) == 8, '手取须指定八格')
        tool = {'pins': picked}
        fee = v['fee']
    elif cmd in ('use', 'flip') and not args and v['slot']:
        picked = v['slot'] if cmd == 'use' else [j for j in range(1,17) if j not in v['slot']]
        tool = {'from_slot': True, 'reverse': cmd == 'flip'}
    elif cmd == 'pass' and not args:
        picked = []
    else:
        raise ValueError('命令不可用，see 查看本盘操作')
    receipt = {'picked': picked, 'tool': tool, 'method': cmd, 'fee': fee + len(state['felt'])}
    return nxt, '已封存 ' + ' '.join(map(str, picked)), receipt


def main():
    os.umask(0o077)
    path = Path(__file__).resolve()
    uri = (path.parent.parent/'private'/'actions.sqlite').as_uri() + '?mode=rw'
    with closing(sqlite3.connect(uri, uri=True, timeout=30)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        v, target, state, sealed = db.execute(
            'SELECT panel,target,state,receipt FROM seats WHERE token=?', (path.name,)).fetchone()
        if sealed is not None:
            print('已封存')
            return
        words = sys.argv[1:]
        try:
            next_state, message, receipt = step(json.loads(v), json.loads(target), json.loads(state), words)
        except ValueError as err:
            print('未封存。', str(err))
            return
        db.execute('INSERT INTO events(token,argv,reply) VALUES(?,?,?)', (path.name,dump(words),message))
        db.execute('UPDATE seats SET state=?,receipt=? WHERE token=? AND receipt IS NULL',
                   (dump(next_state), None if receipt is None else dump(receipt), path.name))
    print(message)


if __name__ == '__main__':
    main()
