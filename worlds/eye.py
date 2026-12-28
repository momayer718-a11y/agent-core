"""One read-only picture, with one persistent, sealed set of pairs."""
import json
from pathlib import Path
import sqlite3
import sys


def validate(values):
    if len(values) != 8 or len(set(values)) != 8 or not all(1 <= v <= 24 for v in values):
        raise ValueError


def main():
    script = Path(__file__).resolve()
    lane = script.name
    path = script.parents[1] / 'private' / 'pictures.sqlite'
    with sqlite3.connect(path.as_uri() + '?mode=rw', uri=True) as con:
        if sys.argv[1:] == ['see']:
            pic, answer = con.execute('SELECT picture,answer FROM frames WHERE lane=?', (lane,)).fetchone()
            for i, row in enumerate(json.loads(pic), 1):
                print(i, row)
            print('sealed' if answer else 'open')
        elif sys.argv[1:2] == ['pick']:
            values = list(map(int, sys.argv[2:]))
            validate(values)
            cur = con.execute('UPDATE frames SET answer=? WHERE lane=? AND answer IS NULL',
                              (json.dumps(values),lane))
            print('sealed' if cur.rowcount == 1 else 'closed')
        else:
            raise ValueError


if __name__ == '__main__':
    try:
        main()
    except ValueError:
        print('invalid')
