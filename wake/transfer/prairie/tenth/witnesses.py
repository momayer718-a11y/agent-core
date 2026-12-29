"""Compare whole-board histories and all subsets of their net changes."""
from collections import Counter
import csv
from chamber import A,N,GAP,DEADLINE,csv_text,shot
from ports import MAIN,responses
from basins import travel,decompose


def selected(raw):
    rows = list(csv.DictReader(raw.splitlines()))
    keep = []
    for sign in ('gain','loss'):
        part = [r for r in rows if r['kind']==sign]
        main = next(r for r in part if int(r['B'])==MAIN)
        keep.append((MAIN,sign,int(main['board'])))
        better = [r for r in part if int(r['tier'])>int(main['tier'])]
        if better:
            aux = min(better,key=lambda r:int(r['B']))
            keep.append((int(aux['B']),sign,int(aux['board'])))
    return keep


def atoms(k):
    return [i for i in range(16) if (k>>i)&1]


def balance(mask):
    cells = atoms(mask)
    return all(sum(i//4==k for i in cells)%2==sum(i%4==k for i in cells)%2==0
               for k in range(4))


def records(raw,get=responses):
    traces = [('B','board','part','step','cell','in','out','after')]
    chain = [('B','board','history','round','start','latency','exit','finish','in_cycle')]
    switches = [('B','board','mask','count','cold_time','cold_peak','hot_time','hot_peak')]
    cuts = [('B','board','kind','start','min_changes','first_mask','ties','switches','subsets')]
    time = [('B','board','history','sample','start','finish','miss','before','after','on_time')]
    for b,sign,i in selected(raw):
        table = get(b)
        line = table[b]
        ends = decompose(line)
        first,j,_ = table[A][i]
        assert first<=DEADLINE and i!=j
        mask = i^j
        assert mask
        if b==MAIN:
            assert balance(mask)
        for label,z,port in (('first',i,A),('cold',i,b),('hot',j,b)):
            route = list(travel(z,port,(A,b)))
            assert (len(route),route[-1][-1])==table[port][z][:2]
            for step,cell,ins,out,board in route:
                traces.append((b,i,label,step,cell,ins,out,board))
        for label,trained in (('cold',False),('hot',True),('reset',True),('copy',False)):
            board = i
            idle_until = 0
            for sample in range(10):
                start = sample*GAP
                assert idle_until<=start
                if sample==9 and label in ('reset','copy'):
                    board ^= mask
                miss = sample==9 or (sample==0 and trained)
                port = b if sample==9 else A
                elapsed,nxt,_ = table[port][board] if miss else (0,board,port)
                assert elapsed<GAP
                idle_until = start+elapsed
                time.append((b,i,label,sample,start,idle_until,int(miss),board,nxt,int(elapsed<=DEADLINE)))
                board = nxt
            assert (elapsed,board)==line[j if label in ('hot','copy') else i][:2]
        for label,z in (('cold',i),('hot',j)):
            h = ends[z]
            seen = []
            for k in range(h.depth+h.size):
                cost,nxt,side = line[z]
                chain.append((b,i,label,k+1,z,cost,side,nxt,int(k>=h.depth)))
                seen.append(z)
                z = nxt
            assert len(seen)==len(set(seen)) and seen[h.depth]==z
        sub = mask
        attempts = []
        while True:
            a,c = i^sub,j^sub
            attempts.append((b,i,sub,sub.bit_count(),line[a][0],ends[a].peak,line[c][0],ends[c].peak))
            if sub==0:
                break
            sub = (sub-1)&mask
        assert len(attempts)==2**mask.bit_count()
        switches.extend(sorted(attempts))
        for z,field in ((i,5),(j,7)):
            changed = [r for r in attempts if (ends[z].peak<=DEADLINE)!=(r[field]<=DEADLINE)]
            least = min(r[3] for r in changed)
            minimal = [r for r in changed if r[3]==least]
            best = min(r[2] for r in minimal)
            cuts.append((b,i,sign,('cold' if z==i else 'hot'),least,best,
                         len(minimal),len(changed),len(attempts)))
    return tuple(map(csv_text,(traces,chain,switches,cuts,time)))


if __name__=='__main__':
    from pathlib import Path
    rows = records(Path('selected.csv').read_text())
    for name,text in zip(('walk','series','subsets','minimum','timeline'),rows,strict=True):
        Path(name+'.csv').write_text(text)
    print(rows[3])
