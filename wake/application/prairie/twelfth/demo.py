"""Replay three witnesses. The moving apparatus only receives cells and a gate."""
from itertools import chain

GOOD = (4,4,3,2,2,2,1)
BAD = (5,4,3,2)


def pack(width,height,load,stroke):
    out = {}
    for cell,value in load.items():
        y,x = divmod(cell,width)
        if stroke=='L':
            x = sum(t in load for t in range(y*width,cell))
        elif stroke=='R':
            x = width-1-sum(t in load for t in range(cell+1,(y+1)*width))
        elif stroke=='U':
            y = sum(t in load for t in range(x,cell,width))
        elif stroke=='D':
            y = height-1-sum(t in load for t in range(cell+width,height*width,width))
        else:
            raise ValueError('direction')
        out[y*width+x] = value
    if len(out)!=len(load):
        raise ValueError('overlap')
    return out


def machine(width,height,load,port):
    # A light piece has class 0. No identifiers or target states.
    u,v = port
    while True:
        for stroke in 'RDLU':
            load = pack(width,height,load,stroke)
            swapped = u in load and v in load and load[u]>load[v]
            if swapped:
                load[u],load[v] = load[v],load[u]
            yield stroke,swapped,load


def cells(shape):
    return tuple(chain.from_iterable(range(y*shape[0],y*shape[0]+w)
                                     for y,w in enumerate(shape)))


def slots(shape):
    # For the diagram alone. Carry starting position numbers without swaps.
    board = {cell:i for i,cell in enumerate(cells(shape))}
    yield board
    for a in 'RDLU':
        board = pack(shape[0],len(shape),board,a)
        yield board


def replay(shape,port,light,turns):
    origin = cells(shape)
    load = {c:int(i not in light) for i,c in enumerate(origin)}
    motor = machine(shape[0],len(shape),load,port)
    out = [(0,tuple(sorted(light)),'')]
    for t in range(1,turns+1):
        events = ''
        for _ in range(4):
            stroke,hit,load = next(motor)
            if hit:
                events += stroke
        if tuple(sorted(load))!=origin:
            raise ValueError('shape')
        out.append((t,tuple(i for i,c in enumerate(origin) if not load[c]),events))
    return out


def witnesses():
    A = {9,11,12}
    one = replay(GOOD,(13,17),[5,11,12],16)
    two = replay(GOOD,(13,17),[2,11,14],30)
    for seq,t in [(one,16),(two,30)]:
        if [step for step,x,_ in seq if set(x)==A]!=[t]:
            raise ValueError('completion time')
    if [i for i,_,hit in two if 'U' in hit]!=[14,30]:
        raise ValueError('missed delivery')
    A = {6,10,7}
    broken = replay(BAD,(6,1),[0,7,10],8)
    pairs = []
    for t,x,_ in broken:
        (heavy,) = A-set(x)
        (light,) = set(x)-A
        pairs.append((heavy,light))
    if pairs[5:]!=[(7,13),(6,4),(10,1),(7,13)]:
        raise ValueError('trap')
    return one,two,broken


if __name__=='__main__':
    for name,seq in zip(('18 件，单错','18 件，两对错件','14 件，不能复原'),witnesses()):
        print(name)
        print('圈末    轻件所在的原位置号   本圈发生轻重交换的方向')
        for t,light,hit in seq:
            print(f'{t:>4}    {str(light):<19} {hit or "-"}')
        print()
