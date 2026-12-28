"""Synthetic two-bit lanes. No model service."""
import random
from operator import xor
from pathlib import Path
D=Path(__file__).parent
def batch(rows):
    return [xor(*row) for row in rows]
def clone(rows):
    return [int(a!=b) for a,b in rows]
def run(seed,op='base'):
    r=random.Random(seed)
    env=[r.randrange(2) for _ in range(2)]
    fuel=[0,0] if op=="dry" else [3,3]
    out=['','']
    trace=[]
    for t in range(3):
        m=[r.randrange(2),r.randrange(2)]
        if op=='moveM': m.reverse()
        s=env.copy()
        if op=='cross': s.reverse()
        if op=='cutA': s[0]=0
        if op=='cutB': s[1]=0
        if op=='remove': s=[0,0]
        rows=list(zip(s,m))
        if op=='split':
            z=[batch([row])[0] for row in rows]
        elif op=='serial':
            engine=clone
            z=[engine([row])[0] for row in rows[::-1]][::-1]
        else:
            z=(clone if op in ('swapC','renew','renewFreeze') else batch)(rows)
        if op=='lossC': z=[0,0]
        if op=='moveT': z.reverse()
        before=env.copy()
        for i in range(2):
            paid=fuel[i]>0
            fuel[i]-=int(paid)
            assert fuel[i]>=0
            ok=paid and op!='block'
            bit=z[i] if ok else 0
            out[i]+=str(bit)
            if op not in ('freeze','renewFreeze','remove') and ok:
                env[i]=bit
        trace.append([before,s,m,z,env.copy(),fuel.copy()])
    return out,trace
def changed(seed,op):
    return ''.join(str(int(a!=b)) for a,b in zip(run(seed)[0],run(seed,op)[0]))
if __name__=='__main__':
    for op,want in [('swapC','00'),('cutA','10'),('cutB','01')]:
        got=changed(0,op)
        print(op,got)
        assert got==want
