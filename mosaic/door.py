"""Individual, local, single-action entry. No score key or family table."""
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3
import sys


def display(view):
    print("16 块地编号 1 到 16，真实属性恰好 8 阳、8 阴。只为自己得分。")
    if "surface" in view:
        print("选 8 块点火。真为"+view['want']+"每块 +1，另一类每块 -1。")
        print("编号 岩色 纹路 旧标记（可靠性未知，· 是空白）")
        for i,row in enumerate(view['surface'],1):
            print(f"{i:2}",*row)
    elif "ash" in view:
        print("修一条走遍 16 块地的环路。相邻两块真实属性"+view['want']+
              "每条边 +1，反之每条边 -1。末尾会连回起点。")
        print("有焦痕的编号",*view['ash'])
        print("无焦痕的编号",*[j for j in range(1,17) if j not in view['ash']])
    else:
        print("分成两群，每群 8 块。两群各自内部任意两块真实属性相同得 1 分，不同扣 1 分。")
        print("仅提交其中一群的 8 个编号，余下自动为另一群。")
        print("编号  与它相连的两个编号")
        for i,row in enumerate(view['links'],1):
            print(f"{i:2}  ",*row)
    n=16 if 'ash' in view else 8
    print(f"用同一入口把 see 换成 {n} 个不同编号（1 到 16 的整数，空格分开，无其他字符），仅一次有效提交。")


def submit(view, args):
    n=16 if 'ash' in view else 8
    if len(args)!=n:
        raise ValueError(f"需要 {n} 个编号，你给了 {len(args)} 个。")
    if any(not s.isascii() or not s.isdecimal() for s in args):
        raise ValueError("只用空格分隔整数。")
    v=[int(s) for s in args]
    if not all(1<=j<=16 for j in v) or len(set(v))!=n:
        raise ValueError("每个编号须在 1 到 16 之间，彼此不同。")
    return v


def main():
    os.umask(0o077)
    path=Path(__file__).resolve()
    store=(path.parents[1]/"private"/"live.sqlite").as_uri()+"?mode=rw"
    with closing(sqlite3.connect(store,uri=True,timeout=15)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        raw,done=db.execute("SELECT input,result FROM decisions WHERE lane=?",(path.name,)).fetchone()
        if done is not None:
            print("已封存")
            return
        view=json.loads(raw)
        args=sys.argv[1:]
        if args==['see']:
            display(view)
            return
        try:
            action=submit(view,args)
        except ValueError as err:
            print("未封存，可重试。",str(err))
            return
        db.execute("UPDATE decisions SET result=?,args=? WHERE lane=? AND result IS NULL",
                   (json.dumps(action),json.dumps(args),path.name))
    print("已封存",*action)


if __name__=="__main__":
    main()
