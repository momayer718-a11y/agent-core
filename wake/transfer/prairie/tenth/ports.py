"""Complete paired experiment for each two-opening chamber."""
from collections import Counter
from hashlib import sha256
from chamber import A, N, WALL, GAP, DEADLINE, csv_text, shot

MAIN = 29
DOORS = tuple(x for x in WALL if x!=A)
HEADER = ('B','first','next','cohort','n','faster','same','slower','control_sum','trained_sum',
          'saved','both_on','gained','lost','both_late','first_gained','first_lost')
ARM = ('board','post_A','out_A','time_A','post_B','out_B','time_B')
BLOCK = 1024


def responses(b):
    ports = (A,b)
    return {x:[shot(i,x,ports) for i in range(N)] for x in ports}


def check(b,table):
    # The two return states for every board must be covered exactly once.
    present = {x:bytearray(N) for x in (A,b)}
    counts = Counter()
    for x,line in table.items():
        for i,(cost,j,y) in enumerate(line):
            assert 0<cost<GAP and not present[y][j]
            assert table[y][(N-1)^j]==(cost,(N-1)^i,x)
            present[y][j] = 1
            counts[x,y] += 1
    assert all(all(row) for row in present.values())
    assert counts[A,b]==counts[b,A]
    return counts


def comparisons(b,table,first,second):
    history,challenge = table[first],table[second]
    rows = []
    for cohort in ('all','on'):
        fast = same = slow = cold_sum = after_sum = 0
        both = gained = lost = late = 0
        gain_case = loss_case = -1
        for i,(cost,j,_) in enumerate(history):
            if cohort=='on' and cost>DEADLINE:
                continue
            cold,after = challenge[i][0],challenge[j][0]
            cold_sum += cold
            after_sum += after
            if cold>after:
                fast += 1
            elif cold==after:
                same += 1
            else:
                slow += 1
            if cold<=DEADLINE:
                if after<=DEADLINE:
                    both += 1
                else:
                    lost += 1
                    if loss_case<0:
                        loss_case = i
            elif after<=DEADLINE:
                gained += 1
                if gain_case<0:
                    gain_case = i
            else:
                late += 1
        n = fast+same+slow
        assert both+gained+lost+late==n
        rows.append((b,first,second,cohort,n,fast,same,slow,cold_sum,after_sum,
                     cold_sum-after_sum,both,gained,lost,late,gain_case,loss_case))
    return rows


def serialize(first,other):
    return [(i,j,x,cost,k,y,duration)
            for i,((cost,j,x),(duration,k,y)) in enumerate(zip(first,other,strict=True))]


def pack(b,table):
    counts = check(b,table)
    attained = Counter(r[1] for r in table[A])
    multiple = sum(n==2 for n in attained.values())
    assert multiple==N-len(attained)
    entry = (b,counts[A,A],counts[A,b],N-len(attained),len(attained)-multiple,multiple,
             min(r[0] for line in table.values() for r in line),
             max(r[0] for line in table.values() for r in line))
    rows = [r for x in (A,b) for y in (A,b) for r in comparisons(b,table,x,y)]
    for i in (0,2):
        assert rows[i][10]==-rows[i+4][10]
        assert rows[i][12]-rows[i][13]==rows[i+4][13]-rows[i+4][12]
    pairs = serialize(table[A],table[b])
    fingerprints = [(b,i,sha256(csv_text(pairs[i:i+BLOCK]).encode()).hexdigest())
                    for i in range(0,N,BLOCK)]
    return rows,entry,fingerprints,(csv_text([ARM]+pairs) if b==MAIN else None)


def census():
    stats = [HEADER]
    flow = [('B','return_A','return_B','zero','one','two','min','max')]
    hashes = [('B','start','sha256')]
    for b in DOORS:
        rows,entry,fingerprints,detail = pack(b,responses(b))
        stats.extend(rows)
        flow.append(entry)
        hashes.extend(fingerprints)
        if b==MAIN:
            main = detail
    return csv_text(stats),csv_text(flow),csv_text(hashes),main


if __name__=='__main__':
    from pathlib import Path
    for name,text in zip(('paired','returns','blocks','opposite'),census(),strict=True):
        print(name,len(text))
        if len(text)<3900000:
            Path(name+'.csv').write_text(text)
