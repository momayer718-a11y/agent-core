"""Check the same return walks against every eligible cursor start."""
from pathlib import Path
from bridge import loops, logs, fit, sub
from counts import components
from gates import network, travel
from opening import word


def collect(f):
    g = network()
    hub = (150,1,2)
    part = max(components(g), key=len)
    walks = loops(g,hub,part)
    print('start A0 B0 Atries Btries net0 net1 path0 path1', file=f)
    for line in Path('reach.txt').read_text().splitlines()[1:]:
        x,a,b,*_,common = line.split()
        if not int(common):
            continue
        start = int(x[::-1],2), int(a), int(b)
        routes = [travel(g,start,mode)[hub] for mode in ('plus','minus')]
        u,v = [logs(g,start,p)[1] for p in routes]
        counts = fit(walks,sub(v,u,1),False)
        if counts is None:
            print(x,a,b,'miss',file=f)
            continue
        for c,p in zip(counts,walks.values()):
            routes[c<0] += p*abs(c)
        result = [logs(g,start,p) for p in routes]
        assert result[0] == result[1] and result[0][0] == hub
        currents = []
        for p in routes:
            here = start
            net = 0
            for w in p:
                nxt,k,_ = g[here][w=='B']
                if k in (0,8):
                    net += 1 if here[0]&1 else -1
                here = nxt
            currents.append(net)
        assert currents[0]-currents[1] == 2
        print(x,a,b,*result[0][1][-2:],*currents,*routes,file=f)


if __name__ == '__main__':
    with Path('allstarts.txt').open('x') as f:
        collect(f)
