import json
from random import Random

neighbors = [[j for j in (i-9,i-1,i+9,i+1)
              if 0 <= j < 81 and abs(j%9-i%9)<=1] for i in range(81)]

def run(seed, omit=None):
    rng = Random(seed)
    h = [(3 if seed>=42000 else 1)*(9-i//9)+rng.randrange(4) for i in range(81)]
    history = []
    for t in range(sum(h)):
        out = []
        for i in range(81):
            j = min(neighbors[i], key=h.__getitem__)
            out.append(81 if i>=72 else j if h[j]<h[i] else i)
        flux = [1]*81+[0]
        if omit is not None:
            flux[omit] = 0
        order = sorted(range(81), key=h.__getitem__, reverse=True)
        for i in order:
            if out[i]!=i:
                flux[out[i]] += flux[i]
        assert flux[81]+sum(flux[i] for i in order if out[i]==i)==81-int(omit is not None)
        end = list(range(82))
        for i in reversed(order):
            end[i] = end[out[i]]
        history.append((h,out,flux,end))
        new = [v-int(v>1 and flux[i]>=4 and out[i]!=i) for i,v in enumerate(h)]
        if new==h:
            return history
        h = new
    raise RuntimeError(seed)

def record(seed):
    hist = run(seed)
    switches = []
    for i in range(9):
        times = []
        wet = False
        for t,frame in enumerate(hist):
            if (frame[3][i]==81)!=wet:
                times.append(t)
                wet = not wet
        switches.append(times)
    row = [seed,len(hist)-1,switches]
    if seed<42000:
        return row
    controls = {}
    for i,times in enumerate(switches):
        if not times or times[0]:
            continue
        alt = run(seed,i)
        diff = None
        for t in range(max(len(hist),len(alt))):
            a = hist[min(t,len(hist)-1)][0]
            b = alt[min(t,len(alt)-1)][0]
            if a!=b:
                cells = [k for k in range(81) if a[k]!=b[k]]
                assert all(a[k]+1==b[k] and hist[t-1][2][k]==4 for k in cells)
                diff = [t,cells]
                break
        controls[str(i)] = [alt[-1][3][i]==81,diff]
    return row+[controls]


if __name__=='__main__':
    for lo,n in [(41000,500),(42000,1000)]:
        for seed in range(lo,lo+n):
            print(json.dumps(record(seed)))
