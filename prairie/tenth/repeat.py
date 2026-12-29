"""Long-run repeatability and cross-phase transfer at matched absolute times."""
from collections import Counter
import sys
from world import emit, fault, read, step
from counter import key
from mirror import start, drifts, pivot

ALL = ('batch life ring seed target phase tile trained keep first second third '
       'others gain tie loss bothfail unknown repeatable spread')
EACH = ('batch life ring seed target phase tile challenge old_code old_time '
        'new_code new_time comparison destination')


def compare(a,b):
    if '?' in (a[0],b[0]):
        return '?'
    if a[0]!='R' and b[0]!='R':
        return 'B'
    if a[0]!='R':
        return '+'
    if b[0]!='R':
        return '-'
    return '+' if b[-1]<a[-1] else '-' if b[-1]>a[-1] else '='


def endpoint(base, result):
    status,front,ring = result
    if status[0]!='R':
        return status[0] if status[0]!='D' else 'dispensable'
    q = drifts(base,ring,front)
    if not q:
        return 'other'
    shift,z = q
    bit = 'A' if z==base[0] else 'B'
    return ('offset_' if shift else '') + bit


def run():
    index = {key(r):r for r in read('panel.csv')}
    train,transfer=[],[]
    for v in read('control.csv'):
        if int(v['shift'])!=0:
            continue
        life, target, ring, _ = start(index[key(v)])
        n=int(v['phase'])
        tile=int(v['tile'])
        f=pivot(1<<tile)
        base=ring[n:]+ring[:n]
        a=base[0]
        b=(*a[:3],a[3]^(1<<tile))
        x=fault(a,life,target,f)
        y=fault(b,life,target,f)
        assert endpoint(base,x)=='B' and x[0][-1]==int(v['first_stable'])
        assert y[0][-1]==int(v['next_stable'])
        dest=endpoint(base,y)
        third=-2
        if dest in ('A','B'):
            next_start=drifts(base,y[2],y[1])[1]
            check=fault(next_start,life,target,f)
            assert check==(x if dest=='A' else y)
            third=check[0][-1]
        tag=(*key(v),v['seed'],target,n,tile)
        counts=Counter()
        for i,s in enumerate(ring):
            if i==n or step(s,life)[1]!=target:
                continue
            alternate=(*s[:3],s[3]^(1<<tile))
            old=fault(s,life,target,f)
            new=fault(alternate,life,target,f)
            verdict=compare(old[0],new[0])
            landed=endpoint(ring[i:]+ring[:i],new)
            transfer.append((*tag,i,old[0][0],old[0][-1],new[0][0],new[0][-1],verdict,landed))
            counts[verdict]+=1
        same=v['outcome']=='faster' and dest=='B'
        spread=same and counts['+']>0 and counts['-']==counts['?']==0
        train.append((*tag,v['outcome'],dest,x[0][-1],y[0][-1],third,counts.total(),
                      *(counts[k] for k in '+=-B?'),int(same),int(spread)))
    return train, transfer


if __name__=='__main__':
    train,transfer=run()
    write=sys.argv[1:]==['--write']
    emit('repeat.csv',ALL,train,write)
    emit('challenge.csv',EACH,transfer,write)
    for b in [1,2]:
        picked=[r for r in train if r[0]==b]
        fast=[r for r in picked if r[7]=='faster']
        for rows in [picked,fast,[r for r in fast if r[-2]]]:
            print(b,len(rows),Counter(r[8] for r in rows))
            print('other',sum(r[12]>0 for r in rows),'better',sum(r[13]>0 for r in rows),
                  'worse',sum(r[15]>0 for r in rows),'spread',sum(r[-1]for r in rows))
    print('first',next((r for r in train if r[-1]),None))
