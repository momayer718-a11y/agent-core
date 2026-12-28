"""A read-only list for the assigned Lab coordinator. Takes no arguments, never opens any answers."""
from contextlib import closing
from pathlib import Path
import json,sqlite3,sys


def progress(root,rows):
    totals=[0,0,0]
    missing=[[],[],[]]
    for item in rows:
        z=item['phase']
        uri=(root/('.'+item['name']+'.sqlite')).as_uri()+'?mode=ro'
        with closing(sqlite3.connect(uri,uri=True,timeout=10)) as db:
            ended,n=db.execute('select answer is not null,n from visit where name=?',(item['name'],)).fetchone()
        if ended:
            totals[z]+=1
        else:
            missing[z].append((item['name'],item['model'],n))
    return totals,missing


def main():
    if len(sys.argv)!=1:
        raise SystemExit(2)
    item=json.loads(Path(__file__).with_name('roster.json').read_text())
    totals,missing=progress(Path(item['gate']),item['items'])
    print('sealed',sum(totals),'of',len(item['items']))
    for phase,pending in enumerate(missing,1):
        if pending:
            print('part',phase,'pending',len(pending),'within this part. First open IDs with number of panel operations')
            for token,model,n in pending[:12]:
                print(token,model,n)
            return
    print('COMPLETE',sum(totals))


if __name__=='__main__':
    main()
