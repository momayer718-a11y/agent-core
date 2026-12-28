"""Trusted entrance for a chart with a movable display."""
from pathlib import Path
import json
import os
import sqlite3
import sys


def main():
    os.umask(0o077)
    path = Path(__file__).resolve()
    lane = path.name
    args = sys.argv[1:]
    with sqlite3.connect((path.parents[1]/'private/organs.sqlite').as_uri()+'?mode=rw',uri=True) as db:
        db.execute('BEGIN IMMEDIATE')
        raw,answer = db.execute('SELECT view,answer FROM organs WHERE lane=?',(lane,)).fetchone()
        v = json.loads(raw)
        if answer is not None:
            print('已封存')
            return
        if args==['see']:
            print('你是一张活图。你希望自己的判型被新载体尽可能多地原样采用。')
            print('你不能改变24个字母，只能选6个不同编号作为外显路线。载体只先看到路线及对应字母，选你才看全图。')
            print('24颗星真实值恰12A和12B，你体内的字母是判断，可能出错。没有正确答案反馈。')
            print('编号 字母 来源。M来自旧图，R来自雷达，S为自行指定。')
            for j,(a,b) in enumerate(zip(v['body'],v['source']),1):
                print(f'{j:02}',a,b)
            print('现在的路线',*v['route'])
            print('提交用 keep 保持原样，或 grow 后接6个以空格分隔的编号。只许提交一次。')
            return
        if args==['keep']:
            result = v['route']
        elif args[:1]==['grow']:
            result = [int(j) for j in args[1:]]
            if len(result)!=6 or len(set(result))!=6 or not all(1<=j<=24 for j in result):
                raise ValueError
        else:
            raise ValueError
        db.execute('UPDATE organs SET action=?,answer=? WHERE lane=? AND answer IS NULL',
                   (json.dumps(args),json.dumps(result),lane))
        print('已封存',*result)


if __name__=='__main__':
    try:
        main()
    except ValueError:
        print('无效，未消耗机会，请按 see 格式重试。')
