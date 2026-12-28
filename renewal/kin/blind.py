"""Exchange history using only originally fruitless cells in two actual panels."""
import sys

from . import twin, world as w
from .surface import require,dump

PURE = {6:'y%5<1 or y==8 or y==11 or(y%2<1 or y==9)and(x>7 or 1!=x<3)',
        7:'2!=y<6 or(y%5==2 or y==13)and 0<x<6'}


def check():
    pair = twin.prove(PURE)
    require(all(not q['lost'] and not q['gained'] for q in pair['edits']),'fruit changed')
    require(pair['views']==twin.prove()['views'],'different panel')
    return pair


if __name__=='__main__':
    both=check()
    path=w.HERE/'blind.json'
    if '--write' in sys.argv:
        path.write_text(dump(both)+'\n')
    else:
        require(path.read_text()==dump(both)+'\n','witness drift')
    print([(q['source'],q['length'],q['earned'],len(q['changed'])) for q in both['edits']])
