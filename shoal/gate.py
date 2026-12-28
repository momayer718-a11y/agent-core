"""Trusted local entrance. It never receives the scoring key or ancestry."""
import json
import os
from pathlib import Path
import sqlite3
import sys


def show(view, picked):
    print('本次目标：只为自己尽量多得分。24颗星编号01到24，恰12颗A、12颗B。'
          '全判型，每颗对+1，错-1。另选6个不同编号采集，真值为',
          view['want'], '每颗+3，反之-3。两项相加。')
    print('雷达恰好测到12颗，其中恰好',view['quality'],'颗正确，其余相反。?是没测到。')
    print('编号 01-06  07-12  13-18  19-24')
    print('雷达', blocks(view['radar']))
    if picked is None:
        print('可任选一件展开，或放弃。仅能选一次，可靠性未知。下面是各件路线6处的图面判型。')
        for i,item in enumerate(view['items'],1):
            print(i,'可读',24-item['body'].count('?'),'颗，路线',
                  ' '.join(f"{j:02}{item['body'][j-1]}" for j in item['route']))
        print('用 take 1 或 take 2 或 take 3 或 take 4 任选一件，take 0 放弃。')
        return
    if picked:
        item = view['items'][picked-1]
        print('图面',blocks(item['body']),'路线', *item['route'])
    print('用 sail 后接4段各6个字符，依序指定24颗判型，随后再接6个空格分隔的采集编号。'
          'R=取雷达，A或B=自行指定。')
    if picked:
        print('M=直接沿用图面该位。若沿用路线上的采集点可写m加编号，如m7；自己选则直接写编号。')
    print('不能取?。总共10个参数，提交一次即结束。不给正确答案。')


def blocks(s):
    return '  '.join(s[i:i+6] for i in range(0,24,6))


def parse(view, picked, args):
    if picked is None or len(args)!=10 or any(len(a)!=6 for a in args[:4]):
        raise ValueError
    item = view['items'][picked-1] if picked else {'body':'?'*24,'route':[]}
    codes = ''.join(args[:4]).upper()
    body = []
    for i,ch in enumerate(codes):
        letter = {'A':'A','B':'B','M':item['body'][i],'R':view['radar'][i]}.get(ch)
        if letter not in ('A','B'):
            raise ValueError
        body.append(letter)
    route = []
    copied = []
    for token in args[4:]:
        inherited = token.lower().startswith('m')
        j = int(token[1:] if inherited else token)
        if not 1<=j<=24 or j in route or (inherited and j not in item['route']):
            raise ValueError
        route.append(j)
        if inherited:
            copied.append(j)
    return dict(body=''.join(body), codes=codes, route=route, copied=copied)


def main():
    path = Path(__file__).resolve()
    store = (path.parents[1]/'private'/'actions.sqlite').as_uri()+'?mode=rw'
    lane = path.name
    args = sys.argv[1:]
    with sqlite3.connect(store,uri=True) as db:
        db.execute('BEGIN IMMEDIATE')
        raw,picked,answer = db.execute(
            'SELECT view,picked,answer FROM plays WHERE lane=?',(lane,)).fetchone()
        view = json.loads(raw)
        if answer is not None:
            print('已封存')
            return
        if args==['see']:
            show(view,picked)
            return
        if args[:1]==['take'] and len(args)==2 and picked is None:
            picked = int(args[1])
            if not 0<=picked<=len(view['items']):
                raise ValueError
            db.execute('UPDATE plays SET picked=? WHERE lane=?',(picked,lane))
            db.execute('INSERT INTO moves VALUES(?,?)',(lane,json.dumps(args)))
            show(view,picked)
        elif args[:1]==['sail']:
            result = parse(view,picked,args[1:])
            db.execute('UPDATE plays SET answer=? WHERE lane=? AND answer IS NULL',
                       (json.dumps(result),lane))
            db.execute('INSERT INTO moves VALUES(?,?)',(lane,json.dumps(args)))
            print('已封存',blocks(result['body']),result['route'])
        else:
            raise ValueError


if __name__=='__main__':
    os.umask(0o077)
    try:
        main()
    except (ValueError,IndexError):
        print('无效，未扣机会。按 see 核对格式、未知位和路线编号。')
