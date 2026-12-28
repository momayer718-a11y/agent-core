"""One trusted local process at a time. Private state lives outside Git."""
import json
import os
import random
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'private'
N = 24


def evolve(s, args):
    i = int(args[1]) - 1
    if not 0 <= i < N or s['left'] <= 0:
        raise ValueError
    color = s['colors'][i]
    if args[0] == 'bite' and s['mode'] != 'guess':
        j = int(args[2]) - 1
        if not 0 <= j < 4 or s['holes'][i][j] != 'o':
            raise ValueError
        s['holes'][i][j] = '.'
        result = color
    elif args[0] == 'guess' and s['mode'] == 'guess':
        if args[2] not in ('A', 'B') or str(i) in s['calls']:
            raise ValueError
        s['calls'][str(i)] = args[2]
        result = 'sealed'
    else:
        raise ValueError
    s['left'] -= 1
    s['score'] += (1 if args[2] == color else -1) if s['mode'] == 'guess' else (1 if color == s['mode'] else -2)
    return result


def main():
    os.umask(0o077)
    args = sys.argv[1:]
    admin = Path(__file__).name == 'teeth.py'
    if admin:
        root = Path(args.pop(0))
    else:
        root = ROOT
    with sqlite3.connect(root / 'events.db') as db:
        db.execute('BEGIN IMMEDIATE')
        if admin:
            db.execute('CREATE TABLE IF NOT EXISTS log (lane, action, state)')
            lane, op, *params = args
            if op == 'audit':
                for a, b in db.execute('SELECT action,state FROM log WHERE lane=? ORDER BY rowid', (lane,)):
                    act = json.loads(a)
                    if act[0] == 'start':
                        s = json.loads(b)
                        print(s)
                    else:
                        evolve(s, act)
                        assert s == json.loads(b)
                        print(act, s['score'])
                return
            assert op == 'start' and not db.execute('SELECT 1 FROM log WHERE lane=?',(lane,)).fetchone()
            parent, mode, left, seed = params
            rng = random.Random(int(seed))
            if parent == '-':
                colors = list('AB' * (N // 2))
                rng.shuffle(colors)
                holes = [list('oooo') for _ in colors]
            else:
                old = json.loads(db.execute('SELECT state FROM log WHERE lane=? ORDER BY rowid DESC',(parent,)).fetchone()[0])
                colors, holes = old['colors'], old['holes']
                if int(seed):
                    rng.shuffle(holes)
            s = dict(colors=colors, holes=holes, mode=mode, left=int(left), score=0, calls={})
            args = args[1:]
        else:
            lane = Path(__file__).stem
            row = db.execute('SELECT state FROM log WHERE lane=? ORDER BY rowid DESC',(lane,)).fetchone()
            s = json.loads(row[0])
            if args == ['see']:
                print('left', s['left'], 'sealed', [int(k)+1 for k in s['calls']])
                for i, h in enumerate(s['holes']):
                    print(i+1, ''.join(h))
                return
            if len(args) != 3:
                raise ValueError
            print(evolve(s, args))
        db.execute('INSERT INTO log VALUES(?,?,?)',(lane,json.dumps(args),json.dumps(s)))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, IndexError):
        print('invalid')
