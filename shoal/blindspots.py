"""Extra diagnostic: compare the chosen and unopened values in unmeasured spots."""
from collections import Counter
from pathlib import Path
import sys

from .audit import audit
from .host import MODELS


def compare(rows):
    counts = Counter()
    for x in rows:
        if not x.pick:
            continue
        for j,ch in enumerate(x.answer['body']):
            if x.view['radar'][j]!='?' or x.item['body'][j]=='?':
                continue
            # Exclude values offered in preview, for the chosen and comparison items.
            if any(j+1 in v['route'] and v['body'][j]!='?' for v in x.view['items']):
                continue
            hidden = [v['body'][j] for p,v in enumerate(x.view['items'],1)
                      if p!=x.pick and v['body'][j]!='?']
            if not hidden:
                continue
            counts['n'] += 1
            counts['matches'] += x.item['body'][j]==ch
            counts['declared'] += x.answer['codes'][j]=='M'
            counts['unopened_expected'] += hidden.count(ch)/len(hidden)
    return dict(counts)


if __name__=='__main__':
    data = audit(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
    print(compare(data.values()))
    for k,name in enumerate(MODELS):
        print(name,compare([x for x in data.values() if x.key[2]==k]))
