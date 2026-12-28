"""Bind the first N assigned episodes to both kinds of evidence, without reading future outcomes."""
from pathlib import Path
import sys
from . import history,desktop,prepare
from .environments import digest,check,schedule,TOTAL


def footprint(root,rows,n):
    check(0<n<=TOTAL and n%80==0,'not a complete allocation block')
    items=sorted((r for r in rows if r['position']<n),key=lambda t:t['position'])
    check(len(items)==n,'prefix not ready')
    expected=list(schedule())[:n]
    stamps=[]
    for r,seat in zip(items,expected,strict=True):
        check(all(r[k]==v for k,v in seat.items()),'wrong allocation order')
        name=r['name']
        receipt=desktop.read_visit(root,name)
        check(receipt['model']==r['model'],'wrong model')
        # Include joined shards and the row-by-row replay as well as raw DB bytes.
        stamps.append([r['position'],name,r['db'],r['seal'],digest(receipt)])
    return dict(assigned=n,inputs=digest((root/'SEALED').read_bytes()),
                receipts=digest(stamps),actions=sum(len(r['ops']) for r in items))


def prefixes(root,rows):
    counts=[]
    for path in sorted((root/'work').glob('block-*.json')):
        saved=history.read(path)
        n=saved['assigned']
        check(path.name==f'block-{n:03}.json' and footprint(root,rows,n)==saved,'prefix has changed')
        counts.append(n)
    return counts


def verify(root,gate,n):
    ids={r['name'] for r in schedule() if r['position']<n}
    rows=history.gather(root,gate,only=ids)
    audit=desktop.verify(root,gate,data=rows)
    check(not audit['unresolved'],'unaccounted operations')
    stamp=footprint(root,rows,n)
    earlier=prefixes(root,rows)
    check(earlier==list(range(80,n,80)),'missing or duplicate seal')
    out=root/'work'/f'block-{n:03}.json'
    prepare.save(out,stamp)
    return stamp


if __name__=='__main__':
    base,gate=map(lambda x:Path(x).resolve(),sys.argv[1:3])
    print(verify(base,gate,int(sys.argv[3])))
