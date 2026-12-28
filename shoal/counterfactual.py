"""Fixed-action checks. No new subjects: reuse the sealed uptake mask."""
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
import sys

from .audit import audit
from .host import truth


def contrasts(rows):
    n = Counter()
    survival = defaultdict(list)
    for x in rows:
        if not x.pick:
            continue
        sky = truth(x.key[0])
        choices = x.view['items']
        old = x.item['body']
        for j,code in enumerate(x.answer['codes']):
            if code!='M':
                continue
            alternatives = [item['body'][j] for i,item in enumerate(choices,1)
                            if i!=x.pick and item['body'][j]!='?']
            point = int(old[j]==sky[j])
            if alternatives:
                n['comparable'] += 1
                n['true'] += point
                n['alt'] += alternatives.count(sky[j])/len(alternatives)
            radar = x.view['radar'][j]
            if radar=='?':
                n['blind'] += 1
                n['blind_hit'] += point
            elif old[j]!=radar:
                n['override'] += 1
                n['correct_override'] += point
            else:
                n['same'] += 1
                n['same_hit'] += point
    return dict(n)


if __name__=='__main__':
    data = audit(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
    print(contrasts(data.values()))
    for arm in ('whole','half','graft'):
        print(arm,contrasts([x for x in data.values() if x.arm==arm]))
