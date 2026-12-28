"""Additional read-only checks on the local bundles. Publish counts, never addresses."""
from pathlib import Path
import hashlib
from loam import station as s
from . import station, timing, recovery, world as w, publication, history
from .surface import require,dump


def hashes(root,plan):
    manifest=root/'audit'/'checksums.json'
    expected=s.read(manifest)
    found={}
    for prefix,base in [('study',root),('lab',Path(plan['lab'])),('gates',Path(plan['gate']))]:
        for f in base.rglob('*'):
            require(not f.is_symlink(),'link in sealed bundle')
            if f==manifest or not f.is_file():
                continue
            key=prefix+'/'+f.relative_to(base).as_posix()
            require(key not in found,'duplicate entry')
            found[key]=hashlib.sha256(f.read_bytes()).hexdigest()
    require(found==expected,'bundle differs from retained manifest')
    return len(found)


def local(root,flagged):
    plan=station.verify(root)
    actual,roster,q=station.snapshot(root,plan)
    a=plan['gen']
    require(q['complete'] and len(actual)==w.SIZE[a],'unfinished')
    n=hashes(root,plan)
    clocks=s.read(root/'audit'/'onetimes.json')
    require(clocks==s.read(root/'audit'/'twotimes.json'),'different visit clocks')
    db_ok=0
    after=[]
    bounds=[]
    lags=[]
    for case,name in roster:
        k=case['id']
        turns=clocks[name]['turns']
        start=turns[0]['at']
        end=turns[-1]['end']
        ground=(root/'ground'/k).stat().st_mtime_ns
        db=s.database(root/'archive',name).stat().st_mtime_ns
        withdrawn=(Path(plan['gate'])/name).stat().st_mtime_ns
        sealed=(root/'sealed'/k).stat().st_mtime_ns
        require(ground<=db<=withdrawn<=sealed,'out-of-order handoff files')
        db_sec=db//10**9
        seal_sec=sealed//10**9
        require(start<=db_sec<=end,'database outside application interval')
        db_ok+=1
        if seal_sec>end:
            after.append(dict(visit=k,seconds=seal_sec-end))
        if k in flagged:
            bounds.append(dict(visit=k,after_start=db_sec-start,before_end=end-db_sec))
        lags.append((sealed-db)//10**6)
    return dict(stage=a,files=n,verified=len(roster),database_in_turn=db_ok,
                lag_max_ms=max(lags),later_receipts=after,clock_offsets=bounds)


def audit(roots,commits):
    clock=timing.check(roots)
    require(clock==s.read(w.HERE/f'chronology{len(roots)}.json'),'different chronology')
    flagged={x['visit'] for x in clock['duration_exceptions']}
    detail=[]
    for a,root in enumerate(roots,1):
        require(recovery.one(root)==s.read(w.HERE/f'receipts{a}.json'),'receipt discrepancy')
        p=publication.check(root,commits)
        # Batch sizes are dictionary keys, so canonicalize the integer sizes to JSON strings.
        p['batch_sizes']={str(k):v for k,v in p['batch_sizes'].items()}
        require(p==s.read(w.HERE/f'publication{a}.json'),'publication discrepancy')
        detail.append(local(root,flagged))
    require({r['visit'] for row in detail for r in row['clock_offsets']}==flagged,'missing clock checks')
    return dict(blocks=detail,verified=sum(r['verified'] for r in detail),
                files=sum(r['files'] for r in detail),late=sum(len(r['later_receipts']) for r in detail),
                max_ms=max(r['lag_max_ms'] for r in detail))


if __name__=='__main__':
    import sys
    roots=list(map(Path,sys.argv[1:]))
    require(len(roots)==4,'four closed batches required')
    print(dump(audit(roots,history.verify())))
