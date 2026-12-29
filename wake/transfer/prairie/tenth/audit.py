"""Replay all experiments once, comparing direct dynamics to the rim graph."""
from collections import Counter
from hashlib import sha256
import csv

from chamber import A,N,WALL,csv_text,one
import ports
import basins
import footprint
import independent
import witnesses


def audit_all(read):
    def match(name,content):
        assert read(name+'.csv')==content,name
    f = independent.Flights()
    assert tuple(f.rim)==WALL
    first = one()
    match('one',csv_text(first))
    independent.single(f,first)
    print('Single port, inverse pairs and static control passed.',flush=True)
    dist = footprint.closest()
    short = [ports.HEADER]
    flow = [('B','return_A','return_B','zero','one','two','min','max')]
    blocks = [('B','start','sha256')]
    totals,rings,choices = [basins.SUMMARY],[basins.RING],[basins.SELECT]
    hashes = [('B','next','sha256')]
    groups = [footprint.HEADER]
    selected = witnesses.selected(read('selected.csv'))
    kept = {}
    for b in ports.DOORS:
        table = ports.responses(b)
        left,visit = f.returns(A,b)
        right,_ = f.returns(b,b)
        assert left==table[A] and right==table[b]
        if b==ports.MAIN:
            assert all(witnesses.balance(i^j) for line in table.values() for i,(_,j,_) in enumerate(line))
        cell = b//4
        neighborhood = sum(1<<u for u in range(16) if abs(u%4-cell%4)+abs(u//4-cell//4)<=1)
        for i,mask in enumerate(visit):
            via = 0 if mask&(1<<cell) else (1 if mask&neighborhood else 2)
            assert via==min(2,dist[b][i])
        rows,entry,sums,detail = ports.pack(b,table)
        independent.compare_counts(table,rows)
        short.extend(rows)
        flow.append(entry)
        blocks.extend(sums)
        if b==ports.MAIN:
            match('opposite',detail)
        for x in (A,b):
            end = basins.decompose(table[x])
            row,cycles,picked,details = basins.compare(b,table,x,end)
            independent.validate_long(b,x,table,end,visit,details,row)
            totals.append(row)
            rings.extend(cycles)
            text = csv_text(details)
            hashes.append((b,x,sha256(text.encode()).hexdigest()))
            if x==b:
                choices.extend(picked)
                groups.extend(footprint.pack(b,table,details,dist[b]))
                if b==ports.MAIN:
                    match('tails',text)
        if b in {item[0] for item in selected}:
            kept[b] = table
    for name,table in zip(('paired','returns','blocks','long','cycles','selected','tail_hash','distance'),
                          (short,flow,blocks,totals,rings,choices,hashes,groups),strict=True):
        match(name,csv_text(table))
    print('Both inlets, 15 chambers, all terminal states and periodic tails passed.',flush=True)
    controls = witnesses.records(read('selected.csv'),kept.__getitem__)
    for name,text in zip(('walk','series','subsets','minimum','timeline'),controls,strict=True):
        match(name,text)
    print('Selected controls, all trace subsets and timing records passed.',flush=True)


if __name__=='__main__':
    from pathlib import Path
    audit_all(lambda name:Path(name).read_text())
