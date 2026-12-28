"""Implementation audit, same stimuli. Explicit replacement and invocation counts."""
from check import rows
import random
class Board:
    def __init__(self,bits):
        self.bits=bits
class Eye:
    def read(self,b,i):
        return b.bits[i]
class Scrap:
    def __init__(self,tape):
        self.tape=iter(tape)
class Meter:
    def __init__(self):
        self.left=3
class Pen:
    def write(self,b,i,z,m,frozen):
        assert m.left
        m.left-=1
        if not frozen:
            b.bits[i]=z
        return str(z)
class Engine:
    def __init__(self):
        self.calls=0
    def compute(self,pairs):
        self.calls+=1
        return [int(x!=y) for x,y in pairs]
def parts(tape):
    return [(Eye(),Scrap(tape[i::2]),Meter(),Pen()) for i in range(2)],Engine()
def replay(seed,op):
    r=random.Random(seed)
    b=Board([r.randrange(2),r.randrange(2)])
    tape=[r.randrange(2) for _ in range(6)]
    lanes,c=parts(tape)
    other=Engine()
    if op.startswith('renew'):
        new,d=parts(tape)
        assert d is not c and all(a is not z for old,fresh in zip(lanes,new) for a,z in zip(old,fresh))
        lanes,c=new,d
    result=['','']
    for t in range(3):
        inputs=[(eye.read(b,i),next(scrap.tape)) for i,(eye,scrap,_,_) in enumerate(lanes)]
        if op=='split':
            z=c.compute(inputs[:1])+other.compute(inputs[1:])
        elif op=='serial':
            right=c.compute(inputs[1:])
            z=c.compute(inputs[:1])+right
        else:
            z=c.compute(inputs)
        for i,(_,_,m,p) in enumerate(lanes):
            result[i]+=p.write(b,i,z[i],m,op in ('freeze','renewFreeze'))
    assert (c.calls,other.calls)=={'serial':(6,0),'split':(3,3)}.get(op,(3,0))
    return result
for op in ('base','split','serial','freeze','renew','renewFreeze'):
    assert all(replay(int(s),op)==v[op] for s,v in rows.items())
    print(op,len(rows),'matched')
