"""Replay the unpaired logs and try a word on either saved interface."""
import argparse
from csv import DictReader
from pathlib import Path

from blind import Observer, translate


def load_views(lines):
    views = {}
    for r in DictReader(lines):
        key = int(r['j']),r['side']
        views[key] = r['alphabet'],r['log']
    return views


def describe(view):
    alphabet,record = view
    reader = Observer(alphabet)
    seen = set()
    covered = ready = None
    for i,name in enumerate(record,1):
        seen.add(name)
        done = reader.accept(name)
        if covered is None and len(seen)==len(alphabet):
            covered = i
        if done:
            ready = i
            break
    return covered,ready,reader.groups


def display(views,j,word):
    left,right = views[j,'L'],views[j,'R']
    if not word or set(word)-set(left[0]):
        raise ValueError('Use a nonempty word from '+left[0])
    answer,paths = translate(left,right,word)
    print('左侧给出',word)
    for _,script,f in paths:
        print('  右侧',script,'各起点的终点',''.join(map(str,f)))
    if answer is None:
        x = next(i for i in range(len(paths[0][2])) if len({f[i] for _,_,f in paths})>1)
        print('  拒译。右侧起点',x,'有冲突，要求到',sorted({f[x] for _,_,f in paths}))
    else:
        print('  可译。选取',answer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--panel',type=int,choices=(72,143))
    parser.add_argument('--word',help='source word in the alphabet shown for this panel')
    args = parser.parse_args()
    if args.word is not None and args.panel is None:
        parser.error('choose a panel with --panel')
    views = load_views(Path(__file__).with_name('records.csv').read_text(encoding='utf-8').splitlines())
    for j in ([args.panel] if args.panel is not None else [72,143]):
        print('面板',j,'字母表',views[j,'L'][0])
        for key in ('L','R'):
            coverage,stop,n = describe(views[j,key])
            print(key,'看齐于',coverage,'确认于',stop,'恢复的位置数',n)
        words = ['IWRIWR'] if j==72 else ['FKC','F']
        for w in ([args.word] if args.word is not None else words):
            try:
                display(views,j,w)
            except ValueError as error:
                parser.error(str(error))


if __name__=='__main__':
    main()
